"""Compare resume skills with saved job skills."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable


@dataclass(frozen=True)
class Job:
    source: str
    source_job_id: str
    title: str
    company_name: str
    location: str
    url: str
    skills: frozenset[str]


@dataclass(frozen=True)
class JobMatch:
    job: Job
    matched_skills: tuple[str, ...]
    missing_skills: tuple[str, ...]

    @property
    def coverage(self) -> Fraction:
        """Return an exact fraction for ranking."""
        if not self.job.skills:
            return Fraction(0, 1)

        return Fraction(
            len(self.matched_skills),
            len(self.job.skills),
        )

    @property
    def percentage(self) -> float:
        """Return the coverage as a percentage."""
        return float(self.coverage * 100)


def compare_skills(resume_skills: Iterable[str], job: Job) -> JobMatch:
    """Compare one job with the recognized resume skills."""
    resume_set = frozenset(resume_skills)

    matched = resume_set & job.skills
    missing = job.skills - resume_set

    return JobMatch(
        job=job,
        matched_skills=tuple(
            sorted(matched, key=str.casefold)
        ),
        missing_skills=tuple(
            sorted(missing, key=str.casefold)
        ),
    )


def rank_jobs(
    resume_skills: Iterable[str],
    jobs: Iterable[Job],
    limit: int = 5,
) -> list[JobMatch]:
    """Return up to limit positive matches.

    Rank by:
    1. Highest skill coverage.
    2. Highest number of shared skills.
    3. Title, company, source, and source ID.
    """
    if limit < 1:
        raise ValueError("limit must be at least 1.")

    resume_set = frozenset(resume_skills)

    matches = [
        compare_skills(resume_set, job)
        for job in jobs
    ]

    matches = [
        match
        for match in matches
        if match.matched_skills
    ]

    matches.sort(
        key=lambda match: (
            -match.coverage,
            -len(match.matched_skills),
            match.job.title.casefold(),
            match.job.company_name.casefold(),
            match.job.source,
            match.job.source_job_id,
        )
    )

    return matches[:limit]
