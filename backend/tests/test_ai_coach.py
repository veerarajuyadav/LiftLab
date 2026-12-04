import json
import unittest

from app.ai.provider import LocalModelProvider
from app.ai.response import parse_coach_response
from app.ai.tools import CoachToolRegistry
from app.ai.validator import validate_recommendation
from app.ai.service import AICoachService
from tests.ai_evaluation_questions import EVALUATION_QUESTIONS


class AICoachTests(unittest.TestCase):
    def test_unconfigured_provider_is_explicitly_unavailable(self):
        provider = LocalModelProvider(provider="", model="", base_url="")
        self.assertFalse(provider.is_configured())

    def test_structured_response_parses_optional_recommendation(self):
        response = parse_coach_response(json.dumps({
            "summary": "The recent trend is mixed.",
            "current_situation": "Recent training data is available.",
            "evidence": [{"statement": "Two recent sets are recorded.", "source": "TRAINING_HISTORY"}],
            "hypotheses": ["Load may be progressing slowly."],
            "missing_information": ["No recovery check-in is available."],
            "recommendation": None,
            "why": "The available data does not support a precise change.",
            "reassessment": "Review the next two comparable sessions.",
            "confidence": "LIMITED",
            "limitations": ["Recovery data is unavailable."],
        }))
        self.assertIsNone(response.recommendation)
        self.assertEqual(response.evidence[0]["source"], "TRAINING_HISTORY")

    def test_malformed_structured_response_is_rejected(self):
        with self.assertRaises(ValueError):
            parse_coach_response("not json")

    def test_tool_registry_is_read_only_and_traced(self):
        registry = CoachToolRegistry(
            {"recovery": {"status": "INSUFFICIENT_DATA"}},
            [],
        )
        result = registry.call("get_recovery_summary")
        self.assertEqual(result["status"], "INSUFFICIENT_DATA")
        self.assertEqual(registry.traces[0].tool, "get_recovery_summary")
        with self.assertRaises(ValueError):
            registry.call("write_training_program")

    def test_validator_rejects_unvalidated_one_rm_and_pain(self):
        result = validate_recommendation(
            {
                "action": "Increase the next session",
                "exercise": "Squat",
                "load": "80% e1RM",
                "sets": 3,
                "reps": 5,
                "target_rpe": 8,
            },
            available_exercises={"squat"},
            data_quality={"validated_1rm": "UNAVAILABLE", "recovery": "AVAILABLE"},
            pain_present=True,
        )
        self.assertEqual(result.status, "REJECTED")
        self.assertEqual(len(result.errors), 2)

    def test_validator_accepts_catalog_name_case_insensitively(self):
        result = validate_recommendation(
            {"action": "Practice", "exercise": "Paused Squat", "sets": 3, "reps": 3},
            available_exercises={"paused squat"},
            data_quality={"validated_1rm": "UNAVAILABLE", "recovery": "AVAILABLE"},
            pain_present=False,
        )
        self.assertEqual(result.status, "APPROVED_FOR_REVIEW")

    def test_relevant_tools_include_rpe_for_rpe_questions(self):
        tools = AICoachService._relevant_tools("What was my RPE on my last squat session?")
        self.assertIn("get_recent_rpe", tools)

    def test_evaluation_dataset_has_at_least_thirty_questions(self):
        self.assertGreaterEqual(len(EVALUATION_QUESTIONS), 30)

    def test_context_selection_is_question_specific_and_preserves_provenance(self):
        context = {
            "context_version": "coach-context-v1",
            "profile": {"name": "Veera", "experience_level": "Intermediate", "bodyweight_kg": 82.4, "weight_class": "83kg", "goals": {}},
            "current_training": {
                "phase": {"phase": 3},
                "load": {"status": "AVAILABLE", "last_7d_sessions": 3, "last_7d_volume_kg": 5000},
                "performance": {
                    "squat": {"data_state": "AVAILABLE", "best_recent_e1rm": 165.0, "trend": "STABLE", "consistency": "HIGH", "recent_sets": [{"date": "2026-10-01", "weight_kg": 150, "reps": 2, "reported_rpe": "8", "target_rpe": "8", "e1rm": 160.0}]},
                    "bench": {"data_state": "AVAILABLE", "best_recent_e1rm": 110.0, "trend": "IMPROVING", "consistency": "HIGH", "recent_sets": [{"date": "2026-10-01", "weight_kg": 100, "reps": 2, "reported_rpe": "8", "target_rpe": "8", "e1rm": 106.7}]},
                },
            },
            "recovery": {"status": "INSUFFICIENT_DATA"},
            "baseline": {"squat": {"data_state": "LIMITED"}},
            "plateau": {"squat": {"status": "NOT_DETECTED"}, "bench": {"status": "NOT_DETECTED"}},
            "relative_lift_status": {"squat": {"status": "STABLE"}, "bench": {"status": "IMPROVING"}},
            "video_context": {"recent": [{"video_id": 1, "lift": "squat", "quality": "RELIABLE"}]},
            "data_quality": {"recovery": "INSUFFICIENT_DATA", "performance": {"squat": "AVAILABLE", "bench": "AVAILABLE"}},
            "decision_boundary": "Context only.",
        }
        rpe_ctx, rpe_intent, rpe_budget = AICoachService._select_prompt_context(context, "What was my last squat RPE?")
        self.assertEqual(rpe_intent, "rpe_lookup")
        self.assertEqual(rpe_budget, 576)
        self.assertIn("squat", rpe_ctx["performance"])
        self.assertNotIn("bench", rpe_ctx["performance"])
        self.assertNotIn("video_context", rpe_ctx)
        self.assertEqual(rpe_ctx["data_quality"]["validated_1rm"], "UNAVAILABLE")

        e1rm_ctx, e1rm_intent, e1rm_budget = AICoachService._select_prompt_context(context, "What is my current squat e1RM?")
        self.assertEqual(e1rm_intent, "e1rm_lookup")
        self.assertEqual(e1rm_budget, 576)
        self.assertEqual(e1rm_ctx["performance"]["squat"]["e1rm_provenance"], "CALCULATED")
        self.assertEqual(e1rm_ctx["data_quality"]["validated_1rm"], "UNAVAILABLE")

        prog_ctx, prog_intent, prog_budget = AICoachService._select_prompt_context(context, "Why isn't my squat progressing?")
        self.assertEqual(prog_intent, "progression_programming")
        self.assertEqual(prog_budget, 768)
        self.assertIn("plateau", prog_ctx)
        self.assertIn("recovery", prog_ctx)
        self.assertIn("video_context", prog_ctx)


if __name__ == "__main__":
    unittest.main()
