"""Public USA feed pagination and explicit availability checks."""

from collections.abc import Iterable
import logging
from typing import Any

import requests

from interfaces import IJobSource
from job_processing import JobicyNormalizer

BASE_URL = "https://jobicy.com/api/jobs"


class JobicyError(Exception):
    pass


class JobicySource(IJobSource):
    """Jobicy job board provider implementing IJobSource."""

    def __init__(self, normalizer: JobicyNormalizer | None = None) -> None:
        self._normalizer = normalizer or JobicyNormalizer()

    @property
    def source_name(self) -> str:
        return self._normalizer.source_name

    @property
    def allowed_hosts(self) -> set[str]:
        return set(self._normalizer.allowed_hosts)

    @staticmethod
    def _get(params: dict[str, Any], status: bool = False) -> dict[str, Any]:
        try:
            r = requests.get(
                BASE_URL + ("/status" if status else ""),
                params=params,
                timeout=(10, 60),
                allow_redirects=False,
                headers={
                    "Accept": "application/json",
                    "User-Agent": "LocalResumeMatcher/2.0",
                },
            )
            logging.info("Jobicy %s HTTP=%s", "status" if status else "feed", r.status_code)
            r.raise_for_status()
            if r.status_code != 200:
                raise ValueError("Unexpected HTTP status")
            data = r.json()
            if not isinstance(data, dict) or data.get("success") is False:
                raise ValueError("Unsuccessful JSON response")
            if not isinstance(data.get("jobs"), list):
                raise ValueError("Missing jobs list")
            return data
        except (requests.RequestException, ValueError) as exc:
            raise JobicyError(
                "Jobicy request failed; no automatic retry. Try later."
            ) from exc

    @staticmethod
    def _id(job: dict[str, Any]) -> str:
        if not isinstance(job, dict) or type(job.get("id")) is not int or job["id"] <= 0:
            raise JobicyError("Invalid Jobicy ID")
        return str(job["id"])

    def fetch_raw_jobs(self) -> list[dict[str, Any]]:
        jobs: dict[str, dict[str, Any]] = {}
        cursor = None
        seen_cursors: set[str] = set()
        page = 0
        while True:
            params: dict[str, Any] = {"count": 100, "geo": "usa"}
            if cursor:
                params["cursor"] = cursor
            data = self._get(params)
            page += 1
            if type(data.get("jobCount")) is not int or data["jobCount"] != len(data["jobs"]):
                raise JobicyError("Inconsistent Jobicy page count")
            for job in data["jobs"]:
                jobs[self._id(job)] = job
            logging.info("Jobicy page=%s records=%s", page, len(data["jobs"]))
            if "nextCursor" not in data or type(data.get("hasMore")) is not bool:
                raise JobicyError("Pagination metadata missing; refusing a partial refresh")
            cursor = data["nextCursor"]
            if cursor is None:
                if data["hasMore"]:
                    raise JobicyError("Inconsistent pagination metadata")
                break
            if not isinstance(cursor, str) or not cursor or not data["hasMore"]:
                raise JobicyError("Invalid nextCursor")
            if cursor in seen_cursors:
                raise JobicyError("Repeated cursor; refresh aborted")
            seen_cursors.add(cursor)
        return list(jobs.values())

    def prepare_job(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        return self._normalizer.normalize(raw)

    def fetch_statuses_for_ids(self, job_ids: Iterable[str]) -> dict[str, str]:
        ids = sorted(set(str(i) for i in job_ids), key=int)
        statuses: dict[str, str] = {}
        for offset in range(0, len(ids), 100):
            batch = ids[offset:offset + 100]
            data = self._get({"ids": ",".join(batch)}, status=True)
            found: dict[str, str] = {}
            for row in data["jobs"]:
                job_id = self._id(row)
                value = row.get("status")
                if job_id not in batch or value not in {"active", "closed", "unknown"} or job_id in found:
                    raise JobicyError("Invalid status response")
                found[job_id] = value
            if set(found) != set(batch):
                raise JobicyError("Incomplete status response")
            statuses.update(found)
        return statuses

    def fetch_statuses(
        self,
        existing_ids: Iterable[str],
        prepared_jobs: list[dict[str, Any]],
    ) -> dict[str, str]:
        all_ids = set(existing_ids) | {j["source_job_id"] for j in prepared_jobs}
        return self.fetch_statuses_for_ids(all_ids)


def fetch_jobs() -> list[dict[str, Any]]:
    """Convenience wrapper for backward compatibility."""
    return JobicySource().fetch_raw_jobs()


def fetch_statuses(job_ids: Iterable[str]) -> dict[str, str]:
    """Convenience wrapper for backward compatibility."""
    return JobicySource().fetch_statuses_for_ids(job_ids)
