"""Tests for JobSyncService and API clients using Mock interfaces and fake HTTP."""

from unittest.mock import Mock, patch

from interfaces import IJobRepository, IJobSource, ISkillExtractor
from jobicy_client import JobicySource
from remotive_client import RemotiveSource
from sync_jobs import JobSyncService


class MockJobSource(IJobSource):
    def __init__(self, name="fakeboard", raw_jobs=None, should_fail=False):
        self._name = name
        self._raw_jobs = raw_jobs or []
        self._should_fail = should_fail

    @property
    def source_name(self) -> str:
        return self._name

    @property
    def allowed_hosts(self) -> set[str]:
        return {f"{self._name}.com"}

    def fetch_raw_jobs(self):
        if self._should_fail:
            raise RuntimeError("Simulated API outage")
        return list(self._raw_jobs)

    def prepare_job(self, raw):
        if raw.get("skip"):
            return None, "category"
        return {
            "source": self._name,
            "source_job_id": str(raw["id"]),
            "title": raw["title"],
            "company_name": "MockCo",
            "url": f"https://{self._name}.com/jobs/{raw['id']}",
            "category": "Software",
            "description": raw["description"],
            "location": "USA",
            "publication_date": "2026-10-01",
            "job_level": "",
            "job_type": "",
            "salary": "",
        }, None


class MockJobRepository(IJobRepository):
    def __init__(self):
        self.saved_calls = []

    def existing_job_ids(self, source: str) -> list[str]:
        return []

    def save_source(self, source, jobs, received, statuses=None) -> int:
        self.saved_calls.append((source, jobs, received, statuses))
        return len(jobs)


class MockExtractor(ISkillExtractor):
    def extract(self, text: str) -> list[str]:
        return ["Python"] if "Python" in text else []


class TestJobSyncServiceWithMocks:
    def test_sync_all_saves_prepared_jobs_using_mock_repository(self):
        # Arrange
        source = MockJobSource(
            raw_jobs=[
                {"id": 1, "title": "Python Dev", "description": "Python role"},
                {"id": 2, "skip": True},
            ]
        )
        repo = MockJobRepository()
        service = JobSyncService([source], repo, MockExtractor())

        # Act
        ok = service.sync_all()

        # Assert
        assert ok is True
        assert len(repo.saved_calls) == 1
        saved_source, saved_jobs, received, _ = repo.saved_calls[0]
        assert saved_source == "fakeboard"
        assert received == 2
        assert len(saved_jobs) == 1
        assert saved_jobs[0]["skills"] == ["Python"]

    def test_sync_all_continues_when_one_source_fails(self):
        failing = MockJobSource(name="failing", should_fail=True)
        working = MockJobSource(
            name="working",
            raw_jobs=[{"id": 10, "title": "Engineer", "description": "Python"}],
        )
        repo = MockJobRepository()
        service = JobSyncService([failing, working], repo, MockExtractor())

        ok = service.sync_all()

        assert ok is False
        assert len(repo.saved_calls) == 1
        assert repo.saved_calls[0][0] == "working"


class TestApiClientsWithMockedHttp:
    def test_remotive_source_fetch_raw_jobs_with_mocked_http(self):
        fake_response = Mock()
        fake_response.status_code = 200
        fake_response.url = "https://remotive.com/api/remote-jobs"
        fake_response.json.return_value = {
            "job-count": 1,
            "total-job-count": 1,
            "jobs": [{"id": 42, "title": "Python Dev"}],
        }

        with patch("remotive_client.requests.get", return_value=fake_response):
            jobs = RemotiveSource().fetch_raw_jobs()

        assert len(jobs) == 1
        assert jobs[0]["id"] == 42

    def test_jobicy_source_fetch_statuses_with_mocked_http(self):
        fake_response = Mock()
        fake_response.status_code = 200
        fake_response.json.return_value = {
            "success": True,
            "jobs": [{"id": 7, "status": "active"}],
        }

        with patch("jobicy_client.requests.get", return_value=fake_response):
            statuses = JobicySource().fetch_statuses_for_ids(["7"])

        assert statuses == {"7": "active"}
