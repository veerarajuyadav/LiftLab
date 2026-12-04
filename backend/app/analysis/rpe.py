"""Transparent RPE estimation from existing CV/performance evidence.

This module deliberately does not claim to measure physiological effort.  It
uses the programmed target as context and stored rep measurements as evidence.
"""

from dataclasses import dataclass
from statistics import median
from typing import Optional, Sequence

from .rep_quality import MIN_VALID_REP_CONFIDENCE, valid_reps

RPE_ESTIMATION_VERSION = "squat-independent-evidence-v2"
MIN_REP_CONFIDENCE = MIN_VALID_REP_CONFIDENCE
MIN_LIMITED_MEASUREMENT_CONFIDENCE = 0.50


@dataclass(frozen=True)
class RPEEstimate:
    estimated_rpe_min: Optional[float]
    estimated_rpe_max: Optional[float]
    confidence: str
    estimation_method: str
    evidence_available: bool
    evidence_limitations: list[str]
    degradation: str
    degradation_evidence: list[str]
    supporting_evidence: list[str]
    comparison_state: str
    comparison_observation: Optional[str]
    reason: Optional[str]


def parse_rpe_range(minimum: Optional[float], maximum: Optional[float]) -> Optional[tuple[float, float]]:
    if minimum is None and maximum is None:
        return None
    lower = minimum if minimum is not None else maximum
    upper = maximum if maximum is not None else minimum
    if lower is None or upper is None:
        return None
    return (min(lower, upper), max(lower, upper))


def _percent_change(first: float, last: float) -> Optional[float]:
    if first == 0:
        return None
    return ((last - first) / abs(first)) * 100


def calculate_rep_degradation(reps: Sequence[object]) -> tuple[str, list[str], float]:
    """Return a descriptive degradation level, evidence, and consistency ratio."""
    valid = valid_reps(reps)
    if len(valid) < 2:
        return "Unknown", ["fewer than two valid repetitions"], 0.0

    evidence: list[str] = []
    changes: list[float] = []
    first, last = valid[0], valid[-1]
    for attribute, label in (
        ("ascent_duration_seconds", "ascent time"),
        ("duration_seconds", "rep duration"),
    ):
        start = getattr(first, attribute, None)
        finish = getattr(last, attribute, None)
        if start is not None and finish is not None:
            change = _percent_change(start, finish)
            if change is not None:
                changes.append(abs(change))
                evidence.append(f"{label} changed by {change:+.1f}%")

    consistency_values = [
        value for value in (getattr(rep, "confidence", None) for rep in valid)
        if value is not None
    ]
    consistency = min(consistency_values) if consistency_values else 0.0
    evidence.append(f"movement consistency = {consistency * 100:.0f}%")
    largest_change = max(changes, default=None)
    if largest_change is None:
        return "Unknown", ["duration evidence unavailable", *evidence], consistency
    if largest_change >= 25:
        level = "High"
    elif largest_change >= 10:
        level = "Moderate"
    else:
        level = "Low"
    return level, evidence, consistency


def _comparison(
    target: Optional[tuple[float, float]],
    reported: Optional[tuple[float, float]],
    estimated: Optional[tuple[float, float]],
) -> tuple[str, Optional[str]]:
    if estimated is None:
        return "INCONCLUSIVE", None
    if reported is not None:
        if reported[1] < estimated[0]:
            return "REPORTED_ESTIMATE_DISAGREEMENT", "Reported effort was lower than the video-derived estimate."
        if reported[0] > estimated[1]:
            return "REPORTED_ESTIMATE_DISAGREEMENT", "Reported effort was higher than the video-derived estimate."
    if target is None:
        return "INCONCLUSIVE", None
    if estimated[1] < target[0]:
        return "BELOW_TARGET", "The estimated effort range is below the programmed target range."
    if estimated[0] > target[1]:
        return "ABOVE_TARGET", "The estimated effort range is above the programmed target range."
    return "MATCHES_TARGET", "The estimated effort range overlaps the programmed target range."


class RPEAnalyzer:
    def analyze(
        self,
        *,
        quality_status: Optional[str],
        measurement_confidence: Optional[float],
        reps: Sequence[object],
        target_rpe: Optional[tuple[float, float]],
        reported_rpe: Optional[tuple[float, float]],
        planned_reps: Optional[int],
        rep_consistency: Optional[float],
    ) -> RPEEstimate:
        raise NotImplementedError


