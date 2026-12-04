import os
import re
from datetime import datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from app.config import get_settings
from app.files import list_files, safe_path

router = APIRouter()

_REPORT_RE = re.compile(r"^(\d{8}_\d{6})_(.+)\.txt$")


def parse_report_filename(filename: str) -> dict:
    """Extract timestamp and alert name from e.g. ``20260614_120000_AlertName.txt``."""
    match = _REPORT_RE.match(filename)
    if not match:
        return {"filename": filename, "timestamp": None, "alert_name": None}
    try:
        timestamp = datetime.strptime(match.group(1), "%Y%m%d_%H%M%S").isoformat() + "Z"
    except ValueError:
        timestamp = None
    return {"filename": filename, "timestamp": timestamp, "alert_name": match.group(2).replace("_", " ")}


@router.get("/")
def list_reports(limit: int = 20, offset: int = 0):
    """List saved incident reports, newest first."""
    reports_dir = get_settings().reports_dir
    files = list_files(reports_dir, ".txt")
    reports = []
    for filename in files[offset : offset + limit]:
        meta = parse_report_filename(filename)
        meta["size_bytes"] = os.path.getsize(os.path.join(reports_dir, filename))
        reports.append(meta)
    return {"reports": reports, "total": len(files), "limit": limit, "offset": offset}


# Declared before /{filename} so "latest" is not captured as a filename.
@router.get("/latest/report")
def get_latest_report():
    """The most recent incident report, with metadata."""
    reports_dir = get_settings().reports_dir
    files = list_files(reports_dir, ".txt")
    if not files:
        raise HTTPException(status_code=404, detail="No reports found")
    with open(os.path.join(reports_dir, files[0])) as f:
        content = f.read()
    return {**parse_report_filename(files[0]), "content": content}


@router.get("/{filename}", response_class=PlainTextResponse)
def get_report(filename: str):
    """Read a specific incident report by filename."""
    path = safe_path(get_settings().reports_dir, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Report not found")
    with open(path) as f:
        return f.read()
