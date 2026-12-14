"""Source-aware persistence in the existing local MySQL database."""

import os
from typing import Any
from uuid import uuid4

from interfaces import IJobRepository


class RepositoryError(Exception):
    pass


class MySQLJobRepository(IJobRepository):
    """MySQL implementation of IJobRepository."""

    def _connect(self):
        import mysql.connector
        if not os.environ.get("JOB_DB_USER") or "JOB_DB_PASSWORD" not in os.environ:
            raise RepositoryError("Set JOB_DB_USER and JOB_DB_PASSWORD")
        return mysql.connector.connect(
            host=os.environ.get("JOB_DB_HOST", "127.0.0.1"),
            port=int(os.environ.get("JOB_DB_PORT", "3306")),
            database=os.environ.get("JOB_DB_NAME", "resume_job_matcher"),
            user=os.environ["JOB_DB_USER"],
            password=os.environ["JOB_DB_PASSWORD"],
            charset="utf8mb4",
            autocommit=False,
            connection_timeout=10,
        )

    def existing_job_ids(self, source: str) -> list[str]:
        connection = None
        cursor = None
        try:
            connection = self._connect()
            cursor = connection.cursor()
            cursor.execute(
                "SELECT source_job_id FROM postings WHERE source=%s",
                (source,),
            )
            return [row[0] for row in cursor.fetchall()]
        except Exception as exc:
            raise RepositoryError(
                "Cannot read postings. Check schema and database connection."
            ) from exc
        finally:
            if cursor is not None:
                cursor.close()
            if connection is not None:
                connection.close()

    def save_source(
        self,
        source: str,
        jobs: list[dict[str, Any]],
        received: int,
        statuses: dict[str, str] | None = None,
    ) -> int:
        if received < len(jobs) or any(j["source"] != source for j in jobs):
            raise RepositoryError("Invalid source snapshot")
        ids = [j["source_job_id"] for j in jobs]
        if len(ids) != len(set(ids)):
            raise RepositoryError("Duplicate prepared IDs")
        if statuses is None and received == 0:
            raise RepositoryError(f"Refusing an empty {source} feed")
        if statuses is not None and not set(ids).issubset(statuses):
            raise RepositoryError(f"Missing {source} statuses")

        connection = None
        cursor = None
        locked = False
        run_id = uuid4().hex
        columns = [
            "title", "company_name", "url", "category", "description",
            "location", "publication_date", "job_level", "job_type", "salary",
        ]
        try:
            connection = self._connect()
            cursor = connection.cursor()
            cursor.execute(
                "SELECT GET_LOCK(%s, 0)",
                ("resume_matcher_multi_source_sync",),
            )
            locked = cursor.fetchone()[0] == 1
            if not locked:
                raise RepositoryError("Another database refresh is running")
            connection.commit()
            connection.start_transaction()

            names = ", ".join(
                ["source", "source_job_id"]
                + columns
                + ["active", "availability", "last_seen_run", "last_seen_at"]
            )
            placeholders = ",".join(["%s"] * 15) + ",UTC_TIMESTAMP(6)"
            updates = ", ".join(f"{c}=%s" for c in columns)
            sql = (
                f"INSERT INTO postings ({names}) VALUES ({placeholders}) "
                f"ON DUPLICATE KEY UPDATE {updates}, active=1, availability='active', "
                "last_seen_run=%s, last_seen_at=UTC_TIMESTAMP(6)"
            )
            for job in jobs:
                values = [job[c] for c in columns]
                cursor.execute(
                    sql,
                    [source, job["source_job_id"]] + values + [1, "active", run_id] + values + [run_id],
                )
                cursor.execute(
                    "DELETE FROM posting_skills WHERE source=%s AND source_job_id=%s",
                    (source, job["source_job_id"]),
                )
                skills = sorted(set(job["skills"]))
                if skills:
                    cursor.executemany(
                        "INSERT INTO posting_skills (source,source_job_id,skill) VALUES (%s,%s,%s)",
                        [(source, job["source_job_id"], skill) for skill in skills],
                    )

            if statuses is None:
                cursor.execute(
                    "UPDATE postings SET active=0,availability='not_in_feed' "
                    "WHERE source=%s AND last_seen_run<>%s",
                    (source, run_id),
                )
            else:
                for job_id, status in statuses.items():
                    if status not in {"active", "closed", "unknown"}:
                        raise RepositoryError("Invalid availability")
                    cursor.execute(
                        "UPDATE postings SET active=%s,availability=%s,"
                        "status_checked_at=UTC_TIMESTAMP(6) "
                        "WHERE source=%s AND source_job_id=%s",
                        (int(status == "active"), status, source, job_id),
                    )

            cursor.execute(
                "SELECT COUNT(*) FROM postings WHERE source=%s AND active=1",
                (source,),
            )
            active = cursor.fetchone()[0]
            cursor.execute(
                "INSERT INTO source_sync_status "
                "(source,last_successful_sync,received_count,prepared_count,active_count) "
                "VALUES (%s,UTC_TIMESTAMP(6),%s,%s,%s) ON DUPLICATE KEY UPDATE "
                "last_successful_sync=UTC_TIMESTAMP(6),received_count=%s,prepared_count=%s,active_count=%s",
                (source, received, len(jobs), active, received, len(jobs), active),
            )
            connection.commit()
            return active
        except Exception as exc:
            if connection is not None:
                connection.rollback()
            if isinstance(exc, RepositoryError):
                raise
            raise RepositoryError("Source refresh failed; transaction rolled back") from exc
        finally:
            if cursor is not None:
                try:
                    if locked:
                        cursor.execute("SELECT RELEASE_LOCK(%s)", ("resume_matcher_multi_source_sync",))
                        cursor.fetchone()
                finally:
                    cursor.close()
            if connection is not None:
                connection.close()


def existing_jobicy_ids() -> list[str]:
    """Convenience wrapper for backward compatibility."""
    return MySQLJobRepository().existing_job_ids("jobicy")


def save_source(
    source: str,
    jobs: list[dict[str, Any]],
    received: int,
    statuses: dict[str, str] | None = None,
) -> int:
    """Convenience wrapper for backward compatibility."""
    return MySQLJobRepository().save_source(source, jobs, received, statuses)
