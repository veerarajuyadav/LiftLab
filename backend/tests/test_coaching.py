import unittest
from types import SimpleNamespace

from app.analysis.coaching import generate_coaching, intervention_status


class CoachingTests(unittest.TestCase):
    def comparison(self, category: str, metric: str) -> SimpleNamespace:
        return SimpleNamespace(
            category=category,
            metric=metric,
            severity="MEANINGFUL_VARIATION",
            rep_a=1,
            rep_b=2,
            difference=6.6,
            value_a=45.537,
            value_b=52.143,
        )

    def test_insufficient_quality_generates_no_coaching(self) -> None:
        level, recommendations, limitations = generate_coaching(
            quality="INSUFFICIENT",
            view="UNKNOWN",
            comparisons=[self.comparison("DEPTH", "knee_angle_bottom")],
        )
        self.assertEqual(level, "INSUFFICIENT")
        self.assertEqual(recommendations, [])
        self.assertTrue(limitations)

    def test_unknown_camera_is_observational_not_depth_diagnosis(self) -> None:
        level, recommendations, _ = generate_coaching(
            quality="RELIABLE",
            view="UNKNOWN",
            comparisons=[self.comparison("DEPTH", "knee_angle_bottom")],
        )
        self.assertEqual(level, "OBSERVATIONAL")
        self.assertEqual(recommendations[0].source, "CV")
        self.assertIn("cannot independently confirm", recommendations[0].limitation)

    def test_user_confirmation_remains_distinct_and_mixes_source(self) -> None:
        level, recommendations, _ = generate_coaching(
            quality="RELIABLE",
            view="UNKNOWN",
            comparisons=[self.comparison("DEPTH", "knee_angle_bottom")],
            user_confirmed=[SimpleNamespace(category="DEPTH_INCONSISTENCY")],
        )
        self.assertEqual(level, "OBSERVATIONAL")
        self.assertEqual(recommendations[0].source, "MIXED")
        self.assertEqual(recommendations[0].user_evidence, None)
        self.assertIn("consistent with the athlete-reported", recommendations[0].combined_interpretation)

    def test_limited_quality_is_conservative(self) -> None:
        level, recommendations, _ = generate_coaching(
            quality="LIMITED",
            view="SIDE",
            comparisons=[self.comparison("DEPTH", "knee_angle_bottom")],
        )
        self.assertEqual(level, "LIMITED")
        self.assertEqual(recommendations[0].evidence_level, "LIMITED")

    def test_no_actionable_pattern_has_no_recommendation(self) -> None:
        level, recommendations, limitations = generate_coaching(
            quality="RELIABLE",
            view="SIDE",
            comparisons=[],
        )
        self.assertEqual(level, "OBSERVATIONAL")
        self.assertEqual(recommendations, [])
        self.assertTrue(limitations)

    def test_user_only_observation_is_not_presented_as_cv(self) -> None:
        level, recommendations, _ = generate_coaching(
            quality="RELIABLE",
            view="UNKNOWN",
            comparisons=[],
            user_confirmed=[SimpleNamespace(category="DEPTH_INCONSISTENCY")],
        )
        self.assertEqual(level, "OBSERVATIONAL")
        self.assertEqual(recommendations[0].source, "USER")
        self.assertIn("not independently confirmed", recommendations[0].limitation)

    def test_intervention_status_is_evidence_bounded(self) -> None:
        self.assertEqual(intervention_status(6.6, 2.1), "IMPROVED")
        self.assertEqual(intervention_status(2.1, 6.6), "WORSENED")
        self.assertEqual(intervention_status(2.1, 2.1), "UNCHANGED")
        self.assertEqual(intervention_status(None, 2.1), "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
