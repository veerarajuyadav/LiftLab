import unittest
from datetime import datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.analysis.rpe import (
    SquatRPEAnalyzer,
    aggregate_historical_rpe,
    calculate_rep_degradation,
    parse_rpe_range,
)
from app.database import SessionLocal
from app.main import app
from app.models import AnalysisResult, RPEEstimation, Set


def rep(confidence=0.9, ascent=1.0, duration=2.0):
    return type(
        "Rep",
        (),
        {
            "confidence": confidence,
            "ascent_duration_seconds": ascent,
            "duration_seconds": duration,
        },
    )()


class RPETests(unittest.TestCase):
    def test_rpe_range_parsing_preserves_single_values_and_order(self):
        self.assertEqual(parse_rpe_range(8, 7), (7, 8))
        self.assertEqual(parse_rpe_range(7.5, None), (7.5, 7.5))
        self.assertIsNone(parse_rpe_range(None, None))

    def test_reliable_squat_estimate_uses_duration_degradation(self):
        result = SquatRPEAnalyzer().analyze(
            quality_status="RELIABLE",
            measurement_confidence=0.8,
            reps=[rep(ascent=1.0), rep(ascent=1.12), rep(ascent=1.10)],
            target_rpe=(7, 8),
            reported_rpe=None,
            planned_reps=2,
            rep_consistency=0.9,
        )
        self.assertEqual(result.estimated_rpe_min, 7.0)
        self.assertEqual(result.estimated_rpe_max, 8.0)
        self.assertEqual(result.degradation, "Moderate")
        self.assertEqual(result.confidence, "Moderate")

    def test_rpe_uses_four_valid_reps_and_excludes_low_confidence_rep(self):
        result = SquatRPEAnalyzer().analyze(
            quality_status="RELIABLE",
            measurement_confidence=0.8,
            reps=[
                rep(ascent=1.0, duration=2.0),
                rep(ascent=1.05, duration=2.0),
                rep(ascent=1.10, duration=1.9),
                rep(confidence=0.4, ascent=1.8, duration=1.0),
                rep(ascent=1.12, duration=1.8),
            ],
            target_rpe=None,
            reported_rpe=None,
            planned_reps=4,
            rep_consistency=0.9,
        )
        self.assertTrue(result.evidence_available)
        self.assertIn("4 valid repetitions detected", result.supporting_evidence)
        self.assertIn("rep duration changed by -10.0%", result.degradation_evidence)

    def test_target_rpe_does_not_change_estimate(self):
        analyzer = SquatRPEAnalyzer()
        common = dict(
            quality_status="RELIABLE",
            measurement_confidence=0.8,
            reps=[rep(), rep(ascent=1.12), rep(ascent=1.10)],
            reported_rpe=None,
            planned_reps=2,
            rep_consistency=0.9,
        )
        first = analyzer.analyze(target_rpe=(7, 8), **common)
        second = analyzer.analyze(target_rpe=(9, 10), **common)
        self.assertEqual(
            (first.estimated_rpe_min, first.estimated_rpe_max),
            (second.estimated_rpe_min, second.estimated_rpe_max),
        )

    def test_reported_rpe_does_not_change_estimate(self):
        analyzer = SquatRPEAnalyzer()
        common = dict(
            quality_status="RELIABLE",
            measurement_confidence=0.8,
            reps=[rep(), rep(ascent=1.12), rep(ascent=1.10)],
            target_rpe=(7, 8),
            planned_reps=2,
            rep_consistency=0.9,
        )
        first = analyzer.analyze(reported_rpe=(6, 6), **common)
        second = analyzer.analyze(reported_rpe=(9, 9), **common)
        self.assertEqual(
            (first.estimated_rpe_min, first.estimated_rpe_max),
            (second.estimated_rpe_min, second.estimated_rpe_max),
        )

    def test_insufficient_quality_never_creates_numeric_estimate(self):
        result = SquatRPEAnalyzer().analyze(
            quality_status="INSUFFICIENT",
            measurement_confidence=0.9,
            reps=[rep(), rep()],
            target_rpe=(7, 8),
            reported_rpe=None,
            planned_reps=2,
            rep_consistency=0.9,
        )
        self.assertIsNone(result.estimated_rpe_min)
        self.assertFalse(result.evidence_available)
        self.assertEqual(result.reason, "insufficient_independent_evidence")

    def test_reported_and_estimated_disagreement_is_not_a_correction(self):
        result = SquatRPEAnalyzer().analyze(
            quality_status="RELIABLE",
            measurement_confidence=0.8,
            reps=[rep(), rep(ascent=1.01), rep(ascent=1.02)],
            target_rpe=(7, 8),
            reported_rpe=(5, 5),
            planned_reps=2,
            rep_consistency=0.9,
        )
        self.assertEqual(result.comparison_state, "REPORTED_ESTIMATE_DISAGREEMENT")
        self.assertIn("lower", result.comparison_observation or "")

    def test_degradation_without_duration_is_unknown(self):
        result = calculate_rep_degradation([rep(ascent=None, duration=None), rep(ascent=None, duration=None)])
        self.assertEqual(result[0], "Unknown")
        self.assertIn("duration evidence unavailable", result[1])

    def test_historical_aggregation_uses_only_stored_values(self):
        result = aggregate_historical_rpe([
            {"video_id": 1, "reported_rpe": 7.0, "estimated_rpe": 7.5},
            {"video_id": 2, "reported_rpe": None, "estimated_rpe": None},
        ])
        self.assertEqual(result["sample_count"], 2)
        self.assertEqual(result["reported_sample_count"], 1)
        self.assertEqual(result["estimated_rpe_median"], 7.5)

    def test_api_persists_valid_and_unavailable_results_idempotently(self):
        client = TestClient(app)
        first = client.get("/api/videos/3/rpe")
        second = client.get("/api/videos/3/rpe")
        unavailable = client.get("/api/videos/4/rpe")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(unavailable.status_code, 200)
        self.assertEqual(first.json()["estimate"]["estimated_rpe_min"], 8.0)
        self.assertIsNone(unavailable.json()["estimate"]["estimated_rpe_min"])

        with SessionLocal() as db:
            analysis = db.scalar(
                select(AnalysisResult).where(AnalysisResult.video_id == 3)
            )
            records = db.query(RPEEstimation).filter_by(
                analysis_result_id=analysis.id,
                estimator_version="squat-independent-evidence-v2",
            ).all()
            self.assertEqual(len(records), 1)
            unavailable_analysis = db.scalar(
                select(AnalysisResult).where(AnalysisResult.video_id == 4)
            )
            unavailable_record = db.query(RPEEstimation).filter_by(
                analysis_result_id=unavailable_analysis.id,
                estimator_version="squat-independent-evidence-v2",
            ).one()
            self.assertIsNone(unavailable_record.estimated_rpe_min)
            self.assertEqual(unavailable_record.reason, "insufficient_independent_evidence")

    def test_programmed_and_detected_rep_counts_remain_distinct(self):
        client = TestClient(app)
        response = client.get("/api/videos/3")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        analysis = payload["analysis_result"]
        self.assertEqual(analysis["total_reps"], 4)
        self.assertEqual(len(analysis["reps"]), 4)
        with SessionLocal() as db:
            selected_set = db.get(Set, payload["set_id"])
            self.assertEqual(selected_set.planned_reps, 4)
            self.assertNotEqual(selected_set.planned_reps, None)

    def test_estimator_version_allows_a_distinct_record(self):
        client = TestClient(app)
        self.assertEqual(client.get("/api/videos/3/rpe").status_code, 200)
        with SessionLocal() as db:
            analysis = db.scalar(
                select(AnalysisResult).where(AnalysisResult.video_id == 3)
            )
            current = db.query(RPEEstimation).filter_by(
                analysis_result_id=analysis.id,
                estimator_version="squat-independent-evidence-v2",
            ).one()
            alternate = RPEEstimation(
                analysis_result_id=analysis.id,
                estimator_version="test-version",
                estimated_rpe_min=current.estimated_rpe_min,
                estimated_rpe_max=current.estimated_rpe_max,
                confidence=current.confidence,
                estimation_method=current.estimation_method,
                evidence_available=current.evidence_available,
                evidence_limitations=current.evidence_limitations,
                degradation=current.degradation,
                degradation_evidence=current.degradation_evidence,
                supporting_evidence=current.supporting_evidence,
                comparison_state=current.comparison_state,
                comparison_observation=current.comparison_observation,
                reason=current.reason,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(alternate)
            db.commit()
            self.assertEqual(
                db.query(RPEEstimation).filter_by(analysis_result_id=analysis.id).count(),
                2,
            )
            db.delete(alternate)
            db.commit()


if __name__ == "__main__":
    unittest.main()
