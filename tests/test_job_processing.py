"""Unit tests for job_processing.py."""

import pytest
from job_processing import JobValidationError, prepare_job


def make_remotive_raw(**overrides):
    data = {
        "id": 101,
        "category": "Software Development",
        "candidate_required_location": "USA",
        "title": "Backend Engineer",
        "company_name": "TechCo",
        "description": "<p>Build APIs with Python and SQL.</p>",
        "publication_date": "2026-10-01T12:00:00Z",
        "url": "https://remotive.com/remote-jobs/backend-101",
    }
    data.update(overrides)
    return data


def make_jobicy_raw(**overrides):
    data = {
        "id": 202,
        "jobIndustry": ["Software Engineering"],
        "jobGeo": "USA",
        "jobTitle": "Data Engineer",
        "companyName": "DataCo",
        "jobDescription": "<p>ETL pipelines in Python.</p>",
        "pubDate": "2026-10-02T09:30:00Z",
        "url": "https://jobicy.com/jobs/202-data-engineer",
        "jobType": ["Full-time"],
    }
    data.update(overrides)
    return data


class TestRemotiveNormalizer:
    def test_prepare_remotive_valid_job(self):
        job, reason = prepare_job("remotive", make_remotive_raw())
        assert reason is None
        assert job is not None
        assert job["source"] == "remotive"
        assert job["source_job_id"] == "101"
        assert job["description"] == "Build APIs with Python and SQL."

    def test_prepare_remotive_non_tech_category_is_skipped(self):
        raw = make_remotive_raw(category="Marketing")
        job, reason = prepare_job("remotive", raw)
        assert job is None
        assert reason == "category"

    def test_prepare_remotive_excluded_location_is_skipped(self):
        raw = make_remotive_raw(candidate_required_location="Worldwide except USA")
        job, reason = prepare_job("remotive", raw)
        assert job is None
        assert reason == "location_unconfirmed_or_non_us"


class TestJobicyNormalizer:
    def test_prepare_jobicy_valid_job(self):
        job, reason = prepare_job("jobicy", make_jobicy_raw())
        assert reason is None
        assert job is not None
        assert job["source"] == "jobicy"
        assert job["job_type"] == "Full-time"

    def test_prepare_job_unknown_source_raises_error(self):
        with pytest.raises(JobValidationError, match="Unknown source"):
            prepare_job("unknown_board", {"id": 1})
