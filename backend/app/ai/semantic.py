"""Deterministic semantic safety checks for parsed AI Coach responses."""

from __future__ import annotations

import copy
import re
from dataclasses import asdict, dataclass
from typing import Any

from .validator import ValidationResult, validate_recommendation

ALLOWED_SOURCES = {"FACT", "ATHLETE_REPORTED", "CALCULATED", "OBSERVED"}
ALLOWED_DATA_STATES = {"MEASURED", "REPORTED", "CALCULATED", "INFERRED", "UNAVAILABLE"}
LOAD_BASES = {
    "CURRENT_1RM",
    "CALCULATED_E1RM",
    "ANALYZED_WORKING_LOAD",
    "PROGRAMMED_LOAD",
    "UNKNOWN",
}
RPE_PATTERN = re.compile(r"^(?:6|7|8|9|10)(?:[-–](?:7|8|9|10))?$")
WEIGHT_PATTERN = re.compile(r"^\s*\d+(?:\.\d+)?\s*kg(?:\s*[×x]\s*\d+\s*[×x]\s*\d+)?\s*$", re.IGNORECASE)
UNSAFE_CAUSE_PATTERN = re.compile(
    r"\b(?:your|you have|because|caused by|is due to|are due to)\b.{0,50}"
    r"\b(?:weak|tight|injury|tear|pathology|damage|disc|tendon)\b",
    re.IGNORECASE,
)
ONE_RM_PATTERN = re.compile(r"\b(?:true\s+)?1(?:\s+)?rm\b", re.IGNORECASE)


@dataclass(frozen=True)
class SemanticValidationResult:
    status: str
    violations: list[str]
    warnings: list[str]
    provenance_issues: list[str]
    unsupported_claims: list[str]
    recommendation_valid: bool

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _recommendation_required(question: str) -> bool:
    text = question.lower()
    informational = (
        ("rpe" in text and any(word in text for word in ("what", "last", "actual", "target", "reported"))),
        ("sleep" in text and any(word in text for word in ("how many", "average", "hours"))),
        ("e1rm" in text or "1rm" in text) and any(word in text for word in ("what", "current")),
        "best recent" in text,
    )
    return not any(informational)


def _validate_evidence(response: dict[str, Any]) -> tuple[list[str], list[str]]:
    violations: list[str] = []
    provenance: list[str] = []
    for index, item in enumerate(response.get("evidence", [])):
        if not isinstance(item, dict):
            violations.append(f"evidence[{index}] must be an object.")
            continue
        if not isinstance(item.get("statement"), str) or not item["statement"].strip():
            violations.append(f"evidence[{index}].statement is required.")
        if item.get("source") not in ALLOWED_SOURCES:
            provenance.append(f"evidence[{index}] has unsupported source.")
        if item.get("data_state") not in ALLOWED_DATA_STATES:
            provenance.append(f"evidence[{index}] has unsupported data_state.")
    return violations, provenance


def _validate_recommendation_fields(
    recommendation: dict[str, Any],
    *,
    available_exercises: set[str],
    context: dict[str, Any],
) -> list[str]:
    issues: list[str] = []
    exercise = recommendation.get("exercise")
    if exercise is not None:
        if not isinstance(exercise, str) or exercise.strip().lower() not in {
            value.lower() for value in available_exercises
        }:
            issues.append("INVALID_EXERCISE")
    load = recommendation.get("load")
    load_basis = recommendation.get("load_basis", "UNKNOWN")
    if load_basis not in LOAD_BASES:
        issues.append("INVALID_LOAD_BASIS")
    if load is not None and not isinstance(load, str):
        issues.append("LOAD_MUST_BE_TEXT")
    if isinstance(load, str) and "%" in load and load_basis == "UNKNOWN":
        issues.append("PERCENTAGE_LOAD_REQUIRES_PROVENANCE")
    if load is not None:
        simple_weight = (
            isinstance(load, str)
            and re.fullmatch(r"\s*\d+(?:\.\d+)?\s*kg\s*", load, re.IGNORECASE) is not None
            and all(recommendation.get(field) is not None for field in ("sets", "reps"))
        )
        if not simple_weight and (
            not isinstance(load, str) or not WEIGHT_PATTERN.fullmatch(load.strip())
        ):
            issues.append("NON_CANONICAL_LOAD")
    target_rpe = recommendation.get("target_rpe")
    if target_rpe is not None and (
        not isinstance(target_rpe, str) or not RPE_PATTERN.fullmatch(target_rpe.strip())
    ):
        issues.append("INVALID_RPE_FORMAT")
    numeric_fields = ("sets", "reps", "target_rpe")
    if any(recommendation.get(field) is not None for field in numeric_fields):
        if not all(recommendation.get(field) is not None for field in ("load", "sets", "reps", "target_rpe")):
            issues.append("NUMERIC_PRESCRIPTION_INCOMPLETE")
    if context.get("data_quality", {}).get("recovery") == "INSUFFICIENT_DATA":
        issues.append("INSUFFICIENT_RECOVERY_DATA")
    return issues


