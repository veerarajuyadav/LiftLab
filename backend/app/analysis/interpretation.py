"""Conservative personal interpretation over stored LiftLab evidence."""

import json
from dataclasses import dataclass
from typing import Optional, Sequence


INTERPRETATION_VERSION = "personal-interpretation-v1"
SUPPORTED_CATEGORIES = {
    "DEPTH",
    "TEMPO",
    "TORSO",
    "REPETITION_CONSISTENCY",
    "TRAJECTORY",
    "SYMMETRY",
    "RPE_CONTEXT",
    "OVERALL",
}
BASELINE_USABLE_MINIMUM = 3
MILD_DEVIATION_MAD = 1.0
MEANINGFUL_DEVIATION_MAD = 2.0
STRONG_DEVIATION_MAD = 3.0


@dataclass(frozen=True)
class Interpretation:
    observation_id: Optional[int]
    category: str
    interpretation_type: str
    statement: str
    evidence: list[str]
    confidence: str
    severity: str
    baseline_comparison: str
    training_context: dict[str, object]
    limitations: list[str]


@dataclass(frozen=True)
class InterpretationResult:
    status: str
    interpretations: list[Interpretation]


def _baseline_state(baseline: Optional[dict[str, object]]) -> tuple[bool, str]:
    if not baseline:
        return False, "Personal baseline unavailable"
    count = int(baseline.get("videos_included", 0) or 0)
    state = str(baseline.get("state", "INSUFFICIENT_DATA"))
    return count >= BASELINE_USABLE_MINIMUM and state not in {"INSUFFICIENT_DATA"}, state


def _metric_baseline(
    observation: object, baseline: Optional[dict[str, object]]
) -> Optional[dict[str, object]]:
    if not baseline:
        return None
    metric = getattr(observation, "metric", None)
    return next(
        (
            item
            for item in baseline.get("metrics", [])
            if item.get("key") == metric
        ),
        None,
    )


def _deviation_level(
    observed: Optional[float],
    median: Optional[float],
    mad: Optional[float],
) -> tuple[str, Optional[float]]:
    if observed is None or median is None:
        return "UNAVAILABLE", None
    difference = observed - median
    if mad is None or mad == 0:
        return ("WITHIN_PATTERN" if difference == 0 else "MEANINGFUL_DEVIATION"), difference
    ratio = abs(difference) / mad
    if ratio >= STRONG_DEVIATION_MAD:
        return "STRONG_DEVIATION", ratio
    if ratio >= MEANINGFUL_DEVIATION_MAD:
        return "MEANINGFUL_DEVIATION", ratio
    if ratio >= MILD_DEVIATION_MAD:
        return "MILD_DEVIATION", ratio
    return "WITHIN_PATTERN", ratio


def _context_dict(context: Optional[dict[str, object]]) -> dict[str, object]:
    return context or {}


def generate_interpretation(
    *,
    analysis_quality: Optional[str],
    observations: Sequence[object],
    baseline: Optional[dict[str, object]],
    rpe: Optional[object],
    training_context: Optional[dict[str, object]],
) -> InterpretationResult:
    context = _context_dict(training_context)
    if analysis_quality == "INSUFFICIENT":
        return InterpretationResult(
            "INSUFFICIENT_EVIDENCE",
            [
                Interpretation(
                    observation_id=None,
                    category="OVERALL",
                    interpretation_type="INSUFFICIENT_EVIDENCE",
                    statement="There is not enough reliable analysis evidence for a personal interpretation.",
                    evidence=["Analysis quality: INSUFFICIENT"],
                    confidence="Low",
                    severity="INFO",
                    baseline_comparison="Personal baseline not evaluated.",
                    training_context=context,
                    limitations=["Upstream analysis quality is INSUFFICIENT."],
                )
            ],
        )

    baseline_usable, baseline_label = _baseline_state(baseline)
    limitations: list[str] = []
    if analysis_quality == "LIMITED":
        limitations.append("Current analysis quality is LIMITED.")
    if not baseline_usable:
        limitations.append(
            "Personal baseline unavailable; observation is reported without a personal-deviation conclusion."
        )

    interpretations: list[Interpretation] = []
    deviation_levels: list[str] = []
    for observation in observations:
        category = getattr(observation, "category", "")
        if category not in SUPPORTED_CATEGORIES - {"RPE_CONTEXT", "OVERALL"}:
            continue
        metric = getattr(observation, "metric", "")
        evidence = [getattr(observation, "evidence", "Stored observation evidence.")]
        metric_baseline = _metric_baseline(observation, baseline)
        if not baseline_usable or metric_baseline is None:
            statement = (
                f"{category.title().replace('_', ' ')} observation is reported without "
                "a personal-deviation conclusion."
            )
            comparison = baseline_label
            level = "UNAVAILABLE"
        else:
            observed = getattr(observation, "observed_value", None)
            level, ratio = _deviation_level(
                observed,
                metric_baseline.get("median"),
                metric_baseline.get("mad"),
            )
            deviation_levels.append(level)
            if level == "WITHIN_PATTERN":
                statement = (
                    f"{category.title().replace('_', ' ')} movement is consistent "
                    "with the athlete's recent baseline."
                )
            elif level in {"MEANINGFUL_DEVIATION", "STRONG_DEVIATION"}:
                statement = (
                    f"{category.title().replace('_', ' ')} movement is substantially "
                    "different from the athlete's recent pattern."
                )
                evidence.append(
                    "This may reflect a different movement strategy on this set; "
                    "the available data cannot establish why."
                )
            else:
                statement = (
                    f"{category.title().replace('_', ' ')} movement is mildly different "
                    "from the athlete's recent pattern."
                )
            comparison = (
                f"{level}; baseline median={metric_baseline.get('median')}, "
                f"MAD={metric_baseline.get('mad')}, robust distance={ratio}"
            )
        interpretations.append(
            Interpretation(
                observation_id=getattr(observation, "id", None),
                category=category,
                interpretation_type=level,
                statement=statement,
                evidence=evidence,
                confidence="Low" if analysis_quality == "LIMITED" else "Moderate",
                severity="NOTICE" if level in {"MEANINGFUL_DEVIATION", "STRONG_DEVIATION"} else "INFO",
                baseline_comparison=comparison,
                training_context=context,
                limitations=list(limitations),
            )
        )

    if rpe is not None and getattr(rpe, "evidence_available", False):
        reported = context.get("reported_rpe")
        interpretations.append(
            Interpretation(
                observation_id=None,
                category="RPE_CONTEXT",
                interpretation_type="CONTEXT",
                statement="The observed movement pattern occurred during a set with available independent RPE evidence.",
                evidence=[
                    f"RPE degradation: {getattr(rpe, 'degradation', 'Unknown')}",
                    f"RPE confidence: {getattr(rpe, 'confidence', 'Low')}",
                ],
                confidence=getattr(rpe, "confidence", "Low"),
                severity="INFO",
                baseline_comparison="RPE provides context and does not establish causation.",
                training_context={**context, "reported_rpe": reported},
                limitations=["The available evidence cannot establish that effort caused a movement change."],
            )
        )

    if not baseline_usable:
        status = "INSUFFICIENT_EVIDENCE"
    elif not deviation_levels:
        status = "INSUFFICIENT_EVIDENCE"
    elif all(level == "WITHIN_PATTERN" for level in deviation_levels):
        status = "STABLE"
    elif any(level in {"MEANINGFUL_DEVIATION", "STRONG_DEVIATION"} for level in deviation_levels) and (
        "WITHIN_PATTERN" in deviation_levels
    ):
        status = "MIXED_EVIDENCE"
    elif any(level in {"MEANINGFUL_DEVIATION", "STRONG_DEVIATION"} for level in deviation_levels):
        status = "MEANINGFUL_DEVIATION"
    else:
        status = "MINOR_DEVIATION"

    overall_statement = {
        "STABLE": "Current movement pattern is consistent with the athlete's personal baseline. No actionable deviation identified from the available evidence.",
        "MINOR_DEVIATION": "Some movement measures differ mildly from the athlete's recent pattern.",
        "MEANINGFUL_DEVIATION": "One or more movement measures are substantially different from the athlete's recent pattern.",
        "MIXED_EVIDENCE": "One metric differs from baseline, but available evidence is insufficient to establish a broader movement-pattern change.",
        "INSUFFICIENT_EVIDENCE": "There is not enough reliable personal evidence for a meaningful overall interpretation.",
    }[status]
    interpretations.append(
        Interpretation(
            observation_id=None,
            category="OVERALL",
            interpretation_type=status,
            statement=overall_statement,
            evidence=[f"Analysis quality: {analysis_quality or 'UNKNOWN'}", *limitations],
            confidence="Low" if status == "INSUFFICIENT_EVIDENCE" else "Moderate",
            severity="NOTICE" if status in {"MEANINGFUL_DEVIATION", "MIXED_EVIDENCE"} else "INFO",
            baseline_comparison=baseline_label,
            training_context=context,
            limitations=limitations,
        )
    )
    return InterpretationResult(status, interpretations)


def serialize_list(values: list[str]) -> str:
    return json.dumps(values)
