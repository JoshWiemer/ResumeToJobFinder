"""Read active jobs, saved skills, and refresh times from MySQL."""

from dataclasses import dataclass
from datetime import datetime
import os

import mysql.connector

from comparison import Job
from interfaces import IJobReader


class JobReadError(Exception):
    """A database-reading error suitable for the GUI."""


@dataclass(frozen=True)
class JobSnapshot:
    jobs: tuple[Job, ...]
    refresh_times: dict[str, datetime]


class MySQLJobReader(IJobReader):
    """MySQL implementation of IJobReader."""

    def _connect(self):
        """Open a database connection using environment variables."""
        user = os.environ.get("JOB_DB_USER")
        password = os.environ.get("JOB_DB_PASSWORD")

        if not user or password is None:
            raise JobReadError(
                "Set JOB_DB_USER and JOB_DB_PASSWORD "
                "before starting the application."
            )

        try:
            port = int(
                os.environ.get("JOB_DB_PORT", "3306")
            )
        except ValueError as exc:
            raise JobReadError(
                "JOB_DB_PORT must be a number."
            ) from exc

        return mysql.connector.connect(
            host=os.environ.get(
                "JOB_DB_HOST",
                "127.0.0.1",
            ),
            port=port,
            user=user,
            password=password,
            database=os.environ.get(
                "JOB_DB_NAME",
                "resume_job_matcher",
            ),
            charset="utf8mb4",
            autocommit=False,
            connection_timeout=10,
        )

    def load_snapshot(self) -> JobSnapshot:
        """Read active jobs and refresh times from one database snapshot."""
        connection = None
        cursor = None

        try:
            connection = self._connect()

            connection.start_transaction(
                isolation_level="REPEATABLE READ",
                consistent_snapshot=True,
                readonly=True,
            )

            cursor = connection.cursor(
                dictionary=True
            )

            cursor.execute(
                """
                SELECT
                    p.source,
                    p.source_job_id,
                    p.title,
                    p.company_name,
                    p.location,
                    p.url,
                    s.skill
                FROM postings AS p
                LEFT JOIN posting_skills AS s
                    ON s.source = p.source
                    AND s.source_job_id = p.source_job_id
                WHERE p.active = 1
                ORDER BY
                    p.source,
                    p.source_job_id,
                    s.skill
                """
            )

            grouped = {}

            for row in cursor:
                key = (
                    row["source"],
                    row["source_job_id"],
                )

                if key not in grouped:
                    grouped[key] = {
                        "source": row["source"],
                        "source_job_id": row["source_job_id"],
                        "title": row["title"],
                        "company_name": row["company_name"],
                        "location": row["location"],
                        "url": row["url"],
                        "skills": set(),
                    }

                if row["skill"]:
                    grouped[key]["skills"].add(
                        row["skill"]
                    )

            jobs = tuple(
                Job(
                    source=record["source"],
                    source_job_id=record["source_job_id"],
                    title=record["title"],
                    company_name=record["company_name"],
                    location=record["location"],
                    url=record["url"],
                    skills=frozenset(record["skills"]),
                )
                for record in grouped.values()
            )

            cursor.execute(
                """
                SELECT
                    source,
                    last_successful_sync
                FROM source_sync_status
                ORDER BY source
                """
            )

            refresh_times = {
                row["source"]: row["last_successful_sync"]
                for row in cursor.fetchall()
            }

            return JobSnapshot(
                jobs=jobs,
                refresh_times=refresh_times,
            )

        except JobReadError:
            raise

        except mysql.connector.Error as exc:
            raise JobReadError(
                "Could not read the job database. "
                "Check that MySQL is running, your "
                "JOB_DB settings are correct, and the "
                "multi-source tables have been created."
            ) from exc

        finally:
            if cursor is not None:
                cursor.close()

            if connection is not None:
                connection.close()


def load_job_snapshot() -> JobSnapshot:
    """Convenience wrapper using MySQLJobReader."""
    return MySQLJobReader().load_snapshot()
