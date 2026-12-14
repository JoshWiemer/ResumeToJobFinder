from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
from tkinter.scrolledtext import ScrolledText
from urllib.parse import urlparse
import webbrowser

import ttkbootstrap as ttk

from job_processing import DEFAULT_NORMALIZERS
from job_reader import JobReadError, MySQLJobReader
from matching_service import MatchingService, SearchResult
from resume_processing import PdfResumeReader, ResumeProcessingError
from skill_extractor import SkillExtractor


# ==================== SETTINGS ====================

THEME_NAME = "nord-dark"

WINDOW_TITLE = "Resume-to-Job Matcher"
WINDOW_SIZE = "860x420"

CARD_WIDTH = 280
CARD_HEIGHT = 160
TEXT_SIZE = 13

# Set to 0 to hide the outline.
OUTLINE_THICKNESS = 3

PDF_START_FOLDER = (
    Path(__file__).resolve().parent.parent
    / "docs"
    / "TestResumes"
)

RESULTS_WINDOW_SIZE = "1050x760"

TABLE_CELL_PADDING = 16


# ==================== APPLICATION ====================

class ResumeMatcherApp:
    """Manage the desktop interface and user interactions."""

    def __init__(
        self,
        root,
        matching_service: MatchingService | None = None,
    ):
        self.root = root

        self.selected_pdf = None
        self.resume_skills = []
        self.dialog_open = False
        self.processing = False

        self.messages = Queue()

        self.results_window = None
        self.results_table = None
        self.results_details = None
        self.open_listing_button = None
        self.matches_by_item = {}

        self.table_refresh_after_id = None

        # Inject or build the shared matcher once for this application.
        if matching_service is not None:
            self.matching_service = matching_service
        else:
            self.matching_service = MatchingService(
                skill_extractor=SkillExtractor(),
                job_reader=MySQLJobReader(),
                resume_reader=PdfResumeReader(),
            )

        root.title(WINDOW_TITLE)
        root.geometry(WINDOW_SIZE)

        style = root.style
        colors = style.colors

        # ==================== THEME COLORS ====================

        window_background = colors.bg
        card_background = colors.inputbg
        text_color = colors.fg

        self.normal_outline = colors.primary
        self.hover_outline = colors.info

        root.configure(bg=window_background)

        # ==================== FONT ====================

        self.card_font = (
            tkfont.nametofont("TkDefaultFont").copy()
        )
        self.card_font.configure(size=TEXT_SIZE)

        # ==================== TTK STYLES ====================

        style.configure(
            "PdfCard.TFrame",
            background=card_background,
            borderwidth=0,
            relief="flat",
        )

        style.configure(
            "PdfCard.TLabel",
            background=card_background,
            foreground=text_color,
            font=self.card_font,
            borderwidth=0,
            relief="flat",
        )

        # ==================== OUTLINE ====================

        self.border = tk.Frame(
            root,
            bg=self.normal_outline,
            borderwidth=0,
            highlightthickness=0,
        )

        self.border.place(
            relx=0.5,
            rely=0.5,
            anchor="center",
        )

        # ==================== INNER CARD ====================

        self.card = ttk.Frame(
            self.border,
            style="PdfCard.TFrame",
            width=CARD_WIDTH,
            height=CARD_HEIGHT,
            padding=0,
        )

        self.card.pack(
            padx=OUTLINE_THICKNESS,
            pady=OUTLINE_THICKNESS,
        )

        # Size is adjusted explicitly to fit the label.
        self.card.pack_propagate(False)

        # ==================== LABEL ====================

        self.label = ttk.Label(
            self.card,
            style="PdfCard.TLabel",
            text=(
                "Click to select a resume\n\n"
                "Text-based PDF files only"
            ),
            anchor="center",
            justify="center",
            wraplength=max(1, CARD_WIDTH - 20),
            padding=10,
        )

        self.label.pack(
            fill="both",
            expand=True,
        )

        # ==================== MOUSE BINDINGS ====================

        for widget in (
            self.border,
            self.card,
            self.label,
        ):
            widget.configure(cursor="hand2")

            widget.bind(
                "<Enter>",
                self.schedule_outline_update,
            )
            widget.bind(
                "<Leave>",
                self.schedule_outline_update,
            )
            widget.bind(
                "<Button-1>",
                self.select_pdf,
            )

        self.root.after_idle(self.resize_resume_card)

    # ==================== CARD SIZING ====================

    def set_card_text(self, text):
        """Update the label and resize after layout settles."""
        self.label.configure(text=text)
        self.root.after_idle(self.resize_resume_card)

    def resize_resume_card(self):
        """Fit the label while preserving minimum card dimensions."""
        if not self.card.winfo_exists():
            return

        required_height = max(
            CARD_HEIGHT,
            self.label.winfo_reqheight() + 8,
        )

        self.card.configure(
            width=CARD_WIDTH,
            height=required_height,
        )

        minimum_width = (
            CARD_WIDTH + 2 * OUTLINE_THICKNESS + 60
        )
        minimum_height = (
            required_height + 2 * OUTLINE_THICKNESS + 60
        )

        initial_width, initial_height = (
            int(value)
            for value in WINDOW_SIZE.split("x")
        )

        minimum_width = max(
            initial_width,
            minimum_width,
        )
        minimum_height = max(
            initial_height,
            minimum_height,
        )

        self.root.minsize(
            minimum_width,
            minimum_height,
        )

        current_width = self.root.winfo_width()
        current_height = self.root.winfo_height()

        if (
            current_width < minimum_width
            or current_height < minimum_height
        ):
            self.root.geometry(
                f"{max(current_width, minimum_width)}x"
                f"{max(current_height, minimum_height)}"
            )

    # ==================== HOVER BEHAVIOR ====================

    def schedule_outline_update(self, event=None):
        self.root.after_idle(self.update_outline)

    def update_outline(self):
        if self.dialog_open or self.processing:
            self.border.configure(
                bg=self.normal_outline
            )
            return

        pointer_x, pointer_y = (
            self.root.winfo_pointerxy()
        )

        left = self.border.winfo_rootx()
        top = self.border.winfo_rooty()
        right = left + self.border.winfo_width()
        bottom = top + self.border.winfo_height()

        hovered = (
            left <= pointer_x < right
            and top <= pointer_y < bottom
        )

        self.border.configure(
            bg=(
                self.hover_outline
                if hovered
                else self.normal_outline
            )
        )

    # ==================== RESUME SELECTION ====================

    def select_pdf(self, event=None):
        """Select a PDF and start processing."""
        if self.dialog_open or self.processing:
            return

        starting_folder = (
            PDF_START_FOLDER
            if PDF_START_FOLDER.is_dir()
            else Path.home()
        )

        self.dialog_open = True
        self.update_outline()

        try:
            file_path = filedialog.askopenfilename(
                parent=self.root,
                title="Select a PDF resume",
                initialdir=str(starting_folder),
                filetypes=[("PDF files", "*.pdf")],
            )

        finally:
            self.dialog_open = False
            self.schedule_outline_update()

        if not file_path:
            return

        pdf_path = Path(file_path)

        if (
            pdf_path.suffix.lower() != ".pdf"
            or not pdf_path.is_file()
        ):
            self.show_error(
                "Please select an existing PDF file."
            )
            return

        self.start_search(pdf_path)

    # ==================== BACKGROUND SEARCH ====================

    def start_search(self, pdf_path):
        """Start one worker without blocking the interface."""
        self.processing = True

        self.set_card_text(
            "Processing resume...\n\n"
            "Comparing skills with saved jobs"
        )

        for widget in (
            self.border,
            self.card,
            self.label,
        ):
            widget.configure(cursor="watch")

        self.update_outline()

        worker = Thread(
            target=self.run_search,
            args=(pdf_path,),
            daemon=True,
        )
        worker.start()

        self.root.after(
            100,
            self.poll_search,
        )

    def run_search(self, pdf_path):
        """Worker thread: never modify Tkinter widgets here."""
        try:
            result = self.matching_service.search(
                pdf_path
            )

            self.messages.put(
                ("success", pdf_path, result)
            )

        except (
            ResumeProcessingError,
            JobReadError,
        ) as exc:
            self.messages.put(
                ("error", pdf_path, str(exc))
            )

        except Exception:
            self.messages.put(
                (
                    "error",
                    pdf_path,
                    "An unexpected processing error occurred. "
                    "Check the PDF, installed packages, and "
                    "database setup.",
                )
            )

    def poll_search(self):
        """Handle worker results on the GUI thread."""
        try:
            status, pdf_path, payload = (
                self.messages.get_nowait()
            )

        except Empty:
            self.root.after(
                100,
                self.poll_search,
            )
            return

        self.processing = False

        for widget in (
            self.border,
            self.card,
            self.label,
        ):
            widget.configure(cursor="hand2")

        if status == "error":
            self.show_resume_summary()
            self.show_error(payload)

        else:
            self.selected_pdf = pdf_path
            self.resume_skills = list(
                payload.resume_skills
            )

            self.show_resume_summary()
            self.show_results(payload)

        self.schedule_outline_update()

    # ==================== MAIN CARD DISPLAY ====================

    def show_resume_summary(self):
        """Display the previous or current successful selection."""
        if self.selected_pdf is None:
            self.set_card_text(
                "Click to select a resume\n\n"
                "Text-based PDF files only"
            )
            return

        self.set_card_text(
            f"Selected resume:\n"
            f"{self.selected_pdf.name}\n\n"
            f"{len(self.resume_skills)} recognized skills\n"
            "Click to select another PDF"
        )

    def show_error(self, message):
        """Display a user-friendly processing or database error."""
        messagebox.showerror(
            "Search could not be completed",
            message,
            parent=self.root,
        )

    # ==================== RESULTS WINDOW ====================

    def show_results(self, result: SearchResult):
        """Display up to five ranked positive matches."""
        self.cancel_table_text_refresh()

        if (
            self.results_window is not None
            and self.results_window.winfo_exists()
        ):
            self.results_window.destroy()

        self.matches_by_item = {}

        self.results_window = ttk.Toplevel(
            self.root
        )
        self.results_window.title(
            f"Job Matches — {self.selected_pdf.name}"
        )
        self.results_window.geometry(
            RESULTS_WINDOW_SIZE
        )
        self.results_window.minsize(800, 650)
        self.results_window.transient(self.root)

        self.results_window.protocol(
            "WM_DELETE_WINDOW",
            self.close_results_window,
        )

        container = ttk.Frame(
            self.results_window,
            padding=16,
        )
        container.pack(
            fill="both",
            expand=True,
        )

        ttk.Label(
            container,
            text="Resume Match Results",
            font=("", 18, "bold"),
        ).pack(anchor="w")

        ttk.Label(
            container,
            text=(
                "Recognized resume skills: "
                + ", ".join(result.resume_skills)
            ),
            wraplength=960,
        ).pack(
            anchor="w",
            pady=(8, 10),
        )

        refresh_parts = []

        for source in sorted(DEFAULT_NORMALIZERS):
            updated = result.refresh_times.get(
                source
            )

            if updated is None:
                value = "no successful refresh recorded"
            else:
                value = updated.strftime(
                    "%Y-%m-%d %H:%M:%S UTC"
                )

            refresh_parts.append(
                f"{source.title()}: {value}"
            )

        ttk.Label(
            container,
            text=(
                "Last successful database refresh:\n"
                + "\n".join(refresh_parts)
            ),
            wraplength=960,
        ).pack(
            anchor="w",
            pady=(0, 10),
        )

        if result.active_job_count == 0:
            status_text = (
                "No active jobs are stored. "
                "Run sync_jobs.py and try again."
            )

        elif not result.matches:
            status_text = (
                f"Compared {result.active_job_count} active jobs. "
                "No positive recognized-skill matches were found."
            )

        else:
            status_text = (
                f"Compared {result.active_job_count} active jobs. "
                f"Showing the top {len(result.matches)} "
                "positive matches."
            )

        ttk.Label(
            container,
            text=status_text,
            wraplength=960,
        ).pack(
            anchor="w",
            pady=(0, 10),
        )

        # ==================== RESULTS TABLE ====================

        table_frame = ttk.Frame(container)
        table_frame.pack(
            fill="both",
            expand=True,
        )

        columns = (
            "score",
            "title",
            "company",
            "source",
            "location",
        )

        self.results_table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
            height=6,
        )

        headings = {
            "score": "Skill coverage",
            "title": "Job title",
            "company": "Company",
            "source": "Source",
            "location": "Location",
        }

        widths = {
            "score": 110,
            "title": 280,
            "company": 180,
            "source": 100,
            "location": 190,
        }

        for column in columns:
            self.results_table.heading(
                column,
                text=headings[column],
            )
            self.results_table.column(
                column,
                width=widths[column],
                minwidth=70,
            )

        vertical_scroll = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.results_table.yview,
        )

        horizontal_scroll = ttk.Scrollbar(
            table_frame,
            orient="horizontal",
            command=self.results_table.xview,
        )

        self.results_table.configure(
            yscrollcommand=vertical_scroll.set,
            xscrollcommand=horizontal_scroll.set,
        )

        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        self.results_table.grid(
            row=0,
            column=0,
            sticky="nsew",
        )
        vertical_scroll.grid(
            row=0,
            column=1,
            sticky="ns",
        )
        horizontal_scroll.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        # ==================== MATCH EXPLANATION ====================

        ttk.Label(
            container,
            text="Selected job explanation",
        ).pack(
            anchor="w",
            pady=(12, 4),
        )

        self.results_details = ScrolledText(
            container,
            height=10,
            wrap="word",
            state="disabled",
            background=self.root.style.colors.inputbg,
            foreground=self.root.style.colors.fg,
        )
        self.results_details.pack(fill="x")

        self.open_listing_button = ttk.Button(
            container,
            text="Open Original Listing",
            command=self.open_selected_listing,
            state="disabled",
        )
        self.open_listing_button.pack(
            anchor="w",
            pady=(10, 8),
        )

        ttk.Label(
            container,
            text=(
                "Skill coverage = shared recognized skills "
                "÷ recognized job skills × 100.\n"
                "This is keyword coverage, not hiring probability "
                "or a measure of experience. Verify location and "
                "other eligibility requirements in the listing."
            ),
            wraplength=960,
        ).pack(anchor="w")

        self.results_table.bind(
            "<<TreeviewSelect>>",
            self.show_selected_details,
        )

        self.results_table.bind(
            "<Configure>",
            self.schedule_table_text_refresh,
            add="+",
        )

        self.results_table.bind(
            "<B1-Motion>",
            self.schedule_table_text_refresh,
            add="+",
        )

        self.results_table.bind(
            "<ButtonRelease-1>",
            self.schedule_table_text_refresh,
            add="+",
        )

        for index, match in enumerate(
            result.matches,
            start=1,
        ):
            item_id = str(index)
            self.matches_by_item[item_id] = match

            self.results_table.insert(
                "",
                "end",
                iid=item_id,
                values=(
                    f"{match.percentage:.1f}%",
                    match.job.title,
                    match.job.company_name,
                    match.job.source.title(),
                    match.job.location,
                ),
            )

        if result.matches:
            self.results_table.selection_set("1")
            self.results_table.focus("1")
            self.show_selected_details()

        else:
            self.set_result_details(status_text)

        self.results_window.lift()
        self.schedule_table_text_refresh()

    def close_results_window(self):
        """Close the results window and clear its references."""
        self.cancel_table_text_refresh()

        if (
            self.results_window is not None
            and self.results_window.winfo_exists()
        ):
            self.results_window.destroy()

        self.results_window = None
        self.results_table = None
        self.results_details = None
        self.open_listing_button = None
        self.matches_by_item = {}

    # ==================== TABLE TEXT SIZING ====================

    @staticmethod
    def ellipsize_text(text, font, available_width):
        """Fit text into a pixel width, adding ... when needed."""
        text = str(text or "")
        available_width = max(
            0,
            int(available_width),
        )

        if font.measure(text) <= available_width:
            return text

        suffix = "..."

        if font.measure(suffix) > available_width:
            return ""

        low = 0
        high = len(text)

        while low < high:
            middle = (low + high + 1) // 2
            candidate = text[:middle] + suffix

            if font.measure(candidate) <= available_width:
                low = middle
            else:
                high = middle - 1

        return text[:low] + suffix

    def cancel_table_text_refresh(self):
        """Cancel a queued table-text refresh."""
        if self.table_refresh_after_id is not None:
            self.root.after_cancel(
                self.table_refresh_after_id
            )
            self.table_refresh_after_id = None

    def schedule_table_text_refresh(self, event=None):
        """Refresh once Tk has applied the current column sizes."""
        self.cancel_table_text_refresh()

        if (
            self.results_table is None
            or not self.results_table.winfo_exists()
        ):
            return

        self.table_refresh_after_id = (
            self.root.after_idle(
                self.refresh_table_text
            )
        )

    def refresh_table_text(self):
        """Fit title and company text to their current column widths."""
        self.table_refresh_after_id = None

        table = self.results_table

        if table is None or not table.winfo_exists():
            return

        style_name = (
            str(table.cget("style"))
            or "Treeview"
        )

        font_spec = self.root.style.lookup(
            style_name,
            "font",
        )

        table_font = tkfont.Font(
            root=table,
            font=font_spec or "TkDefaultFont",
        )

        title_width = max(
            0,
            int(table.column("title", "width"))
            - TABLE_CELL_PADDING,
        )
        company_width = max(
            0,
            int(table.column("company", "width"))
            - TABLE_CELL_PADDING,
        )

        for item_id, match in self.matches_by_item.items():
            if not table.exists(item_id):
                continue

            title = self.ellipsize_text(
                match.job.title,
                table_font,
                title_width,
            )
            company = self.ellipsize_text(
                match.job.company_name,
                table_font,
                company_width,
            )

            if table.set(item_id, "title") != title:
                table.set(
                    item_id,
                    "title",
                    title,
                )

            if table.set(item_id, "company") != company:
                table.set(
                    item_id,
                    "company",
                    company,
                )

    # ==================== RESULT DETAILS ====================

    def set_result_details(self, text):
        self.results_details.configure(
            state="normal"
        )
        self.results_details.delete(
            "1.0",
            "end",
        )
        self.results_details.insert(
            "1.0",
            text,
        )
        self.results_details.configure(
            state="disabled"
        )

    def get_selected_match(self):
        if self.results_table is None:
            return None

        if not self.results_table.winfo_exists():
            return None

        selected = (
            self.results_table.selection()
        )

        if not selected:
            return None

        return self.matches_by_item.get(
            selected[0]
        )

    def show_selected_details(self, event=None):
        match = self.get_selected_match()

        if match is None:
            if (
                self.open_listing_button is not None
                and self.open_listing_button.winfo_exists()
            ):
                self.open_listing_button.configure(
                    state="disabled"
                )
            return

        shared = (
            ", ".join(match.matched_skills)
            or "None"
        )

        missing = (
            ", ".join(match.missing_skills)
            or "None"
        )

        job_skills = ", ".join(
            sorted(
                match.job.skills,
                key=str.casefold,
            )
        )

        text = (
            f"Job: {match.job.title}\n"
            f"Company: {match.job.company_name}\n"
            f"Source: {match.job.source.title()}\n"
            f"Location: {match.job.location}\n\n"
            f"Skill coverage: {match.percentage:.1f}% "
            f"({len(match.matched_skills)} of "
            f"{len(match.job.skills)} recognized job skills)\n"
            f"Shared skills: {shared}\n"
            f"Job keywords not found in resume: {missing}\n"
            f"All recognized job skills: {job_skills}\n\n"
            f"Original listing: {match.job.url}"
        )

        self.set_result_details(text)

        self.open_listing_button.configure(
            state="normal"
        )

    # ==================== LISTING LINKS ====================

    def open_selected_listing(self):
        match = self.get_selected_match()

        if match is None:
            return

        normalizer = DEFAULT_NORMALIZERS.get(match.job.source)
        allowed_hosts = normalizer.allowed_hosts if normalizer else set()

        try:
            parsed = urlparse(match.job.url)

            valid = (
                parsed.scheme == "https"
                and parsed.hostname in allowed_hosts
                and not parsed.username
                and not parsed.password
            )

        except ValueError:
            valid = False

        if not valid:
            messagebox.showerror(
                "Invalid listing link",
                "The stored URL is not a recognized "
                "provider listing link.",
                parent=self.results_window,
            )
            return

        try:
            opened = webbrowser.open_new_tab(
                match.job.url
            )

        except webbrowser.Error:
            opened = False

        if not opened:
            messagebox.showerror(
                "Browser could not be opened",
                "Open the original listing URL shown "
                "in the job explanation manually.",
                parent=self.results_window,
            )


# ==================== START ====================

def main():
    root = ttk.Window(
        themename=THEME_NAME
    )

    app = ResumeMatcherApp(root)

    root.mainloop()


if __name__ == "__main__":
    main()
