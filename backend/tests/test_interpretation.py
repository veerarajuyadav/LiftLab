import unittest

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.analysis.interpretation import generate_interpretation
from app.database import SessionLocal
from app.main import app
from app.models import AnalysisResult, PersonalInterpretation


def observation(category="TORSO", value=3.2, baseline=3.0, deviation=0.2, metric="torso_angle_ascent_change"):
    return type(
        "Observation",
        (),
        {
            "id": None,
            "category": category,
            "metric": metric,
            "observed_value": value,
            "baseline_value": baseline,
            "deviation": deviation,
            "evidence": "Stored measurement evidence.",
        },
    )()


def baseline(median=3.0, mad=1.5, videos=3, state="ESTABLISHED"):
    return {
        "state": state,
        "videos_included": videos,
        "metrics": [
            {"key": "torso_angle_ascent_change", "median": median, "mad": mad},
            {"key": "rep_consistency", "median": 0.9, "mad": 0.05},
        ],
    }


class InterpretationTests(unittest.TestCase):
    def test_insufficient_quality_has_no_meaningful_interpretation(self):
        result = generate_interpretation(
            analysis_quality="INSUFFICIENT",
            observations=[observation()],
            baseline=baseline(),
            rpe=None,
            training_context={},
        )
        self.assertEqual(result.status, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(len(result.interpretations), 1)
        self.assertEqual(result.interpretations[0].category, "OVERALL")

    def test_unavailable_baseline_is_explicit(self):
        result = generate_interpretation(
            analysis_quality="RELIABLE",
            observations=[observation()],
            baseline=None,
            rpe=None,
            training_context={},
        )
        self.assertEqual(result.status, "INSUFFICIENT_EVIDENCE")
        self.assertIn("without a personal-deviation conclusion", result.interpretations[0].statement)

    def test_within_baseline_produces_no_actionable_deviation(self):
        result = generate_interpretation(
            analysis_quality="RELIABLE",
            observations=[observation(value=3.2, baseline=3.0, deviation=0.2)],
            baseline=baseline(),
            rpe=None,
            training_context={},
        )
        self.assertEqual(result.status, "STABLE")
        self.assertIn("No actionable deviation", result.interpretations[-1].statement)

    def test_meaningful_deviation_avoids_diagnosis(self):
        result = generate_interpretation(
            analysis_quality="RELIABLE",
            observations=[observation(value=8.3, baseline=3.1, deviation=5.2)],
            baseline=baseline(median=3.1, mad=1.8),
            rpe=None,
            training_context={},
        )
        self.assertEqual(result.status, "MEANINGFUL_DEVIATION")
        text = " ".join(item.statement for item in result.interpretations)
        self.assertIn("different movement strategy", " ".join(
            item.evidence[1] for item in result.interpretations if len(item.evidence) > 1
        ))
        self.assertNotIn("weak", text.lower())
        self.assertNotIn("diagnos", text.lower())

    def test_conflicting_metrics_produce_mixed_evidence(self):
        result = generate_interpretation(
            analysis_quality="RELIABLE",
            observations=[
                observation(value=8.3, baseline=3.1, deviation=5.2),
                observation(
                    category="REPETITION_CONSISTENCY",
                    value=0.9,
                    baseline=0.9,
                    deviation=0,
                    metric="rep_consistency",
                ),
            ],
            baseline=baseline(median=3.1, mad=1.8),
            rpe=None,
            training_context={},
        )
        self.assertEqual(result.status, "MIXED_EVIDENCE")

    def test_api_persists_versioned_interpretation_records(self):
        response = TestClient(app).get("/api/videos/4/interpretation")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["interpretation_version"], "personal-interpretation-v1")
        with SessionLocal() as db:
            analysis = db.scalar(select(AnalysisResult).where(AnalysisResult.video_id == 4))
            records = db.query(PersonalInterpretation).filter_by(
                analysis_result_id=analysis.id,
                interpretation_version="personal-interpretation-v1",
            ).all()
            self.assertTrue(records)
            self.assertTrue(any(record.category == "OVERALL" for record in records))


if __name__ == "__main__":
    unittest.main()
