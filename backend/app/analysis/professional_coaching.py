"""Versioned, evidence-driven technique prescriptions built on V3.x evidence."""

from dataclasses import dataclass
from math import ceil, floor
from typing import Optional, Sequence

PROFESSIONAL_COACHING_VERSION = "professional-coaching-v1"


def intervention_effectiveness(before: Optional[float], after: Optional[float]) -> str:
    """Classify a numerical reassessment without implying causality."""
    if before is None or after is None:
        return "INCONCLUSIVE"
    if after < before:
        return "IMPROVED"
    if after > before:
        return "WORSE"
    return "UNCHANGED"


@dataclass(frozen=True)
class ProfessionalRecommendation:
    source: str
    technique_issue: str
    technical_finding: str
    evidence: str
    interpretation: str
    coach_summary: str
    overall_status: str
    key_findings: list[str]
    why_it_matters: str
    action: str
    confidence: str
    measurement_confidence: Optional[float]
    priority: str
    exercise: str
    why_this_intervention: str
    primary_correction: str
    sets: int
    reps: int
    load_percentage_min: Optional[float]
    load_percentage_max: Optional[float]
    load_reference: str
    reference_load_kg: Optional[float]
    prescribed_load_min_kg: Optional[float]
    prescribed_load_max_kg: Optional[float]
    target_rpe_min: Optional[float]
    target_rpe_max: Optional[float]
    tempo: Optional[str]
    pause: Optional[str]
    rest_seconds: Optional[int]
    frequency: str
    duration_weeks: int
    placement: str
    progression_rule: str
    regression_rule: str
    reassessment_metric: str
    reassessment_target: str
    limitation: str
    data_flags: list[str]
    status: str = "NOT_REASSESSED"


def calculate_prescription_load(
    *,
    current_1rm: Optional[float],
    e1rm: Optional[float],
    working_load: Optional[float],
    percentage_min: float,
    percentage_max: float,
) -> tuple[Optional[float], Optional[float], str, Optional[float]]:
    """Calculate a practical load while preserving the source reference."""
    reference = current_1rm or e1rm or working_load
    if reference is None:
        return None, None, "NOT_AVAILABLE", None
    reference_type = "1RM" if current_1rm is not None else "e1RM" if e1rm is not None else "analyzed_working_load"
    return (
        floor(reference * percentage_min / 2.5) * 2.5,
        ceil(reference * percentage_max / 2.5) * 2.5,
        reference_type,
        reference,
    )


