"""Coordinate resume processing, database reading, and comparison."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from comparison import JobMatch, rank_jobs
from interfaces import IJobReader, IResumeReader, ISkillExtractor
from job_reader import MySQLJobReader
from resume_processing import PdfResumeReader, process_resume


@dataclass(frozen=True)
class SearchResult:
    resume_skills: tuple[str, ...]
    matches: tuple[JobMatch, ...]
    active_job_count: int
    refresh_times: dict[str, datetime]


class MatchingService:
    """Run the resume-to-job matching workflow using injected abstractions."""

    def __init__(
        self,
        skill_extractor: ISkillExtractor,
        job_reader: IJobReader | None = None,
        resume_reader: IResumeReader | None = None,
    ) -> None:
        self.skill_extractor = skill_extractor
        self.job_reader = job_reader or MySQLJobReader()
        self.resume_reader = resume_reader or PdfResumeReader()

    def search(
        self,
        resume_path: str | Path,
        limit: int = 5,
    ) -> SearchResult:
        resume_skills = process_resume(
            resume_path,
            self.skill_extractor,
            self.resume_reader,
        )

        snapshot = self.job_reader.load_snapshot()

        matches = rank_jobs(
            resume_skills=resume_skills,
            jobs=snapshot.jobs,
            limit=limit,
        )

        return SearchResult(
            resume_skills=tuple(resume_skills),
            matches=tuple(matches),
            active_job_count=len(snapshot.jobs),
            refresh_times=snapshot.refresh_times,
        )
