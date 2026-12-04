"""Deterministic validation for proposed AI programming changes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class ValidationResult:
    status: str
    errors: list[str]


def validate_recommendation(
    recommendation: Optional[dict[str, Any]],
    *,
    available_exercises: set[str],
    data_quality: dict[str, Any],
    pain_present: bool,
) -> ValidationResult:
    if recommendation is None:
        return ValidationResult("NOT_APPLICABLE", [])
    errors: list[str] = []
    exercise = recommendation.get("exercise")
    if exercise is not None and (
        not isinstance(exercise, str)
        or exercise.strip().lower() not in {item.lower() for item in available_exercises}
    ):
        errors.append("Exercise is not present in the current exercise catalog.")
    for field in ("sets", "reps"):
        value = recommendation.get(field)
        if value is not None and (not isinstance(value, int) or value < 1 or value > 20):
            errors.append(f"{field} must be an integer between 1 and 20.")
    target_rpe = recommendation.get("target_rpe")
    if target_rpe is not None and isinstance(target_rpe, (int, float)):
        if target_rpe < 1 or target_rpe > 10:
            errors.append("Target RPE must be between 1 and 10.")
    load = recommendation.get("load")
    if isinstance(load, str) and ("1RM" in load or "e1RM" in load):
        if data_quality.get("validated_1rm") != "AVAILABLE":
            errors.append("Recommendation references a 1RM/e1RM that is not validated in current context.")
    if pain_present:
        errors.append("Pain is present; any programming change requires explicit athlete review.")
    if data_quality.get("recovery") == "INSUFFICIENT_DATA":
        errors.append("Recovery data is insufficient for an aggressive programming change.")
    return ValidationResult("APPROVED_FOR_REVIEW" if not errors else "REJECTED", errors)
