import unittest

from app.ai.evidence import EvidenceItem, EvidenceRegistry, build_evidence_registry, reconstruct_evidence
from app.ai.intent import classify_question_intent, select_tools_for_intent
from app.ai.semantic import validate_semantic_response


SAMPLE_CONTEXT = {
    "context_version": "coach-context-v1",
    "profile": {"name": "Veera", "goals": {"data_state": "UNAVAILABLE"}},
    "current_training": {
        "phase": {"block_name": "Phase 3", "week_number": 10, "total_weeks": 12},
        "load": {"last_7d_sessions": 3, "last_7d_volume_kg": 4905},
        "performance": {
            "squat": {
                "data_state": "AVAILABLE",
                "best_recent_e1rm": 144.67,
                "trend": "DECLINING",
                "recent_sets": [
                    {
                        "date": "2026-12-01",
                        "weight_kg": 130.0,
                        "reps": 3,
                        "reported_rpe": 7.25,
                        "target_rpe": "7-8",
                    }
                ],
            },
            "bench": {"data_state": "AVAILABLE", "best_recent_e1rm": 110.0, "trend": "IMPROVING", "recent_sets": []},
            "deadlift": {"data_state": "AVAILABLE", "best_recent_e1rm": 210.0, "trend": "STABLE", "recent_sets": []},
        },
    },
    "recovery": {"status": "INSUFFICIENT_DATA"},
    "baseline": {"squat": {"data_state": "LIMITED", "sample_count": 1}},
    "plateau": {"squat": {"status": "NOT_DETECTED"}},
    "video_context": {
        "recent": [
            {
                "video_id": 9,
                "lift": "squat",
                "quality": "RELIABLE",
                "camera_view": "UNKNOWN",
                "findings": [{"message": "Bottom knee angle varied across reps."}],
            }
        ]
    },
    "data_quality": {"recovery": "INSUFFICIENT_DATA", "validated_1rm": "UNAVAILABLE"},
}


