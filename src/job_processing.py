"""Validate, filter, and normalize provider records. No HTTP or SQL."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from html.parser import HTMLParser
import re
from typing import Any
from urllib.parse import urlparse

REMOTIVE_CATEGORIES = {
    "software development", "software-development", "artificial intelligence",
    "artificial-intelligence", "data and analytics", "data", "devops",
    "quality assurance", "qa", "information technology", "information-technology",
    "engineering",
}
JOBICY_CATEGORIES = {
    "Software Engineering", "Data Science & Analytics", "DevOps & Infrastructure",
    "Cybersecurity", "QA & Testing", "Technical Support",
}


class JobValidationError(Exception):
    pass


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif not self.hidden:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def clean_text(value: str) -> str:
    parser = _Parser()
    parser.feed(value)
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def _text(raw: dict[str, Any], field: str) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value.strip():
        raise JobValidationError(f"Missing/invalid {field}")
    value = clean_text(value)
    if not value:
        raise JobValidationError(f"Empty readable {field}")
    return value


def remotive_us_location(location: str) -> bool:
    """Conservative metadata heuristic for US/global remote eligibility."""
    location = location.casefold().strip()
    if re.search(r"\b(except|excluding|exclude|excluded|not|outside)\b", location):
        return False
    return bool(re.search(
        r"\b(united states(?: of america)?|usa|us|worldwide|anywhere|global)\b|u\.s\.",
        location,
    ))


class JobNormalizer(ABC):
    """Open/Closed base class for normalizing provider-specific job records."""

    source_name: str
    allowed_hosts: set[str]

    def normalize(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Validate common fields and delegate provider-specific parsing."""
        if not isinstance(raw, dict) or type(raw.get("id")) is not int or raw["id"] <= 0:
            raise JobValidationError("Invalid record or ID")

        extracted, skip_reason = self._extract_fields(raw)
        if extracted is None:
            return None, skip_reason

        url = raw.get("url")
        if not isinstance(url, str):
            raise JobValidationError("Invalid URL")
        parsed = urlparse(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in self.allowed_hosts
            or parsed.username
            or parsed.password
        ):
            raise JobValidationError("Expected a public provider listing URL")

        try:
            published = datetime.fromisoformat(
                extracted["date_value"].replace("Z", "+00:00")
            )
        except ValueError as exc:
            raise JobValidationError("Invalid publication date") from exc
        if published.tzinfo:
            published = published.astimezone(timezone.utc).replace(tzinfo=None)

        level = extracted["job_level"]
        kind = extracted["job_type"]
        salary = extracted["salary"]
        if any(not isinstance(v, str) for v in (level, kind, salary)):
            raise JobValidationError("Invalid optional text field")

        return {
            "source": self.source_name,
            "source_job_id": str(raw["id"]),
            "title": extracted["title"],
            "company_name": extracted["company_name"],
            "url": url,
            "category": extracted["category"],
            "description": extracted["description"],
            "location": extracted["location"],
            "publication_date": published,
            "job_level": level,
            "job_type": kind,
            "salary": salary,
        }, None

    @abstractmethod
    def _extract_fields(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        """Extract provider-specific fields or return (None, skip_reason)."""


class RemotiveNormalizer(JobNormalizer):
    """Normalizer for Remotive API job records."""

    source_name = "remotive"
    allowed_hosts = {"remotive.com", "www.remotive.com"}

    def _extract_fields(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        category = _text(raw, "category")
        if category.casefold() not in REMOTIVE_CATEGORIES:
            return None, "category"
        location = _text(raw, "candidate_required_location")
        if not remotive_us_location(location):
            return None, "location_unconfirmed_or_non_us"
        return {
            "category": category,
            "location": location,
            "title": _text(raw, "title"),
            "company_name": _text(raw, "company_name"),
            "description": _text(raw, "description"),
            "date_value": _text(raw, "publication_date"),
            "job_level": "",
            "job_type": raw.get("job_type") or "",
            "salary": raw.get("salary") or "",
        }, None


class JobicyNormalizer(JobNormalizer):
    """Normalizer for Jobicy API job records."""

    source_name = "jobicy"
    allowed_hosts = {"jobicy.com", "www.jobicy.com"}

    def _extract_fields(
        self,
        raw: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, str | None]:
        industries = raw.get("jobIndustry")
        if (
            not isinstance(industries, list)
            or not industries
            or any(not isinstance(i, str) for i in industries)
        ):
            raise JobValidationError("Invalid jobIndustry")
        labels = [clean_text(i) for i in industries]
        if not any(i.casefold() in {x.casefold() for x in JOBICY_CATEGORIES} for i in labels):
            return None, "category"
        types = raw.get("jobType") or []
        if not isinstance(types, list) or any(not isinstance(t, str) for t in types):
            raise JobValidationError("Invalid jobType")
        salary = " ".join(
            str(raw[k])
            for k in ("salaryMin", "salaryMax", "salaryCurrency", "salaryPeriod")
            if raw.get(k) is not None
        )
        return {
            "category": "; ".join(labels),
            "location": _text(raw, "jobGeo"),
            "title": _text(raw, "jobTitle"),
            "company_name": _text(raw, "companyName"),
            "description": _text(raw, "jobDescription"),
            "date_value": _text(raw, "pubDate"),
            "job_level": raw.get("jobLevel") or "",
            "job_type": "; ".join(types),
            "salary": salary,
        }, None


DEFAULT_NORMALIZERS: dict[str, JobNormalizer] = {
    "remotive": RemotiveNormalizer(),
    "jobicy": JobicyNormalizer(),
}


def prepare_job(
    source: str,
    raw: dict[str, Any],
    normalizers: dict[str, JobNormalizer] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Normalize a raw job record using the registered source normalizer."""
    registry = DEFAULT_NORMALIZERS if normalizers is None else normalizers
    normalizer = registry.get(source)
    if normalizer is None:
        raise JobValidationError("Unknown source")
    return normalizer.normalize(raw)
