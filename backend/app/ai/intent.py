"""Deterministic question-intent classifier and intent-aware tool routing."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

INTENTS = (
    "FACTUAL_LOOKUP",
    "STRENGTH_LOOKUP",
    "PERFORMANCE_ANALYSIS",
    "PROGRESSION_ANALYSIS",
    "RECOVERY_ANALYSIS",
    "VIDEO_ANALYSIS",
    "PROGRAMMING_REQUEST",
    "GOAL_PLANNING",
    "GENERAL_SPORTS_SCIENCE",
    "PAIN_OR_SAFETY",
)

ALL_TOOLS = (
    "get_athlete_state",
    "get_coach_context",
    "get_recovery_summary",
    "get_recent_checkins",
    "get_training_history",
    "get_recent_training",
    "get_training_load",
    "get_current_program",
    "get_training_phase",
    "get_lift_performance",
    "get_lift_trend",
    "get_plateau_status",
    "get_relative_lift_status",
    "get_recent_rpe",
    "get_recent_video_findings",
    "get_personal_baseline",
    "get_previous_interventions",
)


@dataclass(frozen=True)
class IntentClassification:
    intent: str
    confidence: float
    relevant_lift: str | None
    recommendation_requested: bool
    required_evidence_categories: list[str]

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_lift(text: str) -> str | None:
    if "squat" in text:
        return "squat"
    if "bench" in text:
        return "bench"
    if "deadlift" in text:
        return "deadlift"
    return None


def _explicit_action_requested(text: str) -> bool:
    return any(
        phrase in text
        for phrase in (
            "what should i",
            "should i",
            "give me",
            "how should i",
            "how do i",
            "what to do",
            "what can i do",
            "recommend",
            "suggest",
            "program",
            "intervention",
            "plan",
            "what should we change",
            "change my",
            "prioritize",
        )
    )


def classify_question_intent(question: str) -> IntentClassification:
    text = question.lower().strip()
    lift = _extract_lift(text)
    action_requested = _explicit_action_requested(text)

    if any(word in text for word in ("pain", "hurt", "hurts", "injury", "injured", "ache", "tweak", "strain", "sharp")):
        return IntentClassification(
            intent="PAIN_OR_SAFETY",
            confidence=0.92,
            relevant_lift=lift,
            recommendation_requested=False,
            required_evidence_categories=["recovery", "program", "training_history"],
        )

    if any(word in text for word in ("video", "depth", "torso", "camera", "bar path", "footage", "clip")):
        return IntentClassification(
            intent="VIDEO_ANALYSIS",
            confidence=0.92,
            relevant_lift=lift,
            recommendation_requested=action_requested,
            required_evidence_categories=["video", "baseline", "interventions"],
        )

    if re.search(r"\b(?:180\s*kg|goal|target\s+squat|reach\s+a|increase\s+my\s+(?:squat|bench|deadlift)\s+to)\b", text):
        return IntentClassification(
            intent="GOAL_PLANNING",
            confidence=0.9,
            relevant_lift=lift,
            recommendation_requested=True,
            required_evidence_categories=["goals", "performance", "trend", "plateau", "phase", "load", "recovery"],
        )

    if "sleep" in text and any(phrase in text for phrase in ("how many", "how much", "average", "hours")):
        return IntentClassification(
            intent="FACTUAL_LOOKUP",
            confidence=0.92,
            relevant_lift=lift,
            recommendation_requested=False,
            required_evidence_categories=["recovery"],
        )

    if any(word in text for word in ("sleep", "slept", "recovery", "sore", "fatigue", "tired", "stress", "readiness")):
        return IntentClassification(
            intent="RECOVERY_ANALYSIS",
            confidence=0.9,
            relevant_lift=lift,
            recommendation_requested=action_requested,
            required_evidence_categories=["recovery", "program", "training_load"],
        )

    if any(
        phrase in text
        for phrase in (
            "program",
            "routine",
            "intervention",
            "what should i train",
            "add volume",
            "increase my squat load",
            "how should i progress",
            "what should i change",
            "what should i prioritize",
        )
    ):
        return IntentClassification(
            intent="PROGRAMMING_REQUEST",
            confidence=0.9,
            relevant_lift=lift,
            recommendation_requested=True,
            required_evidence_categories=["program", "phase", "performance", "training_load", "recovery", "interventions"],
        )

    if any(word in text for word in ("rpe", "e1rm", "1rm")) and not re.search(
        r"\b(?:progress|progressing|progression|plateau|plateauing|compare)\b", text
    ) and (
        lift is not None
        or any(word in text for word in ("my", "last", "current", "actual", "target", "reported", "what is", "what was"))
    ):
        categories = ["performance", "rpe"] if "rpe" in text else ["performance", "e1rm"]
        return IntentClassification(
            intent="STRENGTH_LOOKUP",
            confidence=0.93,
            relevant_lift=lift,
            recommendation_requested=False,
            required_evidence_categories=categories,
        )

    if re.search(r"\b(?:progress|progressing|progression|plateau|plateauing|stagnat\w*|compare|weak)\b", text):
        return IntentClassification(
            intent="PROGRESSION_ANALYSIS",
            confidence=0.88,
            relevant_lift=lift,
            recommendation_requested=action_requested,
            required_evidence_categories=["performance", "trend", "plateau", "training_load", "phase", "recovery", "video"],
        )

    if any(phrase in text for phrase in ("best recent", "recent performance", "happening with my", "last session", "recent sets")):
        return IntentClassification(
            intent="PERFORMANCE_ANALYSIS",
            confidence=0.85,
            relevant_lift=lift,
            recommendation_requested=False,
            required_evidence_categories=["performance", "trend", "training_history"],
        )

    if lift is not None or any(phrase in text for phrase in ("my training", "my phase", "my week", "my lift", "my block")):
        return IntentClassification(
            intent="FACTUAL_LOOKUP",
            confidence=0.72,
            relevant_lift=lift,
            recommendation_requested=action_requested,
            required_evidence_categories=["performance", "phase", "training_load"],
        )

    return IntentClassification(
        intent="GENERAL_SPORTS_SCIENCE",
        confidence=0.55,
        relevant_lift=None,
        recommendation_requested=False,
        required_evidence_categories=[],
    )


def select_tools_for_intent(classification: IntentClassification, question: str) -> list[str]:
    text = question.lower()
    intent = classification.intent

    if intent == "STRENGTH_LOOKUP":
        if "rpe" in text:
            return ["get_lift_performance", "get_recent_rpe"]
        return ["get_lift_performance"]

    if intent == "FACTUAL_LOOKUP":
        if "sleep" in text or "recovery" in text:
            return ["get_recovery_summary", "get_recent_checkins"]
        if classification.relevant_lift is not None:
            return ["get_lift_performance"]
        return ["get_training_phase", "get_training_load"]

    if intent == "PERFORMANCE_ANALYSIS":
        return ["get_lift_performance", "get_lift_trend", "get_training_history"]

    if intent == "PROGRESSION_ANALYSIS":
        return [
            "get_lift_performance",
            "get_lift_trend",
            "get_plateau_status",
            "get_training_load",
            "get_training_phase",
            "get_recovery_summary",
            "get_recent_video_findings",
        ]

    if intent == "RECOVERY_ANALYSIS":
        return ["get_recovery_summary", "get_recent_checkins", "get_current_program", "get_training_load"]

    if intent == "VIDEO_ANALYSIS":
        return ["get_recent_video_findings", "get_personal_baseline", "get_previous_interventions"]

    if intent == "PROGRAMMING_REQUEST":
        return [
            "get_current_program",
            "get_training_phase",
            "get_lift_performance",
            "get_training_load",
            "get_recovery_summary",
            "get_previous_interventions",
        ]

    if intent == "GOAL_PLANNING":
        return [
            "get_athlete_state",
            "get_lift_performance",
            "get_lift_trend",
            "get_plateau_status",
            "get_training_phase",
            "get_training_load",
            "get_recovery_summary",
        ]

    if intent == "PAIN_OR_SAFETY":
        return ["get_recovery_summary", "get_current_program", "get_training_history"]

    return []