def _depth_prescription(
    comparison: object,
    *,
    quality: str,
    view: str,
    reference_load: Optional[float],
    measurement_confidence: Optional[float],
    actual_rpe: Optional[float] = None,
    user_confirmed: bool,
) -> ProfessionalRecommendation:
    percent_min, percent_max = (0.70, 0.80) if quality == "RELIABLE" else (0.65, 0.75)
    prescribed_min, prescribed_max, load_reference, reference = calculate_prescription_load(
        current_1rm=None,
        e1rm=None,
        working_load=reference_load,
        percentage_min=percent_min,
        percentage_max=percent_max,
    )

    rpe_min, rpe_max = (5.0, 6.0) if actual_rpe is not None and actual_rpe >= 9 else (6.0, 7.0)
    source = "MIXED" if user_confirmed else "CV"
    limitation = (
        "Camera orientation is UNKNOWN; the measured bottom-position change does not independently confirm competition-standard depth."
        if view == "UNKNOWN"
        else "This is a technique recommendation, not a diagnosis of cause."
    )
    flags = []
    if reference_load is None:
        flags.append("DATA_CONFLICT_OR_MISSING_LOAD")
    if actual_rpe is None:
        flags.append("RPE_UNAVAILABLE")
    return ProfessionalRecommendation(
        source=source,
        technique_issue="DEPTH_INCONSISTENCY",
        technical_finding=(
            f"Bottom-position consistency changed between Rep {comparison.rep_a} and Rep {comparison.rep_b}."
        ),
        evidence=(
            f"Rep {comparison.rep_a}: {comparison.value_a:.2f}°; "
            f"Rep {comparison.rep_b}: {comparison.value_b:.2f}°; "
            f"difference: {comparison.difference:+.2f}°."
        ),
        interpretation=(
            "The measured change is consistent with the athlete-reported depth inconsistency."
            if user_confirmed
            else "The bottom position was not reproduced consistently between repetitions."
        ),
        coach_summary=(
            "Your first rep established a more repeatable bottom position, but the second "
            "rep changed noticeably. I would treat this as a bottom-position consistency "
            "issue rather than a confirmed competition-depth failure."
        ),
        overall_status="TECHNIQUE NEEDS ATTENTION" if abs(comparison.difference) >= 6 else "MINOR TECHNICAL ISSUE",
        key_findings=[
            f"Rep {comparison.rep_b} reached a noticeably different bottom position.",
            "The available camera angle limits exact depth-rule verification.",
        ],
        why_it_matters=(
            "The goal is to reproduce the same squat position under load on every repetition. "
            "A changing bottom position makes the movement less repeatable as the set progresses."
        ),
        action="Control the descent and deliberately reproduce the same bottom position on every repetition.",
        confidence="Moderate" if view == "UNKNOWN" else "High",
        measurement_confidence=measurement_confidence,
        priority="HIGH" if abs(comparison.difference) >= 6 else "MODERATE",
        exercise="Paused squat",
        why_this_intervention=(
            "A pause reduces reliance on rebound through the transition and gives the athlete "
            "a repeatable bottom-position target."
        ),
        primary_correction=(
            "Descend under control, reach the intended bottom position, pause without relaxing, and drive up."
        ),
        sets=3,
        reps=3,
        load_percentage_min=percent_min * 100,
        load_percentage_max=percent_max * 100,
        load_reference=load_reference,
        reference_load_kg=reference_load,
        prescribed_load_min_kg=prescribed_min,
        prescribed_load_max_kg=prescribed_max,
        target_rpe_min=rpe_min,
        target_rpe_max=rpe_max,
        tempo="Controlled descent",
        pause="2 seconds at the intended bottom position",
        rest_seconds=180,
        frequency="1–2 squat exposures per week",
        duration_weeks=2,
        placement="After warm-ups and before normal working sets",
        progression_rule=(
            "After 2 consecutive sessions with stable bottom-position measurements, increase 2.5–5 kg "
            "while maintaining the target RPE."
        ),
        regression_rule=(
            "If technique degrades or RPE exceeds target by at least 1, keep the load unchanged or reduce 2.5–5 kg."
        ),
        reassessment_metric="Bottom knee-angle variation across at least 3 valid repetitions",
        reassessment_target="Reduce rep-to-rep variation while maintaining the intended depth.",
        limitation=limitation,
        data_flags=flags,
    )


def generate_professional_coaching(
    *,
    exercise: Optional[str],
    quality: Optional[str],
    view: Optional[str],
    comparisons: Sequence[object],
    reference_load: Optional[float],
    measurement_confidence: Optional[float] = None,
    actual_rpe: Optional[float] = None,
    user_confirmed: Sequence[object] = (),
) -> tuple[str, Optional[ProfessionalRecommendation], list[str]]:
    """Select one specific intervention without changing upstream evidence."""
    if exercise is None or exercise.lower() != "squat":
        return "NOT_IMPLEMENTED", None, ["Professional coaching is not implemented for this exercise."]
    if quality in {None, "INSUFFICIENT"}:
        return "INSUFFICIENT", None, ["Insufficient reliable evidence for a specific prescription."]

    depth = next(
        (
            item for item in comparisons
            if item.category == "DEPTH"
            and item.metric == "knee_angle_bottom"
            and item.severity == "MEANINGFUL_VARIATION"
        ),
        None,
    )
    if depth is None:
        return "NO_CORRECTION_REQUIRED", None, ["No meaningful bottom-position variation was detected."]

    confirmed = any(getattr(item, "category", None) == "DEPTH_INCONSISTENCY" for item in user_confirmed)
    recommendation = _depth_prescription(
        depth,
        quality=quality,
        view=view or "UNKNOWN",
        reference_load=reference_load,
        measurement_confidence=measurement_confidence,
        actual_rpe=actual_rpe,
        user_confirmed=confirmed,
    )
    return ("LIMITED" if quality == "LIMITED" else "OBSERVATIONAL"), recommendation, []
