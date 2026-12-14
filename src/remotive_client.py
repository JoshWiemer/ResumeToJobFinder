"""One unfiltered Remotive request per manual run."""

import logging
from typing import Any

import requests

from interfaces import IJobSource
from job_processing import RemotiveNormalizer


class RemotiveError(Exception):
    pass


class RemotiveSource(IJobSource):
    """Remotive job board provider implementing IJobSource."""

    API_URL = "https://remotive.com/api/remote-jobs"

    def __init__(self, normalizer: RemotiveNormalizer | None = None) -> None:
        self._normalizer = normalizer or RemotiveNormalizer()

    @property
    def source_name(self) -> str:
        return self._normalizer.source_name

    @property
    def allowed_hosts(self) -> set[str]:
        return set(self._normalizer.allowed_hosts)

    def fetch_raw_jobs(self) -> list[dict[str, Any]]:
        try:
            r = requests.get(
                self.API_URL,
                timeout=(10, 60),
                allow_redirects=False,
                headers={"User-Agent": "LocalResumeMatcher/2.0"},
            )
            logging.info("Remotive URL=%s HTTP=%s", r.url, r.status_code)
            r.raise_for_status()
            if r.status_code != 200:
                raise ValueError("Unexpected HTTP status")
            data = r.json()
            jobs = data["jobs"]
            if not isinstance(jobs, list) or not jobs:
                raise ValueError("Missing or empty jobs list")
            if type(data.get("job-count")) is not int or data["job-count"] != len(jobs):
                raise ValueError("Inconsistent job-count")
            if data.get("total-job-count", len(jobs)) != len(jobs):
                raise ValueError("Potentially incomplete feed")
            ids = [j["id"] for j in jobs]
            if any(type(i) is not int or i <= 0 for i in ids) or len(set(ids)) != len(ids):
                raise ValueError("Invalid or duplicate IDs")
            logging.info("Remotive received=%s", len(jobs))
            return jobs
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            raise RemotiveError(
                "Remotive retrieval/validation failed; source cache unchanged."
            ) from exc

    def prepare_job(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        return self._normalizer.normalize(raw)


def fetch_jobs() -> list[dict[str, Any]]:
    """Convenience wrapper for backward compatibility."""
    return RemotiveSource().fetch_raw_jobs()
