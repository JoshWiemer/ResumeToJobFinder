"""Unit tests for resume_processing.py."""

import tempfile
from pathlib import Path
import pytest

from resume_processing import PdfResumeReader, ResumeProcessingError


class TestPdfResumeReader:
    def test_non_pdf_extension_raises_error(self):
        reader = PdfResumeReader()
        with pytest.raises(ResumeProcessingError, match=".pdf"):
            reader.extract_text("resume.docx")

    def test_empty_pdf_file_raises_error(self):
        reader = PdfResumeReader()
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = Path(tmpdir) / "empty.pdf"
            pdf_path.write_bytes(b"")
            with pytest.raises(ResumeProcessingError, match="empty"):
                reader.extract_text(pdf_path)

    def test_missing_file_raises_error(self):
        reader = PdfResumeReader()
        missing = Path(tempfile.gettempdir()) / "nonexistent_resume_xyz_123.pdf"
        with pytest.raises(ResumeProcessingError, match="could not be opened"):
            reader.extract_text(missing)

    def test_oversized_pdf_raises_error(self):
        reader = PdfResumeReader(max_bytes=10)
        with tempfile.TemporaryDirectory() as tmpdir:
            pdf_path = Path(tmpdir) / "oversized.pdf"
            pdf_path.write_bytes(b"0123456789ABCDEF")
            with pytest.raises(ResumeProcessingError, match="smaller than"):
                reader.extract_text(pdf_path)