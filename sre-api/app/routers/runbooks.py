import os

from fastapi import APIRouter, HTTPException

from app.config import get_settings
from app.files import safe_path

router = APIRouter()


# ---------------------------------------------------------------------------
# Frontmatter parser — no external deps needed
# ---------------------------------------------------------------------------
def parse_frontmatter(content: str) -> tuple[dict, str]:
    """
    Extract YAML frontmatter from markdown.
    Returns (metadata_dict, body_without_frontmatter).
    """
    if not content.startswith("---"):
        return {}, content

    end = content.find("\n---", 3)
    if end == -1:
        return {}, content

    frontmatter = content[3:end].strip()
    body = content[end + 4 :].strip()

    meta = {}
    current_list = None

    for line in frontmatter.splitlines():
        if not line.strip():
            continue

        # List item
        if line.startswith("  - "):
            if current_list is not None:
                current_list.append(line[4:].strip())
            continue

        # Key: value
        if ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            value = value.strip()
            current_list = None

            if value == "[]" or value == "":
                meta[key] = []
                current_list = meta[key]
            else:
                meta[key] = value

    return meta, body


# ---------------------------------------------------------------------------
# Load all runbooks from disk at request time
# (fast enough for a small library, no startup caching needed)
# ---------------------------------------------------------------------------
def load_runbooks() -> list[dict]:
    runbooks_dir = get_settings().runbooks_dir
    if not os.path.isdir(runbooks_dir):
        return []

    runbooks = []
    for filename in sorted(os.listdir(runbooks_dir)):
        if not filename.endswith(".md"):
            continue

        path = os.path.join(runbooks_dir, filename)
        with open(path) as f:
            content = f.read()

        meta, body = parse_frontmatter(content)
        if not meta:
            continue

        runbooks.append(
            {
                "filename": filename,
                "id": meta.get("id", filename.replace(".md", "")),
                "title": meta.get("title", filename.replace(".md", "")),
                "severity": meta.get("severity", "unknown"),
                "alerts": meta.get("alerts", []),
                "keywords": meta.get("keywords", []),
                "body": body,
            }
        )

    return runbooks


# ---------------------------------------------------------------------------
# Keyword scoring
# ---------------------------------------------------------------------------
def score_runbook(text: str, runbook: dict) -> int:
    text = text.lower()
    score = 0

    for keyword in runbook["keywords"]:
        kw = keyword.lower()
        if kw in text:
            # Exact phrase match scores higher than single word
            score += 2 if " " in kw else 1

    # Bonus: alert name exact match
    for alert in runbook["alerts"]:
        if alert.lower() in text:
            score += 5

    return score


# ---------------------------------------------------------------------------
# GET /api/runbooks/
# ---------------------------------------------------------------------------
@router.get("/")
def list_runbooks():
    """List all available runbooks."""
    runbooks = load_runbooks()
    return {
        "runbooks": [
            {
                "filename": r["filename"],
                "id": r["id"],
                "title": r["title"],
                "severity": r["severity"],
                "alerts": r["alerts"],
                "keyword_count": len(r["keywords"]),
            }
            for r in runbooks
        ],
        "total": len(runbooks),
    }


# ---------------------------------------------------------------------------
# GET /api/runbooks/{filename}
# ---------------------------------------------------------------------------
@router.get("/{filename}")
def get_runbook(filename: str):
    """Read a specific runbook by filename."""
    path = safe_path(get_settings().runbooks_dir, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="Runbook not found")

    with open(path) as f:
        content = f.read()

    meta, body = parse_frontmatter(content)
    return {
        "filename": filename,
        **meta,
        "body": body,
    }


# ---------------------------------------------------------------------------
# POST /api/runbooks/match
# ---------------------------------------------------------------------------
@router.post("/match")
def match_runbooks(text: str, top_k: int = 3):
    """
    Match incident text against the runbook library.
    Returns top_k most relevant runbooks ranked by keyword score.
    No AI — pure keyword matching.
    """
    runbooks = load_runbooks()

    scored = []
    for runbook in runbooks:
        score = score_runbook(text, runbook)
        if score > 0:
            scored.append((score, runbook))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]

    return {
        "query": text,
        "matches": [
            {
                "score": score,
                "filename": r["filename"],
                "id": r["id"],
                "title": r["title"],
                "severity": r["severity"],
                "alerts": r["alerts"],
                "body": r["body"],
            }
            for score, r in top
        ],
        "total_matches": len(scored),
    }
