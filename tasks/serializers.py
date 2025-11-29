from __future__ import annotations
from datetime import date
from typing import Any, Dict, List, Optional

REQUIRED_FIELDS = ["title", "due_date", "estimated_hours", "importance"]


def validate_task_payload(task: Dict[str, Any]) -> Dict[str, Any]:
    """Lightweight validator for incoming task dictionaries.
    - Ensures required keys exist; fills sensible defaults when possible.
    - Does not raise; returns a cleaned dict.
    """
    cleaned = dict(task or {})

    # title
    title = cleaned.get("title")
    if not isinstance(title, str) or not title.strip():
        cleaned["title"] = "Untitled"

    # due_date remains raw string; scoring will parse and handle invalid
    if "due_date" not in cleaned:
        cleaned["due_date"] = None

    # estimated_hours
    eh = cleaned.get("estimated_hours")
    if not isinstance(eh, (int, float)) or eh <= 0:
        cleaned["estimated_hours"] = 1

    # importance 1..10
    imp = cleaned.get("importance")
    if not isinstance(imp, int) or not (1 <= imp <= 10):
        cleaned["importance"] = 5

    # dependencies as list
    deps = cleaned.get("dependencies")
    if not isinstance(deps, list):
        cleaned["dependencies"] = []

    return cleaned


def validate_tasks_payload(payload: Any) -> List[Dict[str, Any]]:
    if not isinstance(payload, list):
        return []
    return [validate_task_payload(t) for t in payload]