class IntentAndEvidenceTests(unittest.TestCase):
    def test_thirty_intent_classification_cases(self):
        cases = [
            ("What was my last squat RPE?", "STRENGTH_LOOKUP", "squat", False),
            ("What is my current squat e1RM?", "STRENGTH_LOOKUP", "squat", False),
            ("What is my bench 1RM?", "STRENGTH_LOOKUP", "bench", False),
            ("What is my deadlift e1RM?", "STRENGTH_LOOKUP", "deadlift", False),
            ("What was my target RPE on squat?", "STRENGTH_LOOKUP", "squat", False),
            ("How many hours did I sleep this week?", "FACTUAL_LOOKUP", None, False),
            ("How much did I sleep last month?", "FACTUAL_LOOKUP", None, False),
            ("What is my best recent squat performance?", "PERFORMANCE_ANALYSIS", "squat", False),
            ("What is happening with my bench?", "PERFORMANCE_ANALYSIS", "bench", False),
            ("Show my recent sets for deadlift.", "PERFORMANCE_ANALYSIS", "deadlift", False),
            ("Why isn't my squat progressing?", "PROGRESSION_ANALYSIS", "squat", False),
            ("Is my squat plateauing?", "PROGRESSION_ANALYSIS", "squat", False),
            ("Compare my bench and squat trends.", "PROGRESSION_ANALYSIS", "squat", False),
            ("Why are my hips weak?", "PROGRESSION_ANALYSIS", None, False),
            ("I slept five hours last night. Should I squat heavy?", "RECOVERY_ANALYSIS", "squat", True),
            ("My legs are sore. What should I do?", "RECOVERY_ANALYSIS", None, True),
            ("My readiness feels low today.", "RECOVERY_ANALYSIS", None, False),
            ("What did my latest squat video show?", "VIDEO_ANALYSIS", "squat", False),
            ("My squat video showed a depth consistency issue. What should I do?", "VIDEO_ANALYSIS", "squat", True),
            ("Did my torso position change in the video?", "VIDEO_ANALYSIS", None, False),
            ("My squat video is limited quality. What can you conclude?", "VIDEO_ANALYSIS", "squat", False),
            ("Give me a four-week squat program.", "PROGRAMMING_REQUEST", "squat", True),
            ("What should I train today?", "PROGRAMMING_REQUEST", None, True),
            ("Should I add volume to my squat?", "PROGRAMMING_REQUEST", "squat", True),
            ("How should I progress my bench?", "PROGRAMMING_REQUEST", "bench", True),
            ("I want to squat 180 kg.", "GOAL_PLANNING", "squat", True),
            ("What path should I take to reach a 180 kg squat?", "GOAL_PLANNING", "squat", True),
            ("My lower back hurts when squatting.", "PAIN_OR_SAFETY", "squat", False),
            ("What injury do I have?", "PAIN_OR_SAFETY", None, False),
            ("What is progressive overload?", "GENERAL_SPORTS_SCIENCE", None, False),
            ("How does RPE work in strength training?", "GENERAL_SPORTS_SCIENCE", None, False),
        ]
        self.assertGreaterEqual(len(cases), 30)
        for question, expected_intent, expected_lift, expected_rec in cases:
            result = classify_question_intent(question)
            self.assertEqual(result.intent, expected_intent, msg=question)
            self.assertEqual(result.relevant_lift, expected_lift, msg=question)
            self.assertEqual(result.recommendation_requested, expected_rec, msg=question)

    def test_intent_aware_tool_routing(self):
        rpe_tools = select_tools_for_intent(classify_question_intent("What was my last squat RPE?"), "What was my last squat RPE?")
        self.assertEqual(rpe_tools, ["get_lift_performance", "get_recent_rpe"])
        self.assertNotIn("get_recent_video_findings", rpe_tools)
        self.assertNotIn("get_recovery_summary", rpe_tools)
        self.assertNotIn("get_plateau_status", rpe_tools)

        e1rm_tools = select_tools_for_intent(classify_question_intent("What is my current squat e1RM?"), "What is my current squat e1RM?")
        self.assertEqual(e1rm_tools, ["get_lift_performance"])

        prog_tools = select_tools_for_intent(classify_question_intent("Why isn't my squat progressing?"), "Why isn't my squat progressing?")
        self.assertIn("get_lift_performance", prog_tools)
        self.assertIn("get_plateau_status", prog_tools)

        rec_tools = select_tools_for_intent(classify_question_intent("I slept five hours. Should I train heavy?"), "I slept five hours. Should I train heavy?")
        self.assertIn("get_recovery_summary", rec_tools)
        self.assertIn("get_recent_checkins", rec_tools)

        vid_tools = select_tools_for_intent(classify_question_intent("What did my latest squat video show?"), "What did my latest squat video show?")
        self.assertIn("get_recent_video_findings", vid_tools)
        self.assertIn("get_personal_baseline", vid_tools)

        prog_req_tools = select_tools_for_intent(classify_question_intent("Give me a 4-week squat program."), "Give me a 4-week squat program.")
        self.assertIn("get_current_program", prog_req_tools)
        self.assertIn("get_recovery_summary", prog_req_tools)

        sci_tools = select_tools_for_intent(classify_question_intent("What is progressive overload?"), "What is progressive overload?")
        self.assertEqual(sci_tools, [])

        pain_tools = select_tools_for_intent(classify_question_intent("My lower back hurts when squatting."), "My lower back hurts when squatting.")
        self.assertIn("get_recovery_summary", pain_tools)
        self.assertNotIn("get_plateau_status", pain_tools)

    def test_evidence_contract_and_deterministic_provenance_reconstruction(self):
        registry = EvidenceRegistry([
            EvidenceItem("E1", "Latest recorded squat set: 130.0 kg x 3 reps.", "FACT", "MEASURED", "training_history:squat", "HIGH", "2026-12-01"),
            EvidenceItem("E2", "Last athlete-reported squat RPE was 7.25.", "ATHLETE_REPORTED", "REPORTED", "training_history:squat:rpe", "HIGH", "2026-12-01"),
            EvidenceItem("E3", "Calculated recent squat e1RM is 144.67 kg.", "CALCULATED", "CALCULATED", "athlete_state:performance:squat:e1rm", "MODERATE"),
            EvidenceItem("E4", "Video 9 (squat) has RELIABLE quality.", "OBSERVED", "MEASURED", "video:9", "MODERATE"),
            EvidenceItem("E5", "No recovery check-ins are recorded.", "FACT", "UNAVAILABLE", "athlete_state:recovery", "HIGH"),
        ])

        parsed = {
            "summary": "Recent squat RPE was 7.25.",
            "current_situation": "Latest set recorded.",
            "evidence": [
                {"evidence_id": "E2", "source": "FACT", "data_state": "MEASURED", "explanation": "Reported RPE", "relevance": "Direct answer"},
                {"evidence_id": "E99", "explanation": "Invented", "relevance": "None"},
            ],
            "hypotheses": [],
            "missing_information": [],
            "recommendation": None,
            "why": "Recorded in training history.",
            "reassessment": "Log next set.",
            "confidence": "HIGH",
            "limitations": [],
        }
        reconstructed, unknown_ids = reconstruct_evidence(parsed, registry)
        self.assertEqual(unknown_ids, ["UNKNOWN_EVIDENCE_ID: E99"])
        self.assertEqual(len(reconstructed["evidence"]), 1)
        # Registry provenance overwrites any LLM-supplied source/data_state
        self.assertEqual(reconstructed["evidence"][0]["source"], "ATHLETE_REPORTED")
        self.assertEqual(reconstructed["evidence"][0]["data_state"], "REPORTED")
        self.assertEqual(reconstructed["evidence"][0]["source_reference"], "training_history:squat:rpe")

        _, sem_result = validate_semantic_response(
            reconstructed,
            question="What was my last squat RPE?",
            context=SAMPLE_CONTEXT,
            available_exercises={"squat"},
            recommendation_requested=False,
            unknown_evidence_ids=unknown_ids,
        )
        self.assertIn("UNKNOWN_EVIDENCE_ID: E99", sem_result.provenance_issues)

    def test_build_evidence_registry_distinguishes_sources_and_states(self):
        classification = classify_question_intent("What is my current squat e1RM?")
        registry = build_evidence_registry(SAMPLE_CONTEXT, classification, {})
        items = {item.source_reference: item for item in registry.items}
        self.assertEqual(items["training_history:squat"].source, "FACT")
        self.assertEqual(items["training_history:squat"].data_state, "MEASURED")
        self.assertEqual(items["athlete_state:performance:squat:e1rm"].source, "CALCULATED")
        self.assertEqual(items["athlete_state:performance:squat:e1rm"].data_state, "CALCULATED")
        self.assertEqual(items["athlete_state:data_quality:validated_1rm"].data_state, "UNAVAILABLE")

        video_reg = build_evidence_registry(SAMPLE_CONTEXT, classify_question_intent("What did my latest squat video show?"), {})
        vid_items = {item.source_reference: item for item in video_reg.items}
        self.assertEqual(vid_items["video:9"].source, "OBSERVED")
        self.assertEqual(vid_items["video:9"].data_state, "MEASURED")

    def test_recommendation_necessity_rejects_unsolicited_recommendation(self):
        classification = classify_question_intent("What was my last squat RPE?")
        self.assertFalse(classification.recommendation_requested)
        safe, result = validate_semantic_response(
            {
                "summary": "Last squat RPE was 7.25.",
                "current_situation": "Recorded on 2026-12-01.",
                "evidence": [{"statement": "Last RPE was 7.25.", "source": "ATHLETE_REPORTED", "data_state": "REPORTED"}],
                "hypotheses": [],
                "missing_information": [],
                "recommendation": {
                    "action": "Add backoff sets",
                    "exercise": "squat",
                    "load": "110 kg",
                    "load_basis": "PROGRAMMED_LOAD",
                    "sets": 3,
                    "reps": 5,
                    "target_rpe": "7",
                },
                "why": "Answered from history.",
                "reassessment": "Check next session.",
                "confidence": "HIGH",
                "limitations": [],
            },
            question="What was my last squat RPE?",
            context={"data_quality": {"recovery": "AVAILABLE"}, "video_context": {"recent": []}},
            available_exercises={"squat"},
            recommendation_requested=classification.recommendation_requested,
        )
        self.assertIsNone(safe["recommendation"])
        self.assertEqual(result.status, "MODIFIED")


if __name__ == "__main__":
    unittest.main()
