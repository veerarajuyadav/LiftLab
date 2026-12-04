from dataclasses import dataclass
from statistics import median
from typing import Optional


BASELINE_METRICS = (
    "knee_angle_bottom",
    "hip_angle_bottom",
    "hip_knee_vertical_offset",
    "torso_angle_bottom",
    "torso_angle_mid_ascent",
    "torso_angle_ascent_change",
    "duration_seconds",
    "descent_duration_seconds",
    "ascent_duration_seconds",
    "hip_vertical_displacement",
    "knee_vertical_displacement",
    "rep_consistency",
)

METRIC_LABELS = {
    "knee_angle_bottom": "Bottom knee angle",
    "hip_angle_bottom": "Bottom hip angle",
    "hip_knee_vertical_offset": "Raw hip-knee vertical offset",
    "torso_angle_bottom": "Torso inclination",
    "torso_angle_mid_ascent": "Torso inclination during ascent",
    "torso_angle_ascent_change": "Torso inclination change",
    "duration_seconds": "Rep duration",
    "descent_duration_seconds": "Descent duration",
    "ascent_duration_seconds": "Ascent duration",
    "hip_vertical_displacement": "Hip vertical displacement",
    "knee_vertical_displacement": "Knee vertical displacement",
    "rep_consistency": "Rep consistency",
}


@dataclass(frozen=True)
class BaselineRepSample:
    values: dict[str, Optional[float]]


@dataclass(frozen=True)
class BaselineVideoSample:
    video_id: int
    analysis_status: str
    quality_status: Optional[str]
    pose_detection_percentage: Optional[float]
    bilateral_landmark_percentage: Optional[float]
    measurement_confidence: Optional[float]
    view_type: Optional[str]
    reps: list[BaselineRepSample]
    rep_consistency: Optional[float]
    session_id: Optional[int] = None
    set_id: Optional[int] = None
    load_kg: Optional[float] = None
    exercise: Optional[str] = None
    planned_reps: Optional[int] = None
    actual_reps: Optional[int] = None
    target_rpe: Optional[float] = None
    actual_rpe: Optional[float] = None
    week_number: Optional[int] = None
    phase: Optional[int] = None
    date: Optional[str] = None
    chronology_key: tuple[int, str] = (2, "")
    chronology_source: str = "upload"


@dataclass(frozen=True)
class BaselineMetric:
    key: str
    label: str
    median: Optional[float]
    mad: Optional[float]
    sample_count: int
    robust_lower: Optional[float]
    robust_upper: Optional[float]


@dataclass(frozen=True)
class BaselineDeviation:
    key: str
    label: str
    current: Optional[float]
    baseline: Optional[float]
    difference: Optional[float]


def _valid_values(values: list[Optional[float]]) -> list[float]:
    return [value for value in values if value is not None]


def robust_statistics(values: list[Optional[float]]) -> tuple[
    Optional[float], Optional[float], int, Optional[float], Optional[float]
]:
    valid = _valid_values(values)
    if not valid:
        return None, None, 0, None, None
    center = median(valid)
    mad = median([abs(value - center) for value in valid])
    if len(valid) < 3:
        return center, mad, len(valid), None, None
    return center, mad, len(valid), center - (2 * mad), center + (2 * mad)


def eligible_video(video: BaselineVideoSample) -> bool:
    if video.analysis_status != "COMPLETED" or video.quality_status != "RELIABLE":
        return False
    if (video.pose_detection_percentage or 0.0) < 0.8:
        return False
    if (video.bilateral_landmark_percentage or 0.0) < 0.7:
        return False
    if (video.measurement_confidence or 0.0) < 0.65:
        return False
    if video.view_type in {"FRONT", "DIAGONAL", "UNSUITABLE"}:
        return False
    return bool(video.reps)


def eligibility_reason(video: BaselineVideoSample) -> Optional[str]:
    if video.analysis_status != "COMPLETED":
        return "ANALYSIS_NOT_COMPLETED"
    if video.quality_status != "RELIABLE":
        return "QUALITY_NOT_RELIABLE"
    if (video.pose_detection_percentage or 0.0) < 0.8:
        return "POSE_COVERAGE_BELOW_THRESHOLD"
    if (video.bilateral_landmark_percentage or 0.0) < 0.7:
        return "BILATERAL_VISIBILITY_BELOW_THRESHOLD"
    if (video.measurement_confidence or 0.0) < 0.65:
        return "MEASUREMENT_CONFIDENCE_BELOW_THRESHOLD"
    if video.view_type in {"FRONT", "DIAGONAL", "UNSUITABLE"}:
        return "UNSUITABLE_VIEW"
    if not video.reps:
        return "NO_VALID_REPS"
    return None


