"""Tests for MatchingService using Mock interfaces (no live DB or spaCy)."""

from datetime import datetime, timezone
import pytest

from comparison import Job
from interfaces import IJobReader, IResumeReader, ISkillExtractor
from job_reader import JobSnapshot
from matching_service import MatchingService
from resume_processing import ResumeProcessingError


class MockResumeReader(IResumeReader):
    def __init__(self, text: str) -> None:
        self.text = text

    def extract_text(self, file_path) -> str:
        return self.text


class MockSkillExtractor(ISkillExtractor):
    def __init__(self, skills: list[str]) -> None:
        self.skills = skills

    def extract(self, text: str) -> list[str]:
        return list(self.skills)


class MockJobReader(IJobReader):
    def __init__(self, snapshot: JobSnapshot) -> None:
        self.snapshot = snapshot

    def load_snapshot(self) -> JobSnapshot:
        return self.snapshot


def make_snapshot():
    jobs = (
        Job(
            source="remotive",
            source_job_id="1",
            title="Python Developer",
            company_name="Alpha",
            location="USA",
            url="https://remotive.com/remote-jobs/1",
            skills=frozenset({"Python", "SQL"}),
        ),
        Job(
            source="jobicy",
            source_job_id="2",
            title="Data Analyst",
            company_name="Beta",
            location="USA",
            url="https://jobicy.com/jobs/2",
            skills=frozenset({"Python", "Tableau", "SQL"}),
        ),
    )
    refresh = {"remotive": datetime(2026, 12, 1, tzinfo=timezone.utc)}
    return JobSnapshot(jobs=jobs, refresh_times=refresh)


class TestMatchingServiceWithMocks:
    def test_search_returns_ranked_matches_using_mocks(self):
        # Arrange
        service = MatchingService(
            skill_extractor=MockSkillExtractor(["Python", "SQL"]),
            job_reader=MockJobReader(make_snapshot()),
            resume_reader=MockResumeReader("Fake resume text"),
        )

        # Act
        result = service.search("fake_resume.pdf")

        # Assert
        assert result.active_job_count == 2
        assert result.resume_skills == ("Python", "SQL")
        assert len(result.matches) == 2
        assert result.matches[0].job.source_job_id == "1"

    def test_search_with_no_matching_jobs_returns_empty_matches(self):
        service = MatchingService(
            skill_extractor=MockSkillExtractor(["Rust"]),
            job_reader=MockJobReader(make_snapshot()),
            resume_reader=MockResumeReader("Rust developer"),
        )
        result = service.search("fake_resume.pdf")
        assert result.matches == ()
        assert result.active_job_count == 2

    def test_search_passes_limit_to_ranking(self):
        service = MatchingService(
            skill_extractor=MockSkillExtractor(["Python", "SQL"]),
            job_reader=MockJobReader(make_snapshot()),
            resume_reader=MockResumeReader("Python SQL"),
        )
        result = service.search("fake_resume.pdf", limit=1)
        assert len(result.matches) == 1

    def test_search_raises_when_no_skills_found(self):
        service = MatchingService(
            skill_extractor=MockSkillExtractor([]),
            job_reader=MockJobReader(make_snapshot()),
            resume_reader=MockResumeReader("No recognizable skills"),
        )
        with pytest.raises(ResumeProcessingError, match="no skills"):
            service.search("fake_resume.pdf")
