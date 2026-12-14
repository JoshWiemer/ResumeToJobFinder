"""Abstract interfaces (Dependency Inversion & Open/Closed Principles)."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path
from typing import Any


class ISkillExtractor(ABC):
    """Extract canonical skill names from plain text."""

    @abstractmethod
    def extract(self, text: str) -> list[str]:
        """Return unique canonical skills found in text."""


class IResumeReader(ABC):
    """Read and validate text from a resume file."""

    @abstractmethod
    def extract_text(self, file_path: str | Path) -> str:
        """Return extracted plain text from a resume file."""


class IJobReader(ABC):
    """Read active job postings and sync metadata for matching."""

    @abstractmethod
    def load_snapshot(self) -> Any:
        """Return a snapshot of active jobs and refresh timestamps."""


class IJobRepository(ABC):
    """Persist normalized job postings and sync status."""

    @abstractmethod
    def existing_job_ids(self, source: str) -> list[str]:
        """Return stored job IDs for a given source."""

    @abstractmethod
    def save_source(
        self,
        source: str,
        jobs: list[dict[str, Any]],
        received: int,
        statuses: dict[str, str] | None = None,
    ) -> int:
        """Persist a full source refresh and return active job count."""


class IJobSource(ABC):
    """Abstraction for an external job board provider (OCP + DIP)."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Unique lowercase identifier for the job source."""

    @property
    @abstractmethod
    def allowed_hosts(self) -> set[str]:
        """Allowed public hostnames for listing URLs."""

    @abstractmethod
    def fetch_raw_jobs(self) -> list[dict[str, Any]]:
        """Fetch raw job records from the external provider."""

    @abstractmethod
    def prepare_job(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Validate, filter, and normalize one raw job record."""

    def fetch_statuses(
        self,
        existing_ids: Iterable[str],
        prepared_jobs: list[dict[str, Any]],
    ) -> dict[str, str] | None:
        """Optional availability check; return None if feed-based."""
        return None
