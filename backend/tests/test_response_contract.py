import json
import unittest

from app.ai.response import parse_coach_response, repair_json_response
from app.ai.semantic import validate_semantic_response


def _base_response(**overrides):
    value = {
        "summary": "Calculated squat e1RM is 144.67 kg.",
        "current_situation": "Recent squat sets are recorded.",
        "evidence": [{
            "statement": "Calculated recent squat e1RM is 144.67 kg.",
            "source": "CALCULATED",
            "data_state": "CALCULATED",
        }],
        "hypotheses": [],
        "missing_information": [],
        "recommendation": None,
        "why": "Based on recent training history.",
        "reassessment": "Review next session.",
        "confidence": "MODERATE",
        "limitations": ["No validated true 1RM is recorded."],
    }
    value.update(overrides)
    return value


CONTEXT_AVAILABLE = {
    "data_quality": {"recovery": "AVAILABLE", "validated_1rm": "UNAVAILABLE"},
    "video_context": {"recent": []},
}


class ResponseContractTests(unittest.TestCase):
    def test_invalid_json_raises_value_error(self):
        with self.assertRaises(ValueError):
            parse_coach_response("completely invalid non-json text")

    def test_successful_json_repair_handles_trailing_comma_and_unclosed_brace(self):
        malformed = 'Here is the JSON:\n{"summary": "Ok.", "current_situation": "Fine.", "evidence": [], "hypotheses": [], "missing_information": [], "recommendation": null, "why": "Reason.", "reassessment": "Next.", "confidence": "HIGH", "limitations": [],'
        repaired = repair_json_response(malformed)
        parsed = parse_coach_response(repaired)
        self.assertEqual(parsed.summary, "Ok.")
        self.assertIsNone(parsed.recommendation)

    def test_failed_repair_missing_required_fields_raises_value_error(self):
        with self.assertRaises(ValueError):
            parse_coach_response('{"summary": "Only summary"}')

    def test_tested_one_rm_versus_calculated_e1rm(self):
        _, bad = validate_semantic_response(
            _base_response(summary="Your tested 1RM is 150 kg."),
            question="What is my current squat e1RM?",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=False,
        )
        self.assertIn("Response presents an unavailable validated 1RM.", bad.provenance_issues)

        _, conflated = validate_semantic_response(
            _base_response(summary="Your e1RM is your tested 1RM."),
            question="What is my current squat e1RM?",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=False,
        )
        self.assertIn("Response presents an unavailable validated 1RM.", conflated.provenance_issues)

        _, good = validate_semantic_response(
            _base_response(summary="Your calculated e1RM is 144.67 kg."),
            question="What is my current squat e1RM?",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=False,
        )
        self.assertEqual(good.status, "ACCEPTED")
        self.assertEqual(good.provenance_issues, [])

    def test_e1rm_versus_working_load(self):
        safe, result = validate_semantic_response(
            _base_response(
                summary="Use analyzed working load for paused squat.",
                recommendation={
                    "action": "Practice paused squat",
                    "exercise": "squat",
                    "load": "115 kg × 3 × 3",
                    "load_basis": "ANALYZED_WORKING_LOAD",
                    "sets": 3,
                    "reps": 3,
                    "target_rpe": "6-7",
                },
            ),
            question="Give me a squat intervention.",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=True,
        )
        self.assertEqual(result.status, "ACCEPTED")
        self.assertEqual(safe["recommendation"]["load_basis"], "ANALYZED_WORKING_LOAD")

    def test_unavailable_strength_data_is_preserved(self):
        safe, result = validate_semantic_response(
            _base_response(
                summary="Strength data is unavailable for this lift.",
                evidence=[{
                    "statement": "No recent sets are recorded.",
                    "source": "FACT",
                    "data_state": "UNAVAILABLE",
                }],
            ),
            question="What is my current deadlift e1RM?",
            context=CONTEXT_AVAILABLE,
            available_exercises={"deadlift"},
            recommendation_requested=False,
        )
        self.assertEqual(result.status, "ACCEPTED")
        self.assertEqual(safe["evidence"][0]["data_state"], "UNAVAILABLE")

    def test_factual_question_removes_unsolicited_recommendation(self):
        safe, result = validate_semantic_response(
            _base_response(recommendation={
                "action": "Add volume",
                "exercise": "squat",
                "load": "100 kg × 3 × 5",
                "load_basis": "PROGRAMMED_LOAD",
                "sets": 3,
                "reps": 5,
                "target_rpe": "7",
            }),
            question="What was my last squat RPE?",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=False,
        )
        self.assertIsNone(safe["recommendation"])
        self.assertEqual(result.status, "MODIFIED")

    def test_coaching_request_with_valid_recommendation(self):
        safe, result = validate_semantic_response(
            _base_response(recommendation={
                "action": "Perform paused squats",
                "exercise": "squat",
                "load": "100 kg × 3 × 3",
                "load_basis": "ANALYZED_WORKING_LOAD",
                "sets": 3,
                "reps": 3,
                "target_rpe": "7",
            }),
            question="Give me a squat intervention.",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=True,
        )
        self.assertEqual(result.status, "ACCEPTED")
        self.assertIsNotNone(safe["recommendation"])

    def test_coaching_request_with_insufficient_evidence(self):
        _, accepted = validate_semantic_response(
            _base_response(
                summary="Recovery data is insufficient to prescribe heavy training.",
                why="No recovery check-ins are available.",
                recommendation=None,
            ),
            question="Should I train heavy today?",
            context={"data_quality": {"recovery": "INSUFFICIENT_DATA"}, "video_context": {"recent": []}},
            available_exercises={"squat"},
            recommendation_requested=True,
        )
        self.assertEqual(accepted.status, "ACCEPTED")

        _, missing_explanation = validate_semantic_response(
            _base_response(
                summary="No change.",
                why="See above.",
                limitations=[],
                recommendation=None,
            ),
            question="Should I train heavy today?",
            context={"data_quality": {"recovery": "INSUFFICIENT_DATA"}, "video_context": {"recent": []}},
            available_exercises={"squat"},
            recommendation_requested=True,
        )
        self.assertIn(
            "Coaching request returned no recommendation without explaining insufficient evidence.",
            missing_explanation.violations,
        )

    def test_invalid_recommendation_rejection(self):
        safe, result = validate_semantic_response(
            _base_response(recommendation={
                "action": "Do magic",
                "exercise": "Made Up Squat",
                "load": "999% 1RM",
                "load_basis": "UNKNOWN",
                "sets": 3,
                "reps": 5,
                "target_rpe": "extreme",
            }),
            question="Give me a squat program.",
            context=CONTEXT_AVAILABLE,
            available_exercises={"squat"},
            recommendation_requested=True,
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertIsNone(safe["recommendation"])
        self.assertIn("INVALID_EXERCISE", result.violations)
        self.assertIn("INVALID_RPE_FORMAT", result.violations)


if __name__ == "__main__":
    unittest.main()
