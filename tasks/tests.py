from django.test import TestCase
from datetime import date, timedelta

from .scoring import calculate_scores, ScoreConfig, detect_cycles

class ScoringAlgorithmTests(TestCase):
    def test_overdue_beats_future(self):
        today = date.today()
        tasks = [
            {"title": "Future", "due_date": (today + timedelta(days=7)).isoformat(), "estimated_hours": 2, "importance": 7, "dependencies": []},
            {"title": "Overdue", "due_date": (today - timedelta(days=2)).isoformat(), "estimated_hours": 2, "importance": 7, "dependencies": []},
        ]
        scored, _ = calculate_scores(tasks, ScoreConfig(strategy="smart"))
        self.assertEqual(scored[0]["title"], "Overdue")

    def test_fastest_prefers_low_effort(self):
        today = date.today().isoformat()
        tasks = [
            {"title": "High Impact Big Effort", "due_date": today, "estimated_hours": 10, "importance": 10, "dependencies": []},
            {"title": "Low Effort", "due_date": today, "estimated_hours": 1, "importance": 5, "dependencies": []},
        ]
        scored, _ = calculate_scores(tasks, ScoreConfig(strategy="fastest"))
        self.assertEqual(scored[0]["title"], "Low Effort")

    def test_cycle_detection(self):
        tasks = [
            {"title": "A", "due_date": None, "estimated_hours": 1, "importance": 5, "dependencies": ["B"]},
            {"title": "B", "due_date": None, "estimated_hours": 1, "importance": 5, "dependencies": ["C"]},
            {"title": "C", "due_date": None, "estimated_hours": 1, "importance": 5, "dependencies": ["A"]},
        ]
        _, cycles = calculate_scores(tasks, ScoreConfig(strategy="smart"))
        self.assertTrue(cycles, "Expected at least one cycle to be detected")
