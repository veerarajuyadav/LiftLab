import unittest
from types import SimpleNamespace

from app.analysis.professional_coaching import (
    generate_professional_coaching,
    calculate_prescription_load,
    intervention_effectiveness,
)


class ProfessionalCoachingTests(unittest.TestCase):
    def comparison(self, difference: float = 6.6) -> SimpleNamespace:
        return SimpleNamespace(
            category="DEPTH",
            metric="knee_angle_bottom",
            severity="MEANINGFUL_VARIATION",
            rep_a=1,
            rep_b=2,
            difference=difference,
            value_a=45.537,
            value_b=52.143,
        )

    def test_depth_issue_generates_specific_working_load_prescription(self) -> None:
        level, result, _ = generate_professional_coaching(
            exercise="Squat",
            quality="RELIABLE",
            view="UNKNOWN",
            comparisons=[self.comparison()],
            reference_load=115,
        )
        self.assertEqual(level, "OBSERVATIONAL")
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.exercise, "Paused squat")
        self.assertEqual((result.sets, result.reps), (3, 3))
        self.assertEqual(result.load_reference, "analyzed_working_load")
        self.assertEqual((result.prescribed_load_min_kg, result.prescribed_load_max_kg), (80.0, 92.5))
        self.assertEqual((result.target_rpe_min, result.target_rpe_max), (6.0, 7.0))

    def test_user_confirmation_is_optional_and_mixed(self) -> None:
        _, result, _ = generate_professional_coaching(
            exercise="Squat",
            quality="RELIABLE",
            view="UNKNOWN",
            comparisons=[self.comparison()],
            reference_load=115,
            user_confirmed=[SimpleNamespace(category="DEPTH_INCONSISTENCY")],
        )
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result.source, "MIXED")

    def test_no_issue_and_insufficient_are_not_prescriptions(self) -> None:
        level, result, _ = generate_professional_coaching(
            exercise="Squat", quality="RELIABLE", view="SIDE", comparisons=[], reference_load=115
        )
        self.assertEqual(level, "NO_CORRECTION_REQUIRED")
        self.assertIsNone(result)
        level, result, _ = generate_professional_coaching(
            exercise="Squat", quality="INSUFFICIENT", view="UNKNOWN",
            comparisons=[self.comparison()], reference_load=115,
        )
        self.assertEqual(level, "INSUFFICIENT")
        self.assertIsNone(result)

    def test_unsupported_exercise_is_explicit(self) -> None:
        level, result, _ = generate_professional_coaching(
            exercise="Bench Press", quality="RELIABLE", view="UNKNOWN",
            comparisons=[], reference_load=100,
        )
        self.assertEqual(level, "NOT_IMPLEMENTED")
        self.assertIsNone(result)

    def test_intervention_effectiveness_is_numeric_and_conservative(self) -> None:
        self.assertEqual(intervention_effectiveness(6.6, 2.1), "IMPROVED")
        self.assertEqual(intervention_effectiveness(2.1, 6.6), "WORSE")
        self.assertEqual(intervention_effectiveness(None, 2.1), "INCONCLUSIVE")

    def test_load_helper_prefers_one_rm_then_e1rm_then_working_load(self) -> None:
        self.assertEqual(
            calculate_prescription_load(
                current_1rm=150, e1rm=145, working_load=115,
                percentage_min=0.675, percentage_max=0.675,
            ),
            (100.0, 102.5, "1RM", 150),
        )
        self.assertEqual(
            calculate_prescription_load(
                current_1rm=None, e1rm=None, working_load=115,
                percentage_min=0.70, percentage_max=0.80,
            ),
            (80.0, 92.5, "analyzed_working_load", 115),
        )


if __name__ == "__main__":
    unittest.main()
