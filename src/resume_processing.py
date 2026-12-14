"""Validate and read PDF resumes, then request skill extraction."""

from pathlib import Path

from pypdf import PdfReader

from interfaces import IResumeReader, ISkillExtractor


# Prototype limits; adjust if project requirements change.
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 3


class ResumeProcessingError(Exception):
    """A resume-processing problem that can be shown to the user."""


class PdfResumeReader(IResumeReader):
    """Validate and extract readable text from PDF resumes."""

    def __init__(
        self,
        max_bytes: int = MAX_PDF_BYTES,
        max_pages: int = MAX_PDF_PAGES,
    ) -> None:
        self.max_bytes = max_bytes
        self.max_pages = max_pages

    def extract_text(self, file_path: str | Path) -> str:
        """Validate a PDF resume and return its extractable text."""
        path = Path(file_path)

        if path.suffix.lower() != ".pdf":
            raise ResumeProcessingError(
                "Please select a .pdf file."
            )

        try:
            with path.open("rb") as pdf_file:
                size = pdf_file.seek(0, 2)
                pdf_file.seek(0)

                if size == 0:
                    raise ResumeProcessingError(
                        "The selected file is empty."
                    )

                if size > self.max_bytes:
                    raise ResumeProcessingError(
                        "Please select a PDF smaller than "
                        "or equal to 5 MiB."
                    )

                reader = PdfReader(pdf_file)

                if reader.is_encrypted:
                    raise ResumeProcessingError(
                        "Encrypted PDFs are not supported. "
                        "Please select an unencrypted copy."
                    )

                page_count = len(reader.pages)

                if page_count == 0:
                    raise ResumeProcessingError(
                        "The PDF contains no pages."
                    )

                if page_count > self.max_pages:
                    raise ResumeProcessingError(
                        "Please select a resume with "
                        "3 pages or fewer."
                    )

                text = "\n".join(
                    page.extract_text() or ""
                    for page in reader.pages
                )

        except ResumeProcessingError:
            raise

        except OSError as exc:
            raise ResumeProcessingError(
                "The file could not be opened. "
                "Check that it exists and that you have "
                "permission to read it."
            ) from exc

        except Exception as exc:
            raise ResumeProcessingError(
                "The PDF could not be processed. "
                "It may be damaged or use an unsupported "
                "PDF feature."
            ) from exc

        text = text.strip()

        if not text:
            raise ResumeProcessingError(
                "No readable text was found. "
                "Please select a text-based PDF, "
                "not a scanned image."
            )

        return text


def extract_pdf_text(file_path: str | Path) -> str:
    """Convenience wrapper for extracting text from a PDF resume."""
    return PdfResumeReader().extract_text(file_path)


def process_resume(
    file_path: str | Path,
    skill_extractor: ISkillExtractor,
    resume_reader: IResumeReader | None = None,
) -> list[str]:
    """Coordinate resume reading and shared skill extraction."""
    reader = resume_reader or PdfResumeReader()
    text = reader.extract_text(file_path)
    skills = skill_extractor.extract(text)

    if not skills:
        raise ResumeProcessingError(
            "The PDF was readable, but no skills from "
            "the application's supported skills list "
            "were found."
        )

    return skills
