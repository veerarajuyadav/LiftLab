"""Structured AI Coach response contract and parsing."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class CoachRecommendation:
    action: str
    exercise: Optional[str] = None
    load: Optional[str] = None
    sets: Optional[int] = None
    reps: Optional[int] = None
    target_rpe: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    load_basis: Optional[str] = None
    progression: Optional[str] = None
    reassessment: Optional[str] = None


@dataclass(frozen=True)
class CoachResponse:
    summary: str
    current_situation: str
    evidence: list[dict[str, Any]]
    hypotheses: list[str]
    missing_information: list[str]
    recommendation: Optional[CoachRecommendation]
    why: str
    reassessment: str
    confidence: str
    limitations: list[str]

    def as_dict(self) -> dict[str, Any]:
        value = asdict(self)
        if self.recommendation is not None:
            value["recommendation"] = asdict(self.recommendation)
        return value


def _text(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Structured response field '{key}' must be non-empty text.")
    return value.strip()


def _list(payload: dict[str, Any], key: str, *, strings_only: bool = True) -> list[Any]:
    value = payload.get(key, [])
    if not isinstance(value, list):
        raise ValueError(f"Structured response field '{key}' must be a list.")
    if strings_only and not all(isinstance(item, str) for item in value):
        raise ValueError(f"Structured response field '{key}' must contain strings.")
    return value


def repair_json_response(raw: str) -> str:
    """Attempt bounded deterministic repair of common LLM JSON formatting issues."""
    candidate = raw.strip()
    if candidate.startswith("```"):
        candidate = candidate.strip("`")
        if candidate.startswith("json"):
            candidate = candidate[4:].lstrip()
    start = candidate.find("{")
    if start > 0:
        candidate = candidate[start:]
    # Remove trailing commas before closing } or ]
    import re
    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    # Close unclosed string/brackets/braces if truncated mid-stream
    in_string = False
    escape = False
    stack: list[str] = []
    for ch in candidate:
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if not in_string:
            if ch in "{[":
                stack.append("}" if ch == "{" else "]")
            elif ch in "}]" and stack and stack[-1] == ch:
                stack.pop()
    if in_string:
        candidate += '"'
    if stack:
        candidate = re.sub(r",\s*$", "", candidate)
        candidate += "".join(reversed(stack))
    return candidate


def parse_coach_response(raw: str, *, allow_repair: bool = True) -> CoachResponse:
    candidate = raw.strip()
    if candidate.startswith("```"):
        candidate = candidate.strip("`")
        if candidate.startswith("json"):
            candidate = candidate[4:].lstrip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError as error:
        if not allow_repair:
            raise ValueError("AI coach response was not valid JSON.") from error
        repaired = repair_json_response(raw)
        try:
            payload = json.loads(repaired)
        except json.JSONDecodeError as repair_error:
            raise ValueError("AI coach response was not valid JSON.") from repair_error
    if not isinstance(payload, dict):
        raise ValueError("AI coach response must be a JSON object.")
    recommendation_payload = payload.get("recommendation")
    recommendation = None
    if recommendation_payload is not None:
        if not isinstance(recommendation_payload, dict):
            raise ValueError("Recommendation must be an object or null.")
        action = recommendation_payload.get("action")
        if not isinstance(action, str) or not action.strip():
            raise ValueError("Recommendation action must be non-empty text.")
        recommendation = CoachRecommendation(
            action=action.strip(),
            exercise=recommendation_payload.get("exercise"),
            load=recommendation_payload.get("load"),
            sets=recommendation_payload.get("sets"),
            reps=recommendation_payload.get("reps"),
            target_rpe=recommendation_payload.get("target_rpe"),
            frequency=recommendation_payload.get("frequency"),
            duration=recommendation_payload.get("duration"),
            load_basis=recommendation_payload.get("load_basis"),
            progression=recommendation_payload.get("progression"),
            reassessment=recommendation_payload.get("reassessment"),
        )
    return CoachResponse(
        summary=_text(payload, "summary"),
        current_situation=_text(payload, "current_situation"),
        evidence=_list(payload, "evidence", strings_only=False),
        hypotheses=_list(payload, "hypotheses"),
        missing_information=_list(payload, "missing_information"),
        recommendation=recommendation,
        why=_text(payload, "why"),
        reassessment=_text(payload, "reassessment"),
        confidence=_text(payload, "confidence"),
        limitations=_list(payload, "limitations"),
    )
