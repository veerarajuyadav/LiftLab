from dataclasses import dataclass, replace
from statistics import median
from typing import Optional

from .rep_quality import MIN_VALID_REP_CONFIDENCE, valid_reps

OBSERVATION_VERSION = "v3.1"
MIN_REP_CONFIDENCE = MIN_VALID_REP_CONFIDENCE
MIN_LIMITED_MEASUREMENT_CONFIDENCE = 0.50
MIN_BILATERAL_CONFIDENCE = 0.70
TEMPO_VARIATION_THRESHOLD = 0.10
TORSO_VARIATION_THRESHOLD = 3.0
DEPTH_VARIATION_THRESHOLD = 0.02
TRAJECTORY_VARIATION_THRESHOLD = 0.02


@dataclass(frozen=True)
class Observation:
    rep_number: Optional[int]
    category: str
    metric: str
    observation_type: str
    observed_value: Optional[float]
    baseline_value: Optional[float]
    deviation: Optional[float]
    deviation_unit: Optional[str]
    confidence: float
    severity: str
    evidence: str
    message: str


def _values(reps: list[object], attribute: str) -> list[float]:
    return [
        value
        for rep in reps
        if (value := getattr(rep, attribute, None)) is not None
    ]


def _confidence(reps: list[object]) -> float:
    values = _values(reps, "confidence")
    return min(values) if values else 0.0


def _range(values: list[float]) -> float:
    return max(values) - min(values)


def _quality_allows(analysis: object, reps: list[object]) -> bool:
    quality = getattr(analysis, "quality_status", None)
    if quality == "INSUFFICIENT":
        return False
    if quality == "RELIABLE":
        return _confidence(reps) >= MIN_REP_CONFIDENCE
    return (
        quality == "LIMITED"
        and (getattr(analysis, "measurement_confidence", 0.0) or 0.0)
        >= MIN_LIMITED_MEASUREMENT_CONFIDENCE
        and _confidence(reps) >= MIN_REP_CONFIDENCE
    )


def _observation(
    *,
    category: str,
    metric: str,
    observation_type: str,
    value: Optional[float],
    unit: Optional[str],
    confidence: float,
    evidence: str,
    message: str,
    rep_number: Optional[int] = None,
) -> Observation:
    return Observation(
        rep_number=rep_number,
        category=category,
        metric=metric,
        observation_type=observation_type,
        observed_value=value,
        baseline_value=None,
        deviation=None,
        deviation_unit=unit,
        confidence=confidence,
        severity="NOTICE" if value and value > 0 else "INFO",
        evidence=evidence,
        message=message,
    )


def generate_observations(
    analysis: object,
    reps: list[object],
    baseline: Optional[dict[str, object]] = None,
) -> list[Observation]:
    """Generate descriptive observations from stored measurements only."""
    usable_reps = valid_reps(reps)
    if not _quality_allows(analysis, usable_reps) or len(usable_reps) < 2:
        return []

    confidence = _confidence(usable_reps)
    result: list[Observation] = []

    descent = _values(usable_reps, "descent_duration_seconds")
    if len(descent) >= 2:
        variation = _range(descent)
        if variation >= TEMPO_VARIATION_THRESHOLD:
            result.append(
                _observation(
                    category="TEMPO",
                    metric="descent_duration_seconds",
                    observation_type="REP_VARIATION",
                    value=variation,
                    unit="s",
                    confidence=confidence,
                    evidence=f"{len(usable_reps)} valid repetitions used.",
                    message=f"Descent duration varied by {variation:.2f} s across repetitions.",
                )
            )

    torso = _values(usable_reps, "torso_angle_ascent_change")
    if len(torso) >= 2:
        variation = _range(torso)
        if variation >= TORSO_VARIATION_THRESHOLD:
            result.append(
                _observation(
                    category="TORSO",
                    metric="torso_angle_ascent_change",
                    observation_type="REP_VARIATION",
                    value=variation,
                    unit="°",
                    confidence=confidence,
                    evidence=f"{len(usable_reps)} valid repetitions used.",
                    message=f"Torso-angle change varied by {variation:.1f}° across repetitions.",
                )
            )

    depth = _values(usable_reps, "depth_metric")
    if len(depth) >= 2:
        variation = _range(depth)
        if variation <= DEPTH_VARIATION_THRESHOLD:
            result.append(
                _observation(
                    category="DEPTH",
                    metric="depth_metric",
                    observation_type="CONSISTENCY",
                    value=variation,
                    unit="normalized",
                    confidence=confidence,
                    evidence=f"{len(usable_reps)} valid repetitions used.",
                    message="Depth-related metric was consistent across repetitions.",
                )
            )
        else:
            result.append(
                _observation(
                    category="DEPTH",
                    metric="depth_metric",
                    observation_type="REP_VARIATION",
                    value=variation,
                    unit="normalized",
                    confidence=confidence,
                    evidence=f"{len(usable_reps)} valid repetitions used.",
                    message=f"Depth-related metric varied by {variation:.3f} across repetitions.",
                )
            )

    trajectories = _values(usable_reps, "hip_vertical_displacement")
    if len(trajectories) >= 2 and _range(trajectories) >= TRAJECTORY_VARIATION_THRESHOLD:
        variation = _range(trajectories)
        result.append(
            _observation(
                category="TRAJECTORY",
                metric="hip_vertical_displacement",
                observation_type="REP_VARIATION",
                value=variation,
                unit="normalized",
                confidence=confidence,
                evidence=f"{len(usable_reps)} valid repetitions used.",
                message=f"Hip vertical displacement differed by {variation:.3f} across repetitions.",
            )
        )

    consistency = getattr(analysis, "rep_consistency", None)
    if consistency is not None:
        result.append(
            _observation(
                category="REPETITION_CONSISTENCY",
                metric="rep_consistency",
                observation_type="SUMMARY",
                value=consistency,
                unit="ratio",
                confidence=confidence,
                evidence=f"{len(usable_reps)} valid repetitions with minimum confidence {confidence:.2f}.",
                message=f"Rep consistency was {consistency:.2f} for the analyzed repetitions.",
            )
        )

    bilateral = getattr(analysis, "bilateral_landmark_percentage", 0.0) or 0.0
    if bilateral >= MIN_BILATERAL_CONFIDENCE:
        symmetry = _values(usable_reps, "left_right_difference")
        if symmetry:
            result.append(
                _observation(
                    category="SYMMETRY",
                    metric="left_right_difference",
                    observation_type="BILATERAL_MEASUREMENT_AVAILABLE",
                    value=median(symmetry),
                    unit="normalized",
                    confidence=confidence,
                    evidence=f"Bilateral visibility was {bilateral:.2f}.",
                    message="Bilateral movement measurements were available; no asymmetry conclusion was generated.",
                )
            )
    if baseline:
        for index, item in enumerate(result):
            metric = next(
                (
                    candidate
                    for candidate in baseline.get("metrics", [])
                    if candidate.get("key") == item.metric
                ),
                None,
            )
            if metric and metric.get("median") is not None:
                difference = item.observed_value - metric["median"]
                mad = metric.get("mad")
                result[index] = replace(
                    item,
                    baseline_value=metric["median"],
                    deviation=difference,
                    evidence=(
                        f"{item.evidence} Baseline median: {metric['median']:.3f}; "
                        f"MAD: {mad:.3f}."
                        if mad is not None
                        else f"{item.evidence} Baseline median: {metric['median']:.3f}."
                    ),
                    message=(
                        f"{item.message} Current value differs from the personal "
                        f"baseline by {difference:.3f}."
                    ),
                )
    return result
