"""LangChain tools the agent can call.

Search results are kept in memory here, so the model only has to pass job IDs
to the save tool instead of re-typing every field.
"""

from __future__ import annotations

import json
from typing import Literal

from langchain_core.tools import tool

from . import adzuna
from .excel import save_jobs

_found: dict[str, dict] = {}
settings = {"output": "jobs.xlsx", "country": "us", "max_days_old": 30}

Role = Literal["full_time", "part_time", "internship", "contract", "permanent", "any"]


@tool
def search_jobs(
    job_title: str,
    location: str = "",
    job_role: Role = "any",
    description_keywords: list[str] | None = None,
    exclude_keywords: list[str] | None = None,
    results: int = 20,
) -> str:
    """Search Adzuna for job listings.

    Args:
        job_title: Words that must appear in the job title, e.g. "data analyst".
        location: City, state or zip, e.g. "Austin, TX". Use "remote" for remote jobs. Empty = anywhere.
        job_role: full_time, part_time, internship, contract, permanent, or any.
        description_keywords: Skills/words to look for in the job description, e.g. ["python", "sql"].
        exclude_keywords: Words to exclude, e.g. ["senior", "manager"].
        results: How many listings to fetch (max 50).
    """
    try:
        jobs = adzuna.search_jobs(
            title=job_title,
            location=location,
            job_role=job_role,
            description_keywords=description_keywords,
            exclude_keywords=exclude_keywords,
            results=results,
            country=settings["country"],
            max_days_old=settings["max_days_old"],
        )
    except adzuna.AdzunaError as e:
        return f"Search failed: {e}"

    label = f"{job_title} | {location or 'anywhere'} | {job_role}"
    summary = []
    for job in jobs:
        _found[job["id"]] = {**job, "search": label}
        summary.append({
            "id": job["id"],
            "title": job["title"],
            "company": job["company"],
            "location": job["location"],
            "job_role": job["job_role"],
            "due_date": job["due_date"],
            "description": job["description"][:300],
        })
    if not summary:
        return "No jobs found. Try a broader title, a different location, or fewer keywords."
    return json.dumps({"count": len(summary), "jobs": summary})


@tool
def save_jobs_to_excel(job_ids: list[str]) -> str:
    """Save jobs from earlier searches to the Excel file.

    Args:
        job_ids: IDs of the jobs to save (from search_jobs results). Pass ["all"] to save every job found so far.
    """
    if job_ids == ["all"]:
        jobs = list(_found.values())
    else:
        jobs = [_found[i] for i in job_ids if i in _found]
    unknown = [i for i in job_ids if i != "all" and i not in _found]
    if not jobs:
        return "Nothing to save. Run search_jobs first and pass IDs from its results."
    try:
        counts = save_jobs(jobs, settings["output"])
    except (PermissionError, ValueError) as e:
        return f"Save failed: {e}"
    msg = f"Saved {counts['added']} new jobs to {settings['output']} ({counts['skipped']} were already there)."
    if unknown:
        msg += f" Ignored unknown IDs: {unknown}"
    return msg


TOOLS = [search_jobs, save_jobs_to_excel]