def historical_candidates(
    videos: list[BaselineVideoSample],
    current_video_id: int,
) -> tuple[list[BaselineVideoSample], list[dict[str, object]]]:
    current = next(
        (video for video in videos if video.video_id == current_video_id),
        None,
    )
    if current is None:
        raise ValueError(f"Current video {current_video_id} was not found.")

    candidates: list[BaselineVideoSample] = []
    excluded: list[dict[str, object]] = []
    for video in videos:
        if video.video_id == current_video_id:
            continue
        if video.chronology_source != current.chronology_source:
            excluded.append(
                {"video_id": video.video_id, "reason": "NO_CHRONOLOGICAL_CONTEXT"}
            )
            continue
        if video.chronology_key >= current.chronology_key:
            excluded.append(
                {"video_id": video.video_id, "reason": "FUTURE_VIDEO"}
            )
            continue
        reason = eligibility_reason(video)
        if reason is not None:
            excluded.append({"video_id": video.video_id, "reason": reason})
            continue
        candidates.append(video)
    candidates.sort(key=lambda video: video.chronology_key)
    return candidates, excluded


def _rep_values(video: BaselineVideoSample, key: str) -> list[Optional[float]]:
    if key == "rep_consistency":
        return [video.rep_consistency]
    return [rep.values.get(key) for rep in video.reps]


def _metric_summary(
    key: str, eligible: list[BaselineVideoSample]
) -> BaselineMetric:
    statistics = robust_statistics(
        [value for video in eligible for value in _rep_values(video, key)]
    )
    return BaselineMetric(
        key=key,
        label=METRIC_LABELS[key],
        median=statistics[0],
        mad=statistics[1],
        sample_count=statistics[2],
        robust_lower=statistics[3],
        robust_upper=statistics[4],
    )


def calculate_baseline(videos: list[BaselineVideoSample]) -> dict[str, object]:
    eligible = [video for video in videos if eligible_video(video)]
    metrics = [_metric_summary(key, eligible) for key in BASELINE_METRICS]
    video_count = len(eligible)
    if video_count == 0 or video_count == 1:
        state = "INSUFFICIENT_DATA"
    elif video_count == 2:
        state = "PRELIMINARY"
    else:
        state = "ESTABLISHED"
    return {
        "state": state,
        "strength": "STRONGER" if video_count >= 5 else None,
        "videos_included": video_count,
        "valid_reps_included": sum(len(video.reps) for video in eligible),
        "metrics": [metric.__dict__ for metric in metrics],
        "included_videos": [
            {
                "video_id": video.video_id,
                "session_id": video.session_id,
                "set_id": video.set_id,
                "exercise": video.exercise,
                "load_kg": video.load_kg,
                "planned_reps": video.planned_reps,
                "actual_reps": video.actual_reps,
                "target_rpe": video.target_rpe,
                "actual_rpe": video.actual_rpe,
                "week_number": video.week_number,
                "phase": video.phase,
                "date": video.date,
            }
            for video in eligible
        ],
    }


def current_metrics(video: BaselineVideoSample) -> dict[str, Optional[float]]:
    return {
        key: (
            median(_valid_values(_rep_values(video, key)))
            if _valid_values(_rep_values(video, key))
            else None
        )
        for key in BASELINE_METRICS
    }


def deviations(
    current: dict[str, Optional[float]],
    baseline: dict[str, object],
) -> list[dict[str, Optional[float] | str]]:
    result: list[dict[str, Optional[float] | str]] = []
    for metric in baseline["metrics"]:
        baseline_value = metric["median"]
        current_value = current.get(metric["key"])
        result.append(
            {
                "key": metric["key"],
                "label": metric["label"],
                "current": current_value,
                "baseline": baseline_value,
                "difference": (
                    current_value - baseline_value
                    if current_value is not None and baseline_value is not None
                    else None
                ),
            }
        )
    return result


def trend_observations(videos: list[BaselineVideoSample]) -> list[dict[str, object]]:
    eligible = [video for video in videos if eligible_video(video)]
    if len(eligible) < 3:
        return []
    trends: list[dict[str, object]] = []
    for key in (
        "knee_angle_bottom",
        "hip_angle_bottom",
        "torso_angle_bottom",
        "torso_angle_ascent_change",
        "descent_duration_seconds",
        "ascent_duration_seconds",
        "rep_consistency",
    ):
        points = [
            median(values)
            for video in eligible
            if (values := _valid_values(_rep_values(video, key)))
        ]
        if len(points) < 3:
            continue
        delta = points[-1] - points[0]
        direction = "INCREASING" if delta > 0 else "DECREASING" if delta < 0 else "STABLE"
        trends.append(
            {
                "key": key,
                "label": METRIC_LABELS[key],
                "direction": direction,
                "change": delta,
                "sample_count": len(points),
            }
        )
    return trends
