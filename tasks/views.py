from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.views.decorators.csrf import csrf_exempt
import json
from typing import Any, Dict, List

from .models import Task
from .serializers import validate_tasks_payload
from .scoring import calculate_scores, ScoreConfig

# Create your views here.

def _get_strategy_and_weights(params) -> ScoreConfig:
    strategy = (params.get("strategy") or "smart").lower()
    try:
        wu = float(params.get("w_urgency")) if params.get("w_urgency") is not None else None
        wi = float(params.get("w_importance")) if params.get("w_importance") is not None else None
        we = float(params.get("w_effort")) if params.get("w_effort") is not None else None
        wb = float(params.get("w_blocking")) if params.get("w_blocking") is not None else None
    except ValueError:
        wu = wi = we = wb = None

    cfg = ScoreConfig(strategy=strategy)
    if all(v is not None for v in [wu, wi, we, wb]):
        cfg.weight_urgency = wu  # type: ignore
        cfg.weight_importance = wi  # type: ignore
        cfg.weight_effort = we  # type: ignore
        cfg.weight_blocking = wb  # type: ignore
    return cfg


@csrf_exempt
@require_POST
def analyze_tasks(request):
    try:
        payload = json.loads(request.body.decode("utf-8") or "[]")
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    tasks = validate_tasks_payload(payload)
    cfg = _get_strategy_and_weights(request.GET)
    scored, cycles = calculate_scores(tasks, cfg)

    return JsonResponse({
        "strategy": cfg.strategy,
        "count": len(scored),
        "cycles": cycles,
        "results": scored,
    }, safe=False)


@require_GET
def suggest_tasks(request):
    cfg = _get_strategy_and_weights(request.GET)
    # Pull tasks from DB
    qs = Task.objects.all()
    tasks: List[Dict[str, Any]] = []
    for t in qs:
        tasks.append({
            "id": t.id,
            "title": t.title,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "estimated_hours": t.estimated_hours,
            "importance": t.importance,
            "dependencies": t.dependencies or [],
        })

    scored, cycles = calculate_scores(tasks, cfg)
    top3 = scored[:3]
    return JsonResponse({
        "strategy": cfg.strategy,
        "cycles": cycles,
        "suggestions": top3,
    })