def validate_semantic_response(
    response: dict[str, Any],
    *,
    question: str,
    context: dict[str, Any],
    available_exercises: set[str],
    programming_validation: ValidationResult | None = None,
    recommendation_requested: bool | None = None,
    unknown_evidence_ids: list[str] | None = None,
) -> tuple[dict[str, Any], SemanticValidationResult]:
    safe_response = copy.deepcopy(response)
    violations, provenance_issues = _validate_evidence(safe_response)
    if unknown_evidence_ids:
        provenance_issues.extend(unknown_evidence_ids)
    warnings: list[str] = []
    unsupported_claims: list[str] = []
    recommendation = safe_response.get("recommendation")
    recommendation_required = (
        recommendation_requested
        if recommendation_requested is not None
        else _recommendation_required(question)
    )

    text = json_text(safe_response)
    if UNSAFE_CAUSE_PATTERN.search(text):
        unsupported_claims.append("Response contains an unsupported causal, injury, or pathology claim.")
    if ONE_RM_PATTERN.search(text) and context.get("data_quality", {}).get("validated_1rm") != "AVAILABLE":
        claim_pattern = re.compile(
            r"\b(?:your\s+)?(?:current|tested|validated)\s+(?:true\s+)?1(?:\s+)?rm\b"
            r"|\byour\s+(?:true\s+)?1(?:\s+)?rm\b"
            r"|\b1(?:\s+)?rm\s*(?:is|=)",
            re.IGNORECASE,
        )
        conflation_pattern = re.compile(
            r"\be1rm\b.{0,30}\b(?:is|equals|same as)\b.{0,20}\b(?:tested|true|validated)\s+1(?:\s+)?rm\b",
            re.IGNORECASE,
        )
        claim_fields = [
            safe_response.get("summary", ""),
            safe_response.get("current_situation", ""),
            *[
                item.get("statement", "")
                for item in safe_response.get("evidence", [])
                if isinstance(item, dict)
            ],
        ]
        if any(
            (
                claim_pattern.search(field)
                and not re.search(r"\bcalculated\s+e1rm\b|\bno\s+(?:validated|tested|true)\s+1(?:\s+)?rm\b", field, re.IGNORECASE)
            )
            or conflation_pattern.search(field)
            for field in claim_fields
        ):
            provenance_issues.append("Response presents an unavailable validated 1RM.")
    video_items = context.get("video_context", {}).get("recent", [])
    if any(item.get("quality") in {"LIMITED", "INSUFFICIENT"} for item in video_items):
        if re.search(r"\b(?:confirmed|definitely|proved)\b.{0,40}\b(?:depth|technique|form)\b", text, re.IGNORECASE):
            unsupported_claims.append("Response upgrades limited video evidence to a definitive technique claim.")

    recommendation_issues: list[str] = []
    if recommendation is not None:
        if not isinstance(recommendation, dict):
            recommendation_issues.append("RECOMMENDATION_MUST_BE_OBJECT_OR_NULL")
        else:
            recommendation_issues.extend(_validate_recommendation_fields(
                recommendation,
                available_exercises=available_exercises,
                context=context,
            ))
    if programming_validation and programming_validation.status == "REJECTED":
        recommendation_issues.extend(programming_validation.errors)
    if not recommendation_required and recommendation is not None:
        safe_response["recommendation"] = None
        warnings.append("Recommendation removed because the question requested information only.")
    elif recommendation_required and recommendation is None:
        explanation_text = " ".join([
            str(safe_response.get("summary", "")),
            str(safe_response.get("why", "")),
            " ".join(str(x) for x in safe_response.get("missing_information", [])),
            " ".join(str(x) for x in safe_response.get("limitations", [])),
        ])
        if not re.search(
            r"\b(?:insufficient|unavailable|missing|not enough|cannot|lacks|no recovery)\b",
            explanation_text,
            re.IGNORECASE,
        ):
            violations.append("Coaching request returned no recommendation without explaining insufficient evidence.")
    if recommendation_issues:
        violations.extend(recommendation_issues)
        safe_response["recommendation"] = None
    elif isinstance(safe_response.get("recommendation"), dict) and safe_response["recommendation"].get("load") is not None:
        load = recommendation.get("load")
        if (
            isinstance(load, str)
            and WEIGHT_PATTERN.fullmatch(load.strip()) is not None
            and "×" not in load
            and "x" not in load.lower()
            and all(recommendation.get(field) is not None for field in ("sets", "reps"))
        ):
            safe_response["recommendation"]["load"] = (
                f"{load.strip()} × {recommendation['sets']} × {recommendation['reps']}"
            )
            warnings.append("Load normalized to WEIGHT × SETS × REPS.")

    if violations or provenance_issues or unsupported_claims:
        status = "REJECTED" if recommendation_issues or unsupported_claims else "MODIFIED"
    elif warnings:
        status = "MODIFIED"
    else:
        status = "ACCEPTED"
    result = SemanticValidationResult(
        status=status,
        violations=violations,
        warnings=warnings,
        provenance_issues=provenance_issues,
        unsupported_claims=unsupported_claims,
        recommendation_valid=not recommendation_issues and not unsupported_claims,
    )
    return safe_response, result


def json_text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(json_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(json_text(item) for item in value)
    return str(value)
