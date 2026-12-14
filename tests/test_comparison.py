"""Unit tests for comparison.py following Lecture 3 pytest style."""

import pytest
from comparison import Job, compare_skills, rank_jobs


def make_job(
    job_id="1",
    title="Python Developer",
    company="Acme Corp",
    skills=("Python", "SQL", "Docker"),
):
    return Job(
        source="remotive",
        source_job_id=job_id,
        title=title,
        company_name=company,
        location="USA",
        url=f"https://remotive.com/remote-jobs/{job_id}",
        skills=frozenset(skills),
    )


class TestCompareSkills:
    def test_compare_skills_finds_matched_and_missing(self):
        # Arrange
        job = make_job(skills=("Python", "SQL", "Docker"))
        resume_skills = ["Python", "Docker", "Git"]

        # Act
        match = compare_skills(resume_skills, job)

        # Assert
        assert match.matched_skills == ("Docker", "Python")
        assert match.missing_skills == ("SQL",)
        assert round(match.percentage, 1) == 66.7

    def test_compare_skills_empty_job_skills_returns_zero_coverage(self):
        job = make_job(skills=())
        match = compare_skills(["Python"], job)
        assert match.coverage == 0
        assert match.percentage == 0.0


class TestRankJobs:
    def test_rank_jobs_empty_list_returns_empty(self):
        assert rank_jobs(["Python"], []) == []

    def test_rank_jobs_orders_by_coverage_then_count(self):
        # Arrange
        j1 = make_job(job_id="1", title="Backend", skills=("Python", "SQL"))
        j2 = make_job(job_id="2", title="Full Stack", skills=("Python", "SQL", "Docker", "Git"))
        j3 = make_job(job_id="3", title="Java Role", skills=("Java",))
        resume_skills = ["Python", "SQL"]

        # Act
        ranked = rank_jobs(resume_skills, [j2, j3, j1], limit=5)

        # Assert: j1 has 100% (2/2), j2 has 50% (2/4), j3 has 0% (excluded)
        assert [m.job.source_job_id for m in ranked] == ["1", "2"]

    def test_rank_jobs_respects_limit_boundary(self):
        jobs = [
            make_job(job_id="1", title="Role A", skills=("Python",)),
            make_job(job_id="2", title="Role B", skills=("Python",)),
        ]
        ranked = rank_jobs(["Python"], jobs, limit=1)
        assert len(ranked) == 1
        assert ranked[0].job.source_job_id == "1"

    def test_rank_jobs_zero_limit_raises_error(self):
        with pytest.raises(ValueError, match="at least 1"):
            rank_jobs(["Python"], [], limit=0)
