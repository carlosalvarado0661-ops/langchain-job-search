"""Small client for the Adzuna job search API.

Docs: https://developer.adzuna.com/docs/search
"""

from __future__ import annotations

import html
import os
import re
from typing import Any

import requests

BASE_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"

# Job roles this project understands, and how each maps to Adzuna's filters.
ROLE_FILTERS = {
    "full_time": {"full_time": 1},
    "part_time": {"part_time": 1},
    "contract": {"contract": 1},
    "permanent": {"permanent": 1},
    "internship": {},  # Adzuna has no internship flag; handled with keywords.
    "any": {},
}

INTERNSHIP_WORDS = ("intern", "internship", "co-op", "apprentice")


class AdzunaError(RuntimeError):
    pass


def _credentials() -> tuple[str, str]:
    app_id = os.getenv("ADZUNA_APP_ID")
    app_key = os.getenv("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        raise AdzunaError(
            "Missing ADZUNA_APP_ID / ADZUNA_APP_KEY. Copy .env.example to .env "
            "and fill in your keys from https://developer.adzuna.com/"
        )
    return app_id, app_key


def search_jobs(
    title: str = "",
    location: str = "",
    description_keywords: list[str] | None = None,
    description_match: str = "any",
    exclude_keywords: list[str] | None = None,
    job_role: str = "any",
    country: str = "us",
    max_days_old: int | None = 30,
    results: int = 20,
    page: int = 1,
    salary_min: int | None = None,
) -> list[dict[str, Any]]:
    """Search Adzuna and return a list of cleaned-up job dicts."""
    app_id, app_key = _credentials()
    job_role = (job_role or "any").lower().replace("-", "_").replace(" ", "_")
    if job_role not in ROLE_FILTERS:
        raise AdzunaError(f"Unknown job_role '{job_role}'. Use one of: {', '.join(ROLE_FILTERS)}")

    params: dict[str, Any] = {
        "app_id": app_id,
        "app_key": app_key,
        "results_per_page": max(1, min(int(results), 50)),
        "content-type": "application/json",
        "sort_by": "date",
    }
    if title:
        params["title_only"] = title
    if location and location.lower() != "remote":
        params["where"] = location
    keywords = [k for k in (description_keywords or []) if k]
    if location and location.lower() == "remote":
        keywords.append("remote")
    if keywords:
        key = "what_and" if description_match == "all" else "what_or"
        params[key] = " ".join(keywords)
    if exclude_keywords:
        params["what_exclude"] = " ".join(exclude_keywords)
    if job_role == "internship":
        # Put internship words in the main query so results lean that way.
        params["what"] = "intern"
    if max_days_old:
        params["max_days_old"] = int(max_days_old)
    if salary_min:
        params["salary_min"] = int(salary_min)
    params.update(ROLE_FILTERS[job_role])

    url = BASE_URL.format(country=country.lower(), page=page)
    resp = requests.get(url, params=params, timeout=30)
    if resp.status_code != 200:
        raise AdzunaError(f"Adzuna returned HTTP {resp.status_code}: {resp.text[:300]}")

    jobs = [normalize_job(r) for r in resp.json().get("results", [])]
    if job_role == "internship":
        jobs = [j for j in jobs if j["job_role"] == "Internship"]
    return jobs


def normalize_job(raw: dict[str, Any]) -> dict[str, Any]:
    """Turn one raw Adzuna result into the flat shape we save to Excel."""
    title = clean_text(raw.get("title", ""))
    description = clean_text(raw.get("description", ""))
    return {
        "id": str(raw.get("id", "")),
        "title": title,
        "company": (raw.get("company") or {}).get("display_name", ""),
        "location": (raw.get("location") or {}).get("display_name", ""),
        "job_role": detect_role(raw, title, description),
        "salary": format_salary(raw.get("salary_min"), raw.get("salary_max")),
        "description": description,
        "due_date": find_due_date(description),
        "posted": (raw.get("created") or "")[:10],
        "category": (raw.get("category") or {}).get("label", ""),
        "url": raw.get("redirect_url", ""),
    }


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def detect_role(raw: dict[str, Any], title: str, description: str) -> str:
    haystack = f"{title} {description}".lower()
    if any(re.search(rf"\b{w}", haystack) for w in INTERNSHIP_WORDS):
        return "Internship"
    parts = []
    time = raw.get("contract_time")
    if time == "full_time":
        parts.append("Full-time")
    elif time == "part_time":
        parts.append("Part-time")
    kind = raw.get("contract_type")
    if kind == "contract":
        parts.append("Contract")
    elif kind == "permanent":
        parts.append("Permanent")
    return ", ".join(parts) or "Not specified"


def format_salary(lo: float | None, hi: float | None) -> str:
    if not lo and not hi:
        return "Not listed"
    if lo and hi and round(lo) != round(hi):
        return f"${lo:,.0f} - ${hi:,.0f}"
    return f"${(lo or hi):,.0f}"


_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
_DATE = (
    rf"(?:{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?"  # November 15, 2026
    rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}(?:\s+\d{{4}})?"  # 15 November 2026
    r"|\d{1,2}/\d{1,2}/\d{2,4}"  # 11/15/2026
    r"|\d{4}-\d{2}-\d{2})"  # 2026-11-15
)
_DEADLINE = re.compile(
    r"(?:apply\s+by|application\s+deadline|deadline(?:\s+to\s+apply)?|closing\s+date"
    r"|applications?\s+(?:close|closes|due|must\s+be\s+received\s+by)|closes?\s+on|due\s+by|until)"
    rf"\W{{0,5}}(?:on\s+|is\s+)?({_DATE})",
    re.IGNORECASE,
)


def find_due_date(description: str) -> str:
    """Adzuna has no deadline field, so look for one in the description text."""
    match = _DEADLINE.search(description or "")
    return match.group(1).strip() if match else "Not specified"
