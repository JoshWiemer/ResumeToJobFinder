"""Manually refresh configured job sources via injected abstractions."""

from collections import Counter
from collections.abc import Sequence
import logging
from typing import Any

from interfaces import IJobRepository, IJobSource, ISkillExtractor
from job_repository import MySQLJobRepository
from jobicy_client import JobicySource
from remotive_client import RemotiveSource
from skill_extractor import SkillExtractor


class JobSyncService:
    """Coordinate fetching, normalizing, and saving jobs for any IJobSource."""

    def __init__(
        self,
        sources: Sequence[IJobSource],
        repository: IJobRepository,
        skill_extractor: ISkillExtractor,
    ) -> None:
        self.sources = list(sources)
        self.repository = repository
        self.skill_extractor = skill_extractor

    def prepare_all(
        self,
        source: IJobSource,
        raw_jobs: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        prepared = []
        excluded: Counter[str] = Counter()
        for raw in raw_jobs:
            job, reason = source.prepare_job(raw)
            if job is None:
                excluded[reason or "unknown"] += 1
                continue
            job["skills"] = self.skill_extractor.extract(
                job["title"] + "\n" + job["description"]
            )
            prepared.append(job)
        logging.info(
            "%s received=%s prepared=%s excluded=%s",
            source.source_name,
            len(raw_jobs),
            len(prepared),
            dict(excluded),
        )
        return prepared

    def sync_source(self, source: IJobSource) -> int:
        existing_ids = self.repository.existing_job_ids(source.source_name)
        raw_jobs = source.fetch_raw_jobs()
        jobs = self.prepare_all(source, raw_jobs)
        statuses = source.fetch_statuses(existing_ids, jobs)
        if statuses is not None:
            logging.info(
                "%s checked statuses=%s",
                source.source_name,
                dict(Counter(statuses.values())),
            )
        active = self.repository.save_source(
            source.source_name,
            jobs,
            len(raw_jobs),
            statuses,
        )
        logging.info(
            "%s saved=%s currently_active=%s",
            source.source_name,
            len(jobs),
            active,
        )
        return active

    def sync_all(self) -> bool:
        """Sync all configured sources; return True if every source succeeded."""
        all_ok = True
        for source in self.sources:
            try:
                self.sync_source(source)
            except Exception as exc:
                all_ok = False
                logging.error(
                    "%s failed; its old cache is preserved: %s",
                    source.source_name,
                    exc,
                )
        return all_ok


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        extractor = SkillExtractor()
        repository = MySQLJobRepository()
        # Preflight schema/connection before making external API requests.
        repository.existing_job_ids("jobicy")
        service = JobSyncService(
            sources=[RemotiveSource(), JobicySource()],
            repository=repository,
            skill_extractor=extractor,
        )
    except Exception as exc:
        logging.error("Setup failed before API requests: %s", exc)
        return 1

    return 0 if service.sync_all() else 1


if __name__ == "__main__":
    raise SystemExit(main())
