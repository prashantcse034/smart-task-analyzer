from __future__ import annotations
from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, List, Tuple, Optional, Set


@dataclass
class ScoreConfig:
    # Base weights for Smart Balance
    weight_urgency: float = 0.5
    weight_importance: float = 0.35
    weight_effort: float = 0.1
    weight_blocking: float = 0.05

    # Strategy preset: fastest|impact|deadline|smart
    strategy: str = "smart"

    # Whether to clamp past-due urgency to a max boost
    overdue_max_boost_days: int = 7


def _parse_date(value) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            # Try common fallback formats
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
                try:
                    return datetime.strptime(value, fmt).date()
                except ValueError:
                    continue
    return None


def _normalize(val: float, min_val: float, max_val: float) -> float:
    if max_val == min_val:
        return 0.0
    v = (val - min_val) / (max_val - min_val)
    if v < 0:
        return 0.0
    if v > 1:
        return 1.0
    return v


def detect_cycles(tasks: List[Dict]) -> List[List[str]]:
    # Build adjacency by id or title fallback
    id_of = lambda t: str(t.get("id") or t.get("title"))
    graph: Dict[str, List[str]] = {}
    for t in tasks:
        nid = id_of(t)
        deps = [str(x) for x in (t.get("dependencies") or [])]
        graph[nid] = deps

    visited: Set[str] = set()
    stack: Set[str] = set()
    cycles: List[List[str]] = []
    path: List[str] = []

    def dfs(u: str):
        if u in stack:
            # Found cycle, capture from first occurrence in path
            if u in path:
                i = path.index(u)
                cycles.append(path[i:] + [u])
            return
        if u in visited:
            return
        visited.add(u)
        stack.add(u)
        path.append(u)
        for v in graph.get(u, []):
            dfs(v)
        path.pop()
        stack.remove(u)

    for node in list(graph.keys()):
        if node not in visited:
            dfs(node)

    return cycles


def calculate_scores(tasks: List[Dict], config: Optional[ScoreConfig] = None) -> Tuple[List[Dict], List[List[str]]]:
    """
    Returns (scored_tasks, cycles)
    Each scored task gains keys: score (float), priority (High/Medium/Low), explanation (str)
    """
    cfg = config or ScoreConfig()

    # Strategy-specialized weights
    strat = (cfg.strategy or "smart").lower()
    if strat == "fastest":  # Fastest Wins
        wu, wi, we, wb = 0.2, 0.2, 0.55, 0.05
    elif strat == "impact":  # High Impact
        wu, wi, we, wb = 0.2, 0.65, 0.1, 0.05
    elif strat == "deadline":  # Deadline Driven
        wu, wi, we, wb = 0.65, 0.2, 0.1, 0.05
    else:  # Smart Balance
        wu, wi, we, wb = cfg.weight_urgency, cfg.weight_importance, cfg.weight_effort, cfg.weight_blocking

    # Pre-compute blocking counts (how many tasks depend on each)
    id_of = lambda t: str(t.get("id") or t.get("title"))
    dependents: Dict[str, int] = {}
    for t in tasks:
        nid = id_of(t)
        dependents.setdefault(nid, 0)
    for t in tasks:
        for dep in (t.get("dependencies") or []):
            dep_id = str(dep)
            dependents[dep_id] = dependents.get(dep_id, 0) + 1

    today = date.today()

    # Compute raw metrics and bounds for normalization
    raw: List[Dict] = []
    min_days, max_days = 0, 0
    min_effort, max_effort = float("inf"), 0
    for t in tasks:
        due = _parse_date(t.get("due_date"))
        days_until = None if not due else (due - today).days
        imp = t.get("importance")
        effort = t.get("estimated_hours")
        blk = dependents.get(id_of(t), 0)

        raw.append({
            "t": t,
            "days": days_until,
            "importance": imp,
            "effort": effort,
            "blocking": blk,
        })
        if days_until is not None:
            min_days = min(min_days, days_until)
            max_days = max(max_days, days_until)
        if isinstance(effort, (int, float)):
            min_effort = min(min_effort, effort)
            max_effort = max(max_effort, effort)

    if min_effort == float("inf"):
        min_effort, max_effort = 0, 1

    # Scoring
    scored: List[Dict] = []
    for item in raw:
        t = item["t"]
        title = t.get("title") or "Untitled"
        due_days = item["days"]
        imp = item.get("importance")
        effort = item.get("effort")
        blk = item.get("blocking", 0)

        explanation_parts: List[str] = []
        valid = True

        # Validate fields
        if due_days is None:
            explanation_parts.append("Missing or invalid due_date; treated as low urgency.")
        if not isinstance(imp, int) or not (1 <= imp <= 10):
            explanation_parts.append("Importance missing or out of range; defaulted to 5.")
            imp = 5
        if not isinstance(effort, (int, float)) or effort <= 0:
            explanation_parts.append("Effort missing or invalid; defaulted to 1.")
            effort = 1

        # Urgency score: invert days (closer due -> higher). Overdue gets strong boost but clamped.
        if due_days is None:
            n_urg = 0.0
        else:
            if due_days < 0:
                overdue_days = min(abs(due_days), cfg.overdue_max_boost_days)
                # map [1..max] to [0.7..1.0]
                n_urg = 0.7 + 0.3 * _normalize(overdue_days, 1, cfg.overdue_max_boost_days)
                explanation_parts.append("Overdue task gets a strong urgency boost.")
            else:
                # Closer deadlines -> higher urgency; map days to inverted scale
                # If max_days == 0 (all today), set high urgency
                base = 1.0 - _normalize(due_days, 0, max(1, max_days))
                n_urg = max(0.0, base)
                if due_days <= 3:
                    explanation_parts.append("Due soon (≤3 days).")

        # Importance normalized from 1..10
        n_imp = _normalize(float(imp), 1.0, 10.0)

        # Effort: smaller is better -> invert normalization
        n_eff = 1.0 - _normalize(float(effort), float(min_effort), float(max_effort or 1))

        # Blocking: more dependents -> higher
        # Normalize by max dependents in set
        max_blk = max((r.get("blocking", 0) for r in raw), default=0)
        n_blk = 0.0 if max_blk == 0 else _normalize(float(blk), 0.0, float(max_blk))
        if blk > 0:
            explanation_parts.append(f"Blocks {blk} task(s).")

        score = wu * n_urg + wi * n_imp + we * n_eff + wb * n_blk

        # Priority label
        if score >= 0.66:
            priority = "High"
        elif score >= 0.33:
            priority = "Medium"
        else:
            priority = "Low"

        explanation = "; ".join(explanation_parts) or "Balanced by urgency, importance, effort, and blocking."

        enriched = dict(t)
        enriched.update({
            "score": round(float(score), 4),
            "priority": priority,
            "explanation": explanation,
        })
        scored.append(enriched)

    # Sort by score descending, tie-breakers: earlier due date, higher importance, lower effort
    def sort_key(x: Dict):
        d = _parse_date(x.get("due_date"))
        return (
            -x["score"],
            (d or date.max),
            -int(x.get("importance", 5) or 5),
            float(x.get("estimated_hours", 1) or 1),
        )

    scored.sort(key=sort_key)

    cycles = detect_cycles(tasks)
    return scored, cycles
