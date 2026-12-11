"""Write job listings to an Excel file, skipping jobs already saved."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SHEET = "Jobs"

# (header, job dict key, column width)
COLUMNS = [
    ("Job Title", "title", 32),
    ("Company", "company", 24),
    ("Location", "location", 24),
    ("Job Role", "job_role", 16),
    ("Application Due Date", "due_date", 18),
    ("Salary", "salary", 20),
    ("Job Description", "description", 70),
    ("Category", "category", 20),
    ("Date Posted", "posted", 12),
    ("Date Found", "found", 12),
    ("Search", "search", 28),
    ("Apply Link", "url", 14),
    ("Adzuna ID", "id", 14),
]
ID_COL = len(COLUMNS)  # Adzuna ID is the last column; used to skip duplicates.
URL_COL = [c[1] for c in COLUMNS].index("url") + 1


def _new_workbook() -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET
    ws.append([c[0] for c in COLUMNS])
    for i, (_, _, width) in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    return wb


def save_jobs(jobs: list[dict[str, Any]], path: str | Path, search_label: str = "") -> dict[str, int]:
    """Append jobs to the workbook at `path`. Returns counts of added/skipped."""
    path = Path(path)
    if path.exists():
        wb = load_workbook(path)
        ws = wb[SHEET] if SHEET in wb.sheetnames else None
        if ws is None:
            raise ValueError(f"{path} has no '{SHEET}' sheet; choose a different output file.")
    else:
        wb = _new_workbook()
        ws = wb[SHEET]

    seen = {str(ws.cell(row=r, column=ID_COL).value) for r in range(2, ws.max_row + 1)}
    added = skipped = 0
    today = date.today().isoformat()

    for job in jobs:
        if not job.get("id") or job["id"] in seen:
            skipped += 1
            continue
        seen.add(job["id"])
        row = {**job, "found": today, "search": job.get("search", search_label)}
        ws.append([row.get(key, "") for _, key, _ in COLUMNS])
        r = ws.max_row
        for c in range(1, len(COLUMNS) + 1):
            ws.cell(row=r, column=c).alignment = Alignment(vertical="top", wrap_text=True)
        link = ws.cell(row=r, column=URL_COL)
        if job.get("url"):
            link.hyperlink = job["url"]
            link.value = "Apply"
            link.font = Font(color="0563C1", underline="single")
        added += 1

    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{ws.max_row}"
    try:
        wb.save(path)
    except PermissionError as e:
        raise PermissionError(f"Can't write {path}. Close it in Excel and try again.") from e
    return {"added": added, "skipped": skipped}
