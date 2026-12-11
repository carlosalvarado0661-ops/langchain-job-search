"""AI job search agent: finds jobs on Adzuna and saves them to Excel.

Usage:
    python main.py                       # agent searches using preferences.yaml
    python main.py --ask "remote python internships"   # agent with a free-text request
    python main.py --no-llm              # skip the AI, run the searches directly
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

from job_agent import adzuna, tools
from job_agent.excel import save_jobs

ROOT = Path(__file__).parent


def load_preferences(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        prefs = yaml.safe_load(f) or {}
    for key in ("job_titles", "locations", "job_roles", "description_keywords", "exclude_keywords"):
        value = prefs.get(key) or []
        prefs[key] = [value] if isinstance(value, str) else list(value)
    prefs["locations"] = prefs["locations"] or [""]
    prefs["job_roles"] = prefs["job_roles"] or ["any"]
    return prefs


def describe_preferences(p: dict) -> str:
    lines = [
        "Find jobs matching these preferences and save the good matches to Excel.",
        f"- Job titles: {', '.join(p['job_titles'])}",
        f"- Locations: {', '.join(l or 'anywhere' for l in p['locations'])}",
        f"- Job roles: {', '.join(p['job_roles'])}",
    ]
    if p["description_keywords"]:
        lines.append(f"- Job description should mention: {', '.join(p['description_keywords'])}")
    if p["exclude_keywords"]:
        lines.append(f"- Exclude jobs mentioning: {', '.join(p['exclude_keywords'])}")
    if p.get("only_with_due_date"):
        lines.append("- Only save jobs that list an application due date.")
    if p.get("extra_notes"):
        lines.append(f"- Other notes: {p['extra_notes']}")
    lines.append(f"- Fetch up to {p.get('results_per_search', 20)} results per search.")
    return "\n".join(lines)


def run_direct(p: dict, output: str) -> None:
    """Run every title x location x role search and save results, no LLM involved."""
    all_jobs: dict[str, dict] = {}
    for title in p["job_titles"]:
        for location in p["locations"]:
            for role in p["job_roles"]:
                label = f"{title} | {location or 'anywhere'} | {role}"
                try:
                    jobs = adzuna.search_jobs(
                        title=title,
                        location=location,
                        job_role=role,
                        description_keywords=p["description_keywords"],
                        description_match=p.get("description_match", "any"),
                        exclude_keywords=p["exclude_keywords"],
                        country=p.get("country", "us"),
                        max_days_old=p.get("max_days_old", 30),
                        results=p.get("results_per_search", 20),
                        salary_min=p.get("salary_min"),
                    )
                except adzuna.AdzunaError as e:
                    print(f"  {label}: {e}")
                    continue
                if p.get("only_with_due_date"):
                    jobs = [j for j in jobs if j["due_date"] != "Not specified"]
                print(f"  {label}: {len(jobs)} jobs")
                for j in jobs:
                    all_jobs.setdefault(j["id"], {**j, "search": label})
    if not all_jobs:
        print("\nNo jobs found. Try broader titles, fewer keywords, or more locations.")
        return
    counts = save_jobs(list(all_jobs.values()), output)
    print(f"\nSaved {counts['added']} new jobs to {output} ({counts['skipped']} already there).")


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description="AI job search agent (Adzuna -> Excel)")
    parser.add_argument("--prefs", default=str(ROOT / "preferences.yaml"), help="preferences file")
    parser.add_argument("--output", default=None, help="Excel file to write (default from preferences)")
    parser.add_argument("--ask", default=None, help="free-text request for the agent")
    parser.add_argument("--no-llm", action="store_true", help="run searches directly without the AI agent")
    parser.add_argument("--model", default=None, help="e.g. openai:gpt-4o-mini or openai:gpt-4.1-mini")
    args = parser.parse_args()

    prefs = load_preferences(Path(args.prefs))
    output = args.output or prefs.get("output_file", "jobs.xlsx")
    output = str(Path(output) if Path(output).is_absolute() else ROOT / output)

    try:
        adzuna._credentials()
    except adzuna.AdzunaError as e:
        print(e)
        return 1

    if args.no_llm:
        if not prefs["job_titles"]:
            print("Add at least one job title to preferences.yaml.")
            return 1
        run_direct(prefs, output)
        return 0

    tools.settings.update(
        output=output,
        country=prefs.get("country", "us"),
        max_days_old=prefs.get("max_days_old", 30),
    )
    from job_agent.agent import run_agent  # imported late so --no-llm works without LLM keys

    request = args.ask or describe_preferences(prefs)
    if args.ask:
        request += "\n\nDefaults if not stated above:\n" + describe_preferences(prefs)
    print("Agent working...\n")
    print("\n" + run_agent(request, model=args.model))
    return 0


if __name__ == "__main__":
    sys.exit(main())
