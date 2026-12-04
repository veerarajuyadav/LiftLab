"""Conservative adjacent-repetition comparisons within one analysis."""

from dataclasses import dataclass
from typing import Optional, Sequence

from .rep_quality import valid_reps

WITHIN_VIDEO_VERSION = "within-video-comparison-v1"
MIN_REP_CONFIDENCE = 0.65
MIN_BILATERAL_CONFIDENCE = 0.70
DEPTH_THRESHOLD_DEGREES = 3.0
DEPTH_OFFSET_THRESHOLD = 0.003
TEMPO_THRESHOLD_SECONDS = 0.20
TORSO_THRESHOLD_DEGREES = 5.0
TRAJECTORY_THRESHOLD = 0.02


@dataclass(frozen=True)
class WithinVideoComparison:
    rep_a: int
    rep_b: int
    category: str
    metric: str
    value_a: float
    value_b: float
    difference: float
    difference_unit: str
    relative_difference: Optional[float]
    confidence: float
    severity: str
    evidence: str
    message: str
    comparison_type: str


def _relative(first: float, last: float) -> Optional[float]:
    if first == 0:
        return None
    return ((last - first) / abs(first)) * 100


def _confidence(first: object, last: object, *, factor: float = 1.0) -> float:
    values = [getattr(first, "confidence", None), getattr(last, "confidence", None)]
    return min((value for value in values if value is not None), default=0.0) * factor


def _comparison(
    first: object,
    last: object,
    *,
    category: str,
    metric: str,
    unit: str,
    threshold: float,
    message: str,
    factor: float = 1.0,
) -> Optional[WithinVideoComparison]:
    value_a = getattr(first, metric, None)
    value_b = getattr(last, metric, None)
    if value_a is None or value_b is None:
        return None
    difference = value_b - value_a
    if abs(difference) < threshold:
        severity = "STABLE" if abs(difference) == 0 else "MINOR_VARIATION"
    else:
        severity = "MEANINGFUL_VARIATION"
    confidence = _confidence(first, last, factor=factor)
    return WithinVideoComparison(
        rep_a=first.rep_number,
        rep_b=last.rep_number,
        category=category,
        metric=metric,
        value_a=value_a,
        value_b=value_b,
        difference=difference,
        difference_unit=unit,
        relative_difference=_relative(value_a, value_b),
        confidence=confidence,
        severity=severity,
        evidence=f"Adjacent valid repetitions {first.rep_number} and {last.rep_number} were compared.",
        message=message.format(rep=last.rep_number, difference=difference),
        comparison_type="ADJACENT_REPS",
    )


def generate_within_video_comparisons(
    analysis: object,
    reps: Sequence[object],
) -> list[WithinVideoComparison]:
    """Compare adjacent valid repetitions without making causal conclusions."""
    usable = valid_reps(reps)
    if getattr(analysis, "quality_status", None) == "INSUFFICIENT" or len(usable) < 2:
        return []

    result: list[WithinVideoComparison] = []
    for first, last in zip(usable, usable[1:]):
        depth_factor = (
            0.70 if getattr(analysis, "view_type", "UNKNOWN") == "UNKNOWN" else 1.0
        )
        for item in (
            _comparison(
                first, last, category="DEPTH", metric="knee_angle_bottom",
                unit="°", threshold=DEPTH_THRESHOLD_DEGREES, factor=depth_factor,
                message="Rep {rep} showed a different bottom knee-angle measurement by {difference:+.2f}°.",
            ),
            _comparison(
                first, last, category="DEPTH", metric="hip_knee_vertical_offset",
                unit="normalized", threshold=DEPTH_OFFSET_THRESHOLD, factor=depth_factor,
                message="Rep {rep} showed a different depth-related offset by {difference:+.3f}.",
            ),
            _comparison(
                first, last, category="TEMPO", metric="descent_duration_seconds",
                unit="s", threshold=TEMPO_THRESHOLD_SECONDS,
                message="Rep {rep} descent duration changed by {difference:+.3f} s.",
            ),
            _comparison(
                first, last, category="TEMPO", metric="duration_seconds",
                unit="s", threshold=TEMPO_THRESHOLD_SECONDS,
                message="Rep {rep} total duration changed by {difference:+.3f} s.",
            ),
            _comparison(
                first, last, category="TEMPO", metric="ascent_duration_seconds",
                unit="s", threshold=TEMPO_THRESHOLD_SECONDS,
                message="Rep {rep} ascent duration changed by {difference:+.3f} s.",
            ),
            _comparison(
                first, last, category="TORSO", metric="torso_angle_bottom",
                unit="°", threshold=TORSO_THRESHOLD_DEGREES,
                message="Rep {rep} bottom torso-angle measurement changed by {difference:+.2f}°.",
            ),
            _comparison(
                first, last, category="TORSO", metric="torso_angle_ascent_change",
                unit="°", threshold=TORSO_THRESHOLD_DEGREES,
                message="Rep {rep} torso-angle change differed by {difference:+.2f}°.",
            ),
            _comparison(
                first, last, category="TRAJECTORY", metric="hip_vertical_displacement",
                unit="normalized", threshold=TRAJECTORY_THRESHOLD,
                message="Rep {rep} hip vertical displacement differed by {difference:+.3f}.",
            ),
        ):
            if item is not None:
                result.append(item)

        bilateral = getattr(analysis, "bilateral_landmark_percentage", 0.0) or 0.0
        if bilateral >= MIN_BILATERAL_CONFIDENCE:
            item = _comparison(
                first, last, category="SYMMETRY", metric="left_right_difference",
                unit="normalized", threshold=TRAJECTORY_THRESHOLD,
                message="Rep {rep} bilateral difference changed by {difference:+.3f}.",
            )
            if item is not None:
                result.append(item)
    return result
