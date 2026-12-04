"""AI Coach orchestration over normalized context and read-only tools."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..analysis.athlete_state import build_athlete_state, build_coach_context
from ..models import (
    Athlete,
    CoachDecision,
    CoachConversation,
    Exercise,
    ProfessionalCoachingRecommendation,
    RecoveryCheckIn,
    Set,
    TrainingSession,
    VideoAttachment,
)
from .evidence import build_evidence_registry, reconstruct_evidence
from .intent import ALL_TOOLS, IntentClassification, classify_question_intent, select_tools_for_intent
from .prompt import AI_COACH_VERSION, SYSTEM_PROMPT
from .provider import LocalModelProvider, ModelProviderError, CoachModelProvider
from .response import CoachResponse, parse_coach_response
from .semantic import validate_semantic_response
from .tools import CoachToolRegistry
from .validator import validate_recommendation


class AICoachService:
    def __init__(self, provider: CoachModelProvider) -> None:
        self.provider = provider

    def context(self, athlete_id: int, db: Session) -> tuple[dict[str, Any], CoachToolRegistry]:
        athlete = db.get(Athlete, athlete_id)
        if athlete is None:
            raise ValueError("Athlete not found.")
        sessions = list(db.scalars(
            select(TrainingSession)
            .options(
                selectinload(TrainingSession.training_block),
                selectinload(TrainingSession.sets).selectinload(Set.exercise),
            )
            .order_by(TrainingSession.date.asc())
        ).unique().all())
        check_ins = list(db.scalars(
            select(RecoveryCheckIn)
            .where(RecoveryCheckIn.athlete_id == athlete_id)
            .order_by(RecoveryCheckIn.check_in_date.asc())
        ).all())
        videos = list(db.scalars(
            select(VideoAttachment)
            .options(selectinload(VideoAttachment.analysis_result))
            .order_by(VideoAttachment.uploaded_at.desc())
        ).all())
        state = build_athlete_state(athlete, sessions, check_ins, videos)
        interventions = [
            {
                "video_id": record.analysis_result_id,
                "issue": record.technique_issue,
                "status": record.status,
                "recommendation": record.exercise,
                "outcome": None,
                "provenance": "PERSISTED",
            }
            for record in db.scalars(select(ProfessionalCoachingRecommendation)).all()
        ]
        return build_coach_context(state), CoachToolRegistry(state, interventions)

    def respond(
        self,
        athlete_id: int,
        message: str,
        db: Session,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        context, tools = self.context(athlete_id, db)
        if not self.provider.is_configured():
            return {
                "status": "AI_COACH_UNAVAILABLE",
                "version": AI_COACH_VERSION,
                "message": "No local AI model is configured. Set LIFTLAB_AI_PROVIDER, LIFTLAB_AI_MODEL, and LIFTLAB_AI_BASE_URL.",
                "context": context,
                "tool_trace": [],
            }
        classification = classify_question_intent(message)
        selected_tools = select_tools_for_intent(classification, message)
        tool_results = {name: tools.call(name, self._tool_arguments(name, message)) for name in selected_tools}
        registry = build_evidence_registry(context, classification, tool_results)
        selected_context, output_budget = self._select_prompt_context_for_intent(context, classification, message)
        skipped_tools = {
            name: f"Not required for {classification.intent}"
            for name in ALL_TOOLS
            if name not in selected_tools
        }
        user_payload: dict[str, Any] = {
            "athlete_message": message,
            "intent": classification.intent,
            "recommendation_requested": classification.recommendation_requested,
            "coach_context": selected_context,
            "evidence_registry": registry.prompt_view(),
            "required_top_level_keys": [
                "summary",
                "current_situation",
                "evidence",
                "hypotheses",
                "missing_information",
                "recommendation",
                "why",
                "reassessment",
                "confidence",
                "limitations",
            ],
            "rules": (
                "Keep every field concise (<=2 evidence/hypotheses/missing_information items). "
                "For evidence, cite ONLY evidence_id values from evidence_registry as "
                "{evidence_id, explanation, relevance}; never invent provenance or evidence_id values. "
                "If recommendation_requested is false or evidence is insufficient, recommendation MUST be null."
            ),
        }
        user_payload_json = json.dumps(user_payload)
        context_size = len(json.dumps(selected_context))
        prompt_size = len(SYSTEM_PROMPT) + len(user_payload_json)
        trace_summary = {
            "detected_intent": classification.intent,
            "classifier_confidence": classification.confidence,
            "relevant_lift": classification.relevant_lift,
            "recommendation_requested": classification.recommendation_requested,
            "tools_selected": selected_tools,
            "tools_executed": [trace.tool for trace in tools.traces],
            "evidence_ids_produced": registry.ids(),
            "tools_skipped": skipped_tools,
            "context_size": context_size,
            "prompt_size": prompt_size,
        }
        prompt = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *(conversation_history or []),
            {"role": "user", "content": user_payload_json},
        ]
        try:
            if isinstance(self.provider, LocalModelProvider):
                raw = self.provider.generate_response(
                    prompt,
                    max_tokens=output_budget,
                    num_ctx=4096,
                )
            else:
                raw = self.provider.generate_response(prompt)
            try:
                parsed = parse_coach_response(raw.content)
            except ValueError:
                retry_prompt = [
                    *prompt,
                    {"role": "assistant", "content": raw.content},
                    {"role": "user", "content": "Your previous reply was not valid JSON. Return ONLY a single valid JSON object matching required_top_level_keys."},
                ]
                if isinstance(self.provider, LocalModelProvider):
                    raw = self.provider.generate_response(
                        retry_prompt,
                        max_tokens=output_budget,
                        num_ctx=4096,
                    )
                else:
                    raw = self.provider.generate_response(retry_prompt)
                parsed = parse_coach_response(raw.content)
        except (ModelProviderError, ValueError) as error:
            return {
                "status": "AI_COACH_ERROR",
                "version": AI_COACH_VERSION,
                "message": str(error),
                "context": context,
                "tool_trace": [asdict(trace) for trace in tools.traces],
                "trace_summary": trace_summary,
            }
        parsed_response, unknown_evidence_ids = reconstruct_evidence(parsed.as_dict(), registry)
        recommendation = parsed_response.get("recommendation")
        available_exercises = set()
        for exercise in db.scalars(select(Exercise)).all():
            available_exercises.update({exercise.name.lower(), exercise.lift_type.lower()})
        validation = validate_recommendation(
            recommendation,
            available_exercises=available_exercises,
            data_quality=context["data_quality"],
            pain_present=any(
                check.get("pain", {}).get("present_count", 0) > 0
                for check in [context["recovery"]]
            ),
        )
        safe_response, semantic_validation = validate_semantic_response(
            parsed_response,
            question=message,
            context=context,
            available_exercises=available_exercises,
            programming_validation=validation,
            recommendation_requested=classification.recommendation_requested,
            unknown_evidence_ids=unknown_evidence_ids,
        )
        final_validation = validate_recommendation(
            safe_response.get("recommendation"),
            available_exercises=available_exercises,
            data_quality=context["data_quality"],
            pain_present=any(
                check.get("pain", {}).get("present_count", 0) > 0
                for check in [context["recovery"]]
            ),
        )
        rejected = (
            validation.status == "REJECTED"
            or final_validation.status == "REJECTED"
            or not semantic_validation.recommendation_valid
        )
        return {
            "status": "PROPOSED" if not rejected else "REJECTED",
            "version": AI_COACH_VERSION,
            "response": safe_response,
            "validation": {
                "status": final_validation.status,
                "errors": final_validation.errors,
            },
            "semantic_validation": semantic_validation.as_dict(),
            "tool_trace": [asdict(trace) for trace in tools.traces],
            "trace_summary": trace_summary,
            "provider": raw.provider,
            "model": raw.model,
        }

    @classmethod
    def _select_prompt_context_for_intent(
        cls,
        context: dict[str, Any],
        classification: IntentClassification,
        message: str,
    ) -> tuple[dict[str, Any], int]:
        if classification.intent == "GENERAL_SPORTS_SCIENCE":
            return (
                {
                    "context_version": context["context_version"],
                    "decision_boundary": context["decision_boundary"],
                },
                576,
            )
        selected_ctx, _, output_budget = cls._select_prompt_context(context, message)
        return selected_ctx, output_budget

    @staticmethod
    def _classify_question_intent(message: str) -> str:
        text = message.lower()
        if "rpe" in text and any(word in text for word in ("what", "last", "actual", "target", "reported", "recent")):
            return "rpe_lookup"
        if ("e1rm" in text or "1rm" in text) and any(word in text for word in ("what", "current", "best", "my")) and not any(
            word in text for word in ("increase", "reach", "path", "180", "program")
        ):
            return "e1rm_lookup"
        if "sleep" in text and any(word in text for word in ("how many", "how much", "average", "hours")):
            return "sleep_lookup"
        if any(word in text for word in ("sleep", "recovery", "sore", "stress", "fatigue", "tired")):
            return "recovery"
        if any(word in text for word in ("video", "depth", "torso", "camera", "bar path", "technique", "form")):
            return "video"
        return "progression_programming"

    @classmethod
    def _select_prompt_context(
        cls,
        context: dict[str, Any],
        message: str,
    ) -> tuple[dict[str, Any], str, int]:
        """Select minimal, provenance-preserving context for the question."""
        intent = cls._classify_question_intent(message)
        text = message.lower()
        mentioned_lifts = [lift for lift in ("squat", "bench", "deadlift") if lift in text]
        target_lifts = mentioned_lifts or ["squat", "bench", "deadlift"]
        training = context["current_training"]
        perf_all = training.get("performance", {})
        data_quality = {**context.get("data_quality", {}), "validated_1rm": "UNAVAILABLE"}
        profile = context["profile"]

        if intent == "rpe_lookup":
            selected_perf = {
                lift: {
                    "data_state": perf_all[lift].get("data_state"),
                    "provenance": perf_all[lift].get("provenance", "TRAINING_HISTORY"),
                    "recent_sets": [
                        {
                            "date": s.get("date"),
                            "weight_kg": s.get("weight_kg"),
                            "reps": s.get("reps"),
                            "reported_rpe": s.get("reported_rpe"),
                            "target_rpe": s.get("target_rpe"),
                        }
                        for s in perf_all[lift].get("recent_sets", [])[-3:]
                    ],
                }
                for lift in target_lifts
                if lift in perf_all
            }
            return (
                {
                    "context_version": context["context_version"],
                    "athlete": {"name": profile.get("name"), "units": "kg"},
                    "performance": selected_perf,
                    "data_quality": {
                        "performance": {k: v["data_state"] for k, v in selected_perf.items()},
                        "validated_1rm": "UNAVAILABLE",
                    },
                    "decision_boundary": context["decision_boundary"],
                },
                intent,
                576,
            )

        if intent == "e1rm_lookup":
            selected_perf = {
                lift: {
                    "data_state": perf_all[lift].get("data_state"),
                    "best_recent_e1rm": perf_all[lift].get("best_recent_e1rm"),
                    "e1rm_provenance": "CALCULATED",
                    "recent_sets": [
                        {
                            "date": s.get("date"),
                            "weight_kg": s.get("weight_kg"),
                            "reps": s.get("reps"),
                            "e1rm": s.get("e1rm"),
                        }
                        for s in perf_all[lift].get("recent_sets", [])[-3:]
                    ],
                }
                for lift in target_lifts
                if lift in perf_all
            }
            return (
                {
                    "context_version": context["context_version"],
                    "athlete": {"name": profile.get("name"), "units": "kg"},
                    "performance": selected_perf,
                    "data_quality": {
                        "performance": {k: v["data_state"] for k, v in selected_perf.items()},
                        "validated_1rm": "UNAVAILABLE",
                    },
                    "decision_boundary": context["decision_boundary"],
                },
                intent,
                576,
            )

        if intent in {"sleep_lookup", "recovery"}:
            selected: dict[str, Any] = {
                "context_version": context["context_version"],
                "athlete": {"name": profile.get("name")},
                "recovery": context["recovery"],
                "data_quality": {"recovery": data_quality.get("recovery"), "validated_1rm": "UNAVAILABLE"},
                "decision_boundary": context["decision_boundary"],
            }
            if intent == "recovery":
                selected["training_phase"] = training.get("phase")
                load = training.get("load") or {}
                selected["training_load"] = {
                    "status": load.get("status"),
                    "last_7d_sessions": load.get("last_7d_sessions"),
                    "last_7d_volume_kg": load.get("last_7d_volume_kg"),
                }
            return selected, intent, (576 if intent == "sleep_lookup" else 768)

        if intent == "video":
            recent_videos = [
                v for v in context.get("video_context", {}).get("recent", [])
                if not mentioned_lifts or v.get("lift") in mentioned_lifts
            ][:3]
            baseline_all = context.get("baseline", {})
            return (
                {
                    "context_version": context["context_version"],
                    "athlete": {"name": profile.get("name")},
                    "video_context": {"recent": recent_videos},
                    "baseline": {lift: baseline_all[lift] for lift in target_lifts if lift in baseline_all},
                    "data_quality": {"recovery": data_quality.get("recovery"), "validated_1rm": "UNAVAILABLE"},
                    "decision_boundary": context["decision_boundary"],
                },
                intent,
                768,
            )

        selected_perf = {
            lift: {
                "data_state": perf_all[lift].get("data_state"),
                "trend": perf_all[lift].get("trend"),
                "best_recent_e1rm": perf_all[lift].get("best_recent_e1rm"),
                "consistency": perf_all[lift].get("consistency"),
                "recent_sets": perf_all[lift].get("recent_sets", [])[-3:],
            }
            for lift in target_lifts
            if lift in perf_all
        }
        plateau_all = context.get("plateau", {})
        rel_all = context.get("relative_lift_status", {})
        recent_videos = [
            v for v in context.get("video_context", {}).get("recent", [])
            if not mentioned_lifts or v.get("lift") in mentioned_lifts
        ][:2]
        return (
            {
                "context_version": context["context_version"],
                "profile": {
                    "name": profile.get("name"),
                    "experience_level": profile.get("experience_level"),
                    "bodyweight_kg": profile.get("bodyweight_kg"),
                    "weight_class": profile.get("weight_class"),
                    "goals": profile.get("goals"),
                },
                "training_phase": training.get("phase"),
                "training_load": training.get("load"),
                "performance": selected_perf,
                "recovery": context["recovery"],
                "plateau": {lift: plateau_all[lift] for lift in target_lifts if lift in plateau_all},
                "relative_lift_status": {lift: rel_all[lift] for lift in target_lifts if lift in rel_all},
                "video_context": {"recent": recent_videos},
                "data_quality": data_quality,
                "decision_boundary": context["decision_boundary"],
            },
            intent,
            768,
        )

    @staticmethod
    def _prompt_context(context: dict[str, Any]) -> dict[str, Any]:
        """Keep the model input focused while preserving the source context."""
        training = context["current_training"]
        performance = {
            lift: {
                "data_state": value.get("data_state"),
                "trend": value.get("trend"),
                "best_recent_e1rm": value.get("best_recent_e1rm"),
                "consistency": value.get("consistency"),
                "recent_sets": value.get("recent_sets", [])[-3:],
            }
            for lift, value in training.get("performance", {}).items()
        }
        video_context = context.get("video_context", {})
        return {
            "context_version": context["context_version"],
            "profile": context["profile"],
            "training_phase": training.get("phase"),
            "training_load": training.get("load"),
            "performance": performance,
            "recovery": context["recovery"],
            "baseline": context["baseline"],
            "plateau": context["plateau"],
            "relative_lift_status": context["relative_lift_status"],
            "video_context": {"recent": video_context.get("recent", [])[-4:]},
            "data_quality": context["data_quality"],
            "decision_boundary": context["decision_boundary"],
        }

    @staticmethod
    def _relevant_tools(message: str) -> list[str]:
        classification = classify_question_intent(message)
        return select_tools_for_intent(classification, message)

    @staticmethod
    def _tool_arguments(name: str, message: str) -> dict[str, Any]:
        text = message.lower()
        for lift in ("squat", "bench", "deadlift"):
            if lift in text:
                return {"lift": lift}
        return {}
