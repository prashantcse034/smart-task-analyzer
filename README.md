# Smart Task Analyzer

A mini-application that scores and prioritizes tasks based on urgency, importance, effort, and dependency impact. Backend is Django, frontend is HTML/CSS/JS.

## Setup Instructions

1) Create and activate a virtual environment (Windows PowerShell):

```
python -m venv venv
.\nvenv\Scripts\pip.exe install -r requirements.txt
```

2) Apply migrations and run the server:

```
.
\venv\Scripts\python.exe manage.py migrate
.
\venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

3) Open the frontend:

- Open `frontend/index.html` in your browser.
- The UI sends requests to `http://127.0.0.1:8000/api/tasks/analyze/`.

## API

- POST `/api/tasks/analyze/?strategy=<smart|fastest|impact|deadline>`
  - Body: JSON array of tasks with keys: `title`, `due_date` (YYYY-MM-DD), `estimated_hours`, `importance` (1–10), `dependencies` (list)
  - Returns: scored and sorted tasks, `cycles` (circular dependencies), and `strategy`.
- GET `/api/tasks/suggest/?strategy=<...>`
  - Uses DB tasks (Task model) and returns top 3 suggestions with explanations.

## Algorithm Explanation (approx 350 words)

The Smart Task Analyzer computes a priority `score` in the range [0,1] by combining four normalized factors: urgency, importance, effort, and blocking (how many tasks depend on a given task). The algorithm is configurable via built-in strategies and optional weight overrides.

1) Urgency measures how soon a task is due. We parse `due_date` and compute `days_until_due`. For future dates, we invert the distance so earlier deadlines score higher. For overdue tasks, we apply a strong boost, clamped to a maximum window (7 days by default) to prevent extreme dominance. Tasks with missing or invalid dates receive a low urgency contribution. A task due within three days receives a “due soon” note.

2) Importance is a user-provided integer (1–10). We normalize it to [0,1]. If missing or out of range, we default to 5 (mid-level importance) to be resilient to imperfect inputs.

3) Effort is treated as a “quick wins” signal: lower effort is better. We normalize effort across the input set and invert it so that smaller values contribute more to the score. Invalid or missing effort defaults to 1.

4) Blocking reflects the number of other tasks that depend on a task. We count dependents across the input set and normalize by the maximum. This factor is deliberately lightweight but ensures tasks that unblock many others receive a modest boost.

The final score is a weighted sum of the four normalized factors. Strategy presets adjust these weights: “Fastest Wins” emphasizes effort; “High Impact” emphasizes importance; “Deadline Driven” emphasizes urgency; “Smart Balance” balances all factors. The algorithm outputs a `priority` label (High/Medium/Low) using score thresholds, plus an `explanation` string that captures key reasons (overdue boost, due soon, blocking count, defaults used) to enhance transparency.

To guard against structural issues, we detect circular dependencies using DFS on the dependency graph and return all detected cycles. Sorting is stable with tiebreakers: higher score, earlier due date, higher importance, and lower effort.

## Design Decisions

- Normalize each factor to make weights meaningful across diverse inputs.
- Clamp overdue urgency to avoid runaway scores.
- Favor transparency by returning explanations and cycles.
- Keep dependencies lightweight (no database required for analyze endpoint).

## Time Breakdown (approx.)

- Project/Django setup: 20 min
- Scoring algorithm + validation: 50 min
- API endpoints + routing: 25 min
- Frontend UI + wiring: 45 min
- Tests + polish: 30 min

## Bonus Challenges

- Implemented: Circular dependency detection and UI warning.
- Not implemented: Holiday/weekend intelligence, Eisenhower matrix, learning system.

## Future Improvements

- Persist user-defined weight presets and collect feedback to tune weights.
- Add optional business calendars for urgency (skip weekends/holidays).
- Provide dependency graph visualization in UI.
- Add pagination and task grouping (by priority or due window).