class SquatRPEAnalyzer(RPEAnalyzer):
    def analyze(
        self,
        *,
        quality_status: Optional[str],
        measurement_confidence: Optional[float],
        reps: Sequence[object],
        target_rpe: Optional[tuple[float, float]],
        reported_rpe: Optional[tuple[float, float]],
        planned_reps: Optional[int],
        rep_consistency: Optional[float],
    ) -> RPEEstimate:
        limitations = ["video alone cannot establish exact physiological RPE", "bar velocity unavailable"]
        if quality_status == "INSUFFICIENT":
            limitations.insert(0, "analysis quality insufficient")
            return RPEEstimate(None, None, "Low", RPE_ESTIMATION_VERSION, False, limitations, "Unknown", ["insufficient reliable performance evidence"], [], "INCONCLUSIVE", None, "insufficient_independent_evidence")
        usable_reps = valid_reps(reps)
        if quality_status != "RELIABLE" or len(usable_reps) < 3 or (measurement_confidence or 0) < 0.65:
            limitations.insert(0, "reliable multi-rep evidence unavailable")
            return RPEEstimate(None, None, "Low", RPE_ESTIMATION_VERSION, False, limitations, "Unknown", ["insufficient reliable performance evidence"], [], "INCONCLUSIVE", None, "insufficient_independent_evidence")
        degradation, degradation_evidence, consistency = calculate_rep_degradation(usable_reps)
        if degradation == "Unknown" or rep_consistency is None or rep_consistency < 0.75:
            limitations.insert(0, "rep duration evidence unavailable")
            return RPEEstimate(None, None, "Low", RPE_ESTIMATION_VERSION, False, limitations, degradation, degradation_evidence, [], "INCONCLUSIVE", None, "insufficient_independent_evidence")

        # This is an observed-effort band, not a physiological measurement.
        # It is based only on degradation and consistency; target/reported RPE
        # are intentionally absent from this calculation.
        lower, upper = {
            "Low": (6.0, 7.0),
            "Moderate": (7.0, 8.0),
            "High": (8.0, 9.0),
        }[degradation]
        evidence = [
            f"{len(usable_reps)} valid repetitions detected",
            f"movement consistency = {consistency * 100:.0f}%",
            f"stored rep consistency = {rep_consistency * 100:.0f}%",
        ]
        confidence = "Moderate" if consistency >= 0.80 and rep_consistency >= 0.80 else "Low"
        estimated = (lower, upper)
        comparison_state, comparison_observation = _comparison(target_rpe, reported_rpe, estimated)
        return RPEEstimate(
            lower, upper, confidence, RPE_ESTIMATION_VERSION, True, limitations,
            degradation, degradation_evidence, evidence, comparison_state, comparison_observation, None,
        )


class BenchRPEAnalyzer(RPEAnalyzer):
    def analyze(self, **_: object) -> RPEEstimate:
        return unavailable_exercise_result("bench press")


class DeadliftRPEAnalyzer(RPEAnalyzer):
    def analyze(self, **_: object) -> RPEEstimate:
        return unavailable_exercise_result("deadlift")


def unavailable_exercise_result(exercise: str) -> RPEEstimate:
    return RPEEstimate(
        None, None, "Low", RPE_ESTIMATION_VERSION, False,
        [f"{exercise} RPE evidence analyzer is not implemented yet"],
        "Unknown", ["required exercise-specific CV evidence unavailable"], [],
        "INCONCLUSIVE", None,
        "insufficient_independent_evidence",
    )


def analyzer_for(lift_type: Optional[str]) -> RPEAnalyzer:
    return {
        "squat": SquatRPEAnalyzer(),
        "bench": BenchRPEAnalyzer(),
        "deadlift": DeadliftRPEAnalyzer(),
    }.get(lift_type, BenchRPEAnalyzer())


def aggregate_historical_rpe(rows: Sequence[dict[str, object]]) -> dict[str, object]:
    reported = [row["reported_rpe"] for row in rows if row.get("reported_rpe") is not None]
    estimated = [row["estimated_rpe"] for row in rows if row.get("estimated_rpe") is not None]
    return {
        "sample_count": len(rows),
        "reported_sample_count": len(reported),
        "estimated_sample_count": len(estimated),
        "reported_rpe_median": median(reported) if reported else None,
        "estimated_rpe_median": median(estimated) if estimated else None,
        "rows": list(rows),
    }
