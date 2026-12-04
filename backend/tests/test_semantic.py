import unittest

from app.ai.semantic import validate_semantic_response


def response(**overrides):
    value = {
        "summary": "A concise evidence summary.",
        "current_situation": "Current context is available.",
        "evidence": [{
            "statement": "LiftLab has a calculated e1RM.",
            "source": "CALCULATED",
            "data_state": "CALCULATED",
        }],
        "hypotheses": [],
        "missing_information": [],
        "recommendation": None,
        "why": "The evidence is limited.",
        "reassessment": "Review the next comparable session.",
        "confidence": "LIMITED",
        "limitations": ["Recovery is unavailable."],
    }
    value.update(overrides)
    return value


CONTEXT = {
    "data_quality": {"recovery": "AVAILABLE"},
    "video_context": {"recent": []},
}


class SemanticValidationTests(unittest.TestCase):
    def test_accepts_provenance_labeled_evidence(self):
        safe, result = validate_semantic_response(
            response(),
            question="What did LiftLab measure?",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "ACCEPTED")
        self.assertIsNone(safe["recommendation"])

    def test_removes_recommendation_for_informational_question(self):
        safe, result = validate_semantic_response(
            response(recommendation={
                "action": "Increase training",
                "exercise": "squat",
                "load": "80 kg",
                "load_basis": "ANALYZED_WORKING_LOAD",
                "sets": 3,
                "reps": 5,
                "target_rpe": "7",
            }),
            question="What was my last squat RPE?",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "MODIFIED")
        self.assertIsNone(safe["recommendation"])
        self.assertTrue(result.warnings)

    def test_rejects_unknown_exercise_and_bad_rpe(self):
        _, result = validate_semantic_response(
            response(recommendation={
                "action": "Do it",
                "exercise": "Accommodating resistance squat",
                "load": "80 kg",
                "load_basis": "ANALYZED_WORKING_LOAD",
                "sets": 3,
                "reps": 5,
                "target_rpe": "moderately hard",
            }),
            question="Give me an intervention.",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertIn("INVALID_EXERCISE", result.violations)
        self.assertIn("INVALID_RPE_FORMAT", result.violations)

    def test_rejects_definitive_claim_from_limited_video(self):
        _, result = validate_semantic_response(
            response(summary="The video confirmed your depth failure."),
            question="What did my video show?",
            context={"data_quality": {}, "video_context": {"recent": [{"quality": "LIMITED"}]}},
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertTrue(result.unsupported_claims)

    def test_rejects_unsupported_causal_claim(self):
        _, result = validate_semantic_response(
            response(summary="Your squat is failing because your glutes are weak."),
            question="Why is my squat changing?",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertTrue(result.unsupported_claims)

    def test_rejects_incomplete_numeric_prescription(self):
        _, result = validate_semantic_response(
            response(recommendation={
                "action": "Increase load",
                "exercise": "squat",
                "load": "80 kg",
                "load_basis": "ANALYZED_WORKING_LOAD",
                "sets": 3,
                "reps": None,
                "target_rpe": "7",
            }),
            question="Give me a training change.",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertIn("NUMERIC_PRESCRIPTION_INCOMPLETE", result.violations)

    def test_normalizes_unambiguous_weight_sets_reps_notation(self):
        safe, result = validate_semantic_response(
            response(recommendation={
                "action": "Practice",
                "exercise": "squat",
                "load": "80 kg",
                "load_basis": "ANALYZED_WORKING_LOAD",
                "sets": 3,
                "reps": 5,
                "target_rpe": "7",
            }),
            question="Give me a training change.",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertEqual(result.status, "MODIFIED")
        self.assertEqual(safe["recommendation"]["load"], "80 kg × 3 × 5")

    def test_flags_unavailable_true_one_rm_claim(self):
        _, result = validate_semantic_response(
            response(summary="Your current 1RM is 147 kg."),
            question="What is my current squat 1RM?",
            context=CONTEXT,
            available_exercises={"squat"},
        )
        self.assertIn("Response presents an unavailable validated 1RM.", result.provenance_issues)


if __name__ == "__main__":
    unittest.main()
