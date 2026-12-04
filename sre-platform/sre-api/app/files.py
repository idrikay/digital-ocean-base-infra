"""Safe file access for the reports / postmortems / runbooks directories."""

import os

from fastapi import HTTPException


def safe_path(directory: str, filename: str) -> str:
    """Resolve ``filename`` inside ``directory``, rejecting path traversal."""
    if not filename or "/" in filename or "\\" in filename or filename.startswith("."):
        raise HTTPException(status_code=400, detail="Invalid filename")
    base = os.path.realpath(directory)
    path = os.path.realpath(os.path.join(base, filename))
    if os.path.dirname(path) != base:
        raise HTTPException(status_code=400, detail="Invalid filename")
    return path


def list_files(directory: str, suffix: str) -> list[str]:
    """Files in ``directory`` ending with ``suffix``, newest (by name) first."""
    if not os.path.isdir(directory):
        return []
    return sorted((f for f in os.listdir(directory) if f.endswith(suffix)), reverse=True)
