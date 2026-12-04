import os
import re
from datetime import UTC, datetime

import anthropic
from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_webhook_token
from app.config import get_settings
from app.files import list_files, safe_path

router = APIRouter()

_POSTMORTEM_RE = re.compile(r"^(\d{8}_\d{6})_(.+)_postmortem\.md$")
_REPORT_RE = re.compile(r"^\d{8}_\d{6}_(.+)\.txt$")

POSTMORTEM_SYSTEM_PROMPT = """You are an SRE writing a blameless postmortem.
Given an incident report, produce a structured postmortem in markdown.
Follow this exact structure:

# Postmortem: {title}

**Date:** {date}
**Severity:** {severity}
**Duration:** {duration}
**Status:** Resolved

## Summary
2-3 sentences describing what happened, impact, and how it was resolved.

## Timeline
| Time (UTC) | Event |
|------------|-------|
| HH:MM | Alert fired |
| HH:MM | Investigation started |
| HH:MM | Root cause identified |
| HH:MM | Fix applied |
| HH:MM | Incident resolved |

(Infer reasonable times from the incident report context)

## Root Cause
A clear, blameless description of the technical root cause.

## Impact
- What was affected
- Estimated duration of impact
- User-facing consequences

## What Went Well
- Bullet points of things that worked

## What Went Wrong
- Bullet points of things that didn't work

## Action Items
| Action | Owner | Due Date |
|--------|-------|----------|
| Specific fix or improvement | Team/System | YYYY-MM-DD |

## Lessons Learned
1-2 key takeaways for the team.

Be specific, blameless, and concise. Use the incident report data to fill in details.
Infer reasonable values where data is missing rather than leaving blanks."""


def save_postmortem(content: str, alert_name: str) -> str:
    postmortems_dir = get_settings().postmortems_dir
    os.makedirs(postmortems_dir, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"{timestamp}_{alert_name.replace(' ', '_')}_postmortem.md"
    with open(os.path.join(postmortems_dir, filename), "w") as f:
        f.write(content)
    return filename


@router.post("/generate", dependencies=[Depends(require_webhook_token)])
async def generate_postmortem(report_filename: str):
    """Generate a blameless postmortem from an existing incident report."""
    settings = get_settings()
    report_path = safe_path(settings.reports_dir, report_filename)
    if not os.path.isfile(report_path):
        raise HTTPException(status_code=404, detail=f"Report not found: {report_filename}")
    with open(report_path) as f:
        incident_report = f.read()

    match = _REPORT_RE.match(report_filename)
    alert_name = match.group(1).replace("_", " ") if match else "Unknown Incident"

    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    try:
        response = await client.messages.create(
            model=settings.anthropic_model,
            max_tokens=1500,
            system=POSTMORTEM_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": f"Generate a postmortem for this incident:\n\n{incident_report}"}],
        )
    except anthropic.APIError as e:
        raise HTTPException(status_code=502, detail=f"LLM request failed: {e}") from e

    content = "".join(block.text for block in response.content if block.type == "text")
    filename = save_postmortem(content, alert_name)
    return {"filename": filename, "alert_name": alert_name, "content": content}


@router.get("/")
def list_postmortems(limit: int = 20, offset: int = 0):
    """List saved postmortems, newest first."""
    postmortems_dir = get_settings().postmortems_dir
    files = list_files(postmortems_dir, ".md")
    postmortems = []
    for filename in files[offset : offset + limit]:
        match = _POSTMORTEM_RE.match(filename)
        postmortems.append(
            {
                "filename": filename,
                "timestamp": datetime.strptime(match.group(1), "%Y%m%d_%H%M%S").isoformat() + "Z" if match else None,
                "alert_name": match.group(2).replace("_", " ") if match else None,
                "size_bytes": os.path.getsize(os.path.join(postmortems_dir, filename)),
            }
        )
    return {"postmortems": postmortems, "total": len(files), "limit": limit, "offset": offset}


@router.get("/{filename}")
def get_postmortem(filename: str):
    """Read a specific postmortem."""
    path = safe_path(get_settings().postmortems_dir, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Postmortem not found")
    with open(path) as f:
        return {"filename": filename, "content": f.read()}
