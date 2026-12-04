import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from app.analysis.athlete_state import (
    build_coach_context,
    build_athlete_state,
    detect_plateaus,
    relative_lift_status,
    summarize_performance,
    summarize_recovery,
    summarize_training_load,
)


class AthleteStateTests(unittest.TestCase):
    def check_in(self, day: date, **values: object) -> SimpleNamespace:
        defaults = {
            "check_in_date": day,
            "sleep_hours": 7.5,
            "sleep_quality": 8,
            "readiness": 8,
            "soreness": 3,
            "energy": 8,
            "motivation": 8,
            "stress": 3,
            "pain_present": False,
            "pain_severity": None,
        }
        defaults.update(values)
        return SimpleNamespace(**defaults)

    def session(self, day: date, weight: float, reps: int, rpe: float = 7) -> SimpleNamespace:
        exercise = SimpleNamespace(lift_type="squat")
        training_set = SimpleNamespace(
            id=int(weight * 10 + reps),
            exercise=exercise,
            actual_weight_kg=weight,
            actual_reps=reps,
            actual_rpe_min=rpe,
            actual_rpe_max=rpe,
        )
        return SimpleNamespace(
            date=day,
            week_number=2,
            sets=[training_set],
            training_block=SimpleNamespace(id=1, name="Block", phase=None, total_weeks=10),
        )

    def test_recovery_uses_seven_day_trend_not_one_bad_night(self) -> None:
        today = date(2026, 12, 3)
        check_ins = [
            self.check_in(today - timedelta(days=offset))
            for offset in range(6)
        ]
        check_ins.append(self.check_in(today, sleep_hours=4, readiness=3, soreness=8, stress=9))
        summary = summarize_recovery(check_ins, as_of=today)
        self.assertEqual(summary["status"], "GOOD")
        self.assertEqual(summary["check_in_count"], 7)
        self.assertEqual(summary["sleep"]["trend"], "DECREASING")

    def test_recovery_classifies_poor_only_with_multiple_degraded_signals(self) -> None:
        today = date(2026, 12, 3)
        check_ins = [
            self.check_in(
                today - timedelta(days=offset),
                sleep_hours=5.5,
                readiness=4,
                soreness=8,
                stress=8,
            )
            for offset in range(3)
        ]
        self.assertEqual(summarize_recovery(check_ins, as_of=today)["status"], "POOR")

    def test_recovery_without_data_is_explicit(self) -> None:
        summary = summarize_recovery([], as_of=date(2026, 12, 3))
        self.assertEqual(summary["status"], "INSUFFICIENT_DATA")
        self.assertEqual(summary["sleep"]["data_state"], "UNAVAILABLE")

    def test_performance_calculates_labeled_e1rm_from_appropriate_sets(self) -> None:
        today = date(2026, 12, 3)
        performance = summarize_performance([
            self.session(today - timedelta(days=offset), 100 + offset * 2.5, 3)
            for offset in (12, 7, 2)
        ])
        rows = performance["squat"]["recent_sets"]
        self.assertEqual(rows[-1]["provenance"], "CALCULATED")
        self.assertEqual(rows[-1]["source_set_id"], 1053)
        self.assertEqual(performance["squat"]["data_state"], "AVAILABLE")

    def test_plateau_requires_an_observation_window(self) -> None:
        performance = {
            "squat": {
                "recent_sets": [{"e1rm": value, "reported_rpe": 7} for value in (130, 130.5, 129.5, 130)],
            },
            "bench": {"recent_sets": []},
            "deadlift": {"recent_sets": []},
        }
        result = detect_plateaus(performance)
        self.assertEqual(result["squat"]["status"], "POSSIBLE_PLATEAU")
        self.assertEqual(result["bench"]["status"], "INSUFFICIENT_DATA")

    def test_relative_status_is_not_a_universal_strength_judgement(self) -> None:
        performance = {
            "squat": {"best_recent_e1rm": 150, "trend": "INCREASING"},
            "bench": {"best_recent_e1rm": 105, "trend": "STABLE"},
            "deadlift": {"best_recent_e1rm": None, "trend": "INSUFFICIENT_DATA"},
        }
        result = relative_lift_status(performance)
        self.assertEqual(result["squat"]["status"], "RELATIVE_PROGRESS")
        self.assertEqual(result["bench"]["status"], "RELATIVE_STAGNATION")
        self.assertEqual(result["deadlift"]["status"], "INSUFFICIENT_DATA")
        self.assertIn("Athlete-specific", result["squat"]["comparison_scope"])

    def test_coach_context_preserves_decision_boundary(self) -> None:
        athlete = SimpleNamespace(
            id=1,
            name="Veera",
            experience_level="Intermediate",
            bodyweight=82.4,
            weight_class="83kg",
            primary_goal=None,
            secondary_goal=None,
            target_lift=None,
            target_value=None,
            target_date=None,
            competition_date=None,
            target_weight_class=None,
        )
        state = build_athlete_state(athlete, [], [], [])
        context = build_coach_context(state)
        self.assertEqual(context["context_version"], "coach-context-v1")
        self.assertIn("No automatic programming change", context["decision_boundary"])
