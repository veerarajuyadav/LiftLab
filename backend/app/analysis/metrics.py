from math import acos, atan2, degrees, sqrt
from statistics import mean, median, pstdev
from typing import Optional

from .errors import AnalysisError
from .camera_view import classify_camera_view
from .models import FrameObservation, Landmark, RepMetrics, SquatAnalysis
from .rep_quality import valid_reps

MIN_LANDMARK_VISIBILITY = 0.45


def _point(observation: FrameObservation, name: str) -> Optional[Landmark]:
    point = observation.landmarks.get(name)
    if point is None or point.visibility < MIN_LANDMARK_VISIBILITY:
        return None
    return point


def _midpoint(
    observation: FrameObservation, left_name: str, right_name: str
) -> Optional[tuple[float, float]]:
    left = _point(observation, left_name)
    right = _point(observation, right_name)
    if left is None or right is None:
        return None
    return (mean((left.x, right.x)), mean((left.y, right.y)))


def torso_angle(observation: FrameObservation) -> Optional[float]:
    shoulder = _midpoint(observation, "left_shoulder", "right_shoulder")
    hip = _midpoint(observation, "left_hip", "right_hip")
    if shoulder is None or hip is None:
        for side in ("left", "right"):
            shoulder_point = _point(observation, f"{side}_shoulder")
            hip_point = _point(observation, f"{side}_hip")
            if shoulder_point is not None and hip_point is not None:
                shoulder = (shoulder_point.x, shoulder_point.y)
                hip = (hip_point.x, hip_point.y)
                break
    if shoulder is None or hip is None:
        return None
    dx = shoulder[0] - hip[0]
    dy = shoulder[1] - hip[1]
    return degrees(atan2(abs(dx), abs(dy))) if abs(dy) > 1e-6 else None


def _average_y(observation: FrameObservation, names: tuple[str, str]) -> Optional[float]:
    points = [_point(observation, name) for name in names]
    visible = [point.y for point in points if point is not None]
    return mean(visible) if visible else None


def _average_xy(
    observation: FrameObservation, names: tuple[str, str]
) -> Optional[tuple[float, float]]:
    points = [_point(observation, name) for name in names]
    visible = [(point.x, point.y) for point in points if point is not None]
    if not visible:
        return None
    return (mean(point[0] for point in visible), mean(point[1] for point in visible))


def _distance(first: tuple[float, float], second: tuple[float, float]) -> float:
    return sqrt((first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2)


def _body_scale(observation: FrameObservation) -> Optional[float]:
    hip = _average_xy(observation, ("left_hip", "right_hip"))
    ankle = _average_xy(observation, ("left_ankle", "right_ankle"))
    if hip is None or ankle is None:
        return None
    scale = _distance(hip, ankle)
    return scale if scale > 1e-6 else None


def _joint_angle(
    first: Optional[Landmark],
    vertex: Optional[Landmark],
    third: Optional[Landmark],
) -> Optional[float]:
    if first is None or vertex is None or third is None:
        return None
    first_vector = (first.x - vertex.x, first.y - vertex.y)
    third_vector = (third.x - vertex.x, third.y - vertex.y)
    first_length = sqrt(first_vector[0] ** 2 + first_vector[1] ** 2)
    third_length = sqrt(third_vector[0] ** 2 + third_vector[1] ** 2)
    if first_length <= 1e-6 or third_length <= 1e-6:
        return None
    cosine = (
        (first_vector[0] * third_vector[0] + first_vector[1] * third_vector[1])
        / (first_length * third_length)
    )
    return degrees(acos(max(-1.0, min(1.0, cosine))))


def _average_joint_angle(
    observation: FrameObservation,
    first_name: str,
    vertex_name: str,
    third_name: str,
) -> Optional[float]:
    angles = [
        _joint_angle(
            _point(observation, f"{side}_{first_name}"),
            _point(observation, f"{side}_{vertex_name}"),
            _point(observation, f"{side}_{third_name}"),
        )
        for side in ("left", "right")
    ]
    visible = [angle for angle in angles if angle is not None]
    return mean(visible) if visible else None


def _trajectory(
    observations: list[FrameObservation],
) -> tuple[
    list[dict[str, float]],
    list[dict[str, float]],
    list[dict[str, float]],
    Optional[float],
]:
    scales = [scale for scale in (_body_scale(item) for item in observations) if scale is not None]
    if not scales:
        return [], [], [], None
    scale = median(scales)
    start_hip = _average_xy(observations[0], ("left_hip", "right_hip"))
    if start_hip is None:
        return [], [], [], None
    hip_points: list[dict[str, float]] = []
    knee_points: list[dict[str, float]] = []
    torso_points: list[dict[str, float]] = []
    for observation in observations:
        hip = _average_xy(observation, ("left_hip", "right_hip"))
        knee = _average_xy(observation, ("left_knee", "right_knee"))
        torso = torso_angle(observation)
        if hip is not None:
            hip_points.append(
                {
                    "frame": float(observation.frame_index),
                    "timestamp_seconds": observation.timestamp_seconds,
                    "x": (hip[0] - start_hip[0]) / scale,
                    "y": (hip[1] - start_hip[1]) / scale,
                }
            )
        if knee is not None:
            knee_points.append(
                {
                    "frame": float(observation.frame_index),
                    "timestamp_seconds": observation.timestamp_seconds,
                    "x": (knee[0] - start_hip[0]) / scale,
                    "y": (knee[1] - start_hip[1]) / scale,
                }
            )
        if torso is not None:
            torso_points.append(
                {
                    "frame": float(observation.frame_index),
                    "timestamp_seconds": observation.timestamp_seconds,
                    "angle": torso,
                }
            )
    return hip_points, knee_points, torso_points, scale


def _travel(observations: list[FrameObservation], names: tuple[str, str]) -> Optional[float]:
    values = [_average_y(observation, names) for observation in observations]
    values = [value for value in values if value is not None]
    return max(values) - min(values) if values else None


def _heel_change(
    start: FrameObservation, end: FrameObservation
) -> Optional[float]:
    changes = []
    for name in ("left_heel", "right_heel"):
        start_point = _point(start, name)
        end_point = _point(end, name)
        if start_point is not None and end_point is not None:
            changes.append(sqrt((end_point.x - start_point.x) ** 2 + (end_point.y - start_point.y) ** 2))
    return mean(changes) if changes else None


def _rep_metrics(
    rep_number: int,
    observations: list[FrameObservation],
    start_index: int,
    bottom_index: int,
    end_index: int,
    fps: float,
) -> RepMetrics:
    rep_observations = observations[start_index : end_index + 1]
    start = observations[start_index]
    bottom = observations[bottom_index]
    end = observations[end_index]
    mid_ascent = observations[bottom_index + max(0, (end_index - bottom_index) // 2)]
    torso_values = [torso_angle(item) for item in rep_observations]
    torso_values = [value for value in torso_values if value is not None]
    hip_trajectory, knee_trajectory, torso_trajectory, _ = _trajectory(
        rep_observations
    )
    hip_start = _average_xy(start, ("left_hip", "right_hip"))
    hip_end = _average_xy(end, ("left_hip", "right_hip"))
    knee_start = _average_xy(start, ("left_knee", "right_knee"))
    knee_end = _average_xy(end, ("left_knee", "right_knee"))
    scale_values = [scale for scale in (_body_scale(item) for item in rep_observations) if scale is not None]
    trajectory_scale = median(scale_values) if scale_values else None
    hip_horizontal_displacement = (
        (hip_end[0] - hip_start[0]) / trajectory_scale
        if hip_start is not None and hip_end is not None and trajectory_scale
        else None
    )
    hip_vertical_displacement = (
        (hip_end[1] - hip_start[1]) / trajectory_scale
        if hip_start is not None and hip_end is not None and trajectory_scale
        else None
    )
    knee_horizontal_displacement = (
        (knee_end[0] - knee_start[0]) / trajectory_scale
        if knee_start is not None and knee_end is not None and trajectory_scale
        else None
    )
    knee_vertical_displacement = (
        (knee_end[1] - knee_start[1]) / trajectory_scale
        if knee_start is not None and knee_end is not None and trajectory_scale
        else None
    )
    torso_start = torso_angle(start)
    torso_bottom = torso_angle(bottom)
    torso_end = torso_angle(end)
    torso_mid_ascent = torso_angle(mid_ascent)
    hip_bottom = _average_y(bottom, ("left_hip", "right_hip"))
    knee_bottom = _average_y(bottom, ("left_knee", "right_knee"))
    hip_knee_vertical_offset = (
        knee_bottom - hip_bottom
        if hip_bottom is not None and knee_bottom is not None
        else None
    )
    left_hip_travel = _travel(rep_observations, ("left_hip", "left_hip"))
    right_hip_travel = _travel(rep_observations, ("right_hip", "right_hip"))

    return RepMetrics(
        rep_number=rep_number,
        start_frame=start.frame_index,
        bottom_frame=bottom.frame_index,
        end_frame=end.frame_index,
        duration_seconds=(end.frame_index - start.frame_index) / fps,
        descent_duration_seconds=(bottom.frame_index - start.frame_index) / fps,
        ascent_duration_seconds=(end.frame_index - bottom.frame_index) / fps,
        depth_metric=hip_knee_vertical_offset,
        hip_knee_vertical_offset=hip_knee_vertical_offset,
        torso_angle_start=torso_start,
        torso_angle_bottom=torso_bottom,
        torso_angle_ascent=torso_angle(observations[min(bottom_index + 1, end_index)]),
        torso_angle_mid_ascent=torso_mid_ascent,
        torso_angle_end=torso_end,
        torso_angle_change=(
            torso_end - torso_bottom
            if torso_end is not None and torso_bottom is not None
            else None
        ),
        torso_angle_ascent_change=(
            torso_mid_ascent - torso_bottom
            if torso_mid_ascent is not None and torso_bottom is not None
            else None
        ),
        hip_angle_start=_average_joint_angle(start, "shoulder", "hip", "knee"),
        hip_angle_bottom=_average_joint_angle(bottom, "shoulder", "hip", "knee"),
        hip_angle_end=_average_joint_angle(end, "shoulder", "hip", "knee"),
        knee_angle_start=_average_joint_angle(start, "hip", "knee", "ankle"),
        knee_angle_bottom=_average_joint_angle(bottom, "hip", "knee", "ankle"),
        knee_angle_end=_average_joint_angle(end, "hip", "knee", "ankle"),
        torso_angle_max=max(torso_values) if torso_values else None,
        knee_travel=_travel(rep_observations, ("left_knee", "right_knee")),
        hip_travel=_travel(rep_observations, ("left_hip", "right_hip")),
        hip_horizontal_displacement=hip_horizontal_displacement,
        hip_vertical_displacement=hip_vertical_displacement,
        knee_horizontal_displacement=knee_horizontal_displacement,
        knee_vertical_displacement=knee_vertical_displacement,
        heel_position_change=_heel_change(start, end),
        left_right_difference=abs(left_hip_travel - right_hip_travel)
        if left_hip_travel is not None and right_hip_travel is not None
        else None,
        confidence=mean(
            value for value in (item.pose_confidence for item in rep_observations)
            if value is not None
        ) if any(item.pose_confidence is not None for item in rep_observations) else None,
        hip_trajectory=hip_trajectory,
        knee_trajectory=knee_trajectory,
        torso_angle_trajectory=torso_trajectory,
    )


def analyze_squat(
    observations: list[FrameObservation], fps: float
) -> SquatAnalysis:
    valid = [
        observation
        for observation in observations
        if _average_y(observation, ("left_hip", "right_hip")) is not None
        and _average_y(observation, ("left_knee", "right_knee")) is not None
    ]
    if len(valid) < 10:
        raise AnalysisError(
            "Video decoded successfully, but pose visibility was insufficient for reliable squat analysis."
        )

    hip_signal = [
        _average_y(observation, ("left_hip", "right_hip")) for observation in valid
    ]
    numeric_signal = [value for value in hip_signal if value is not None]
    movement_range = max(numeric_signal) - min(numeric_signal)
    if movement_range < 0.04:
        raise AnalysisError("Insufficient detectable hip movement for squat rep analysis.")

    window = min(5, len(numeric_signal))
    smoothed = [
        median(numeric_signal[max(0, index - window // 2) : index + window // 2 + 1])
        for index in range(len(numeric_signal))
    ]
    endpoint_window = max(3, len(smoothed) // 10)
    standing_level = median(
        smoothed[:endpoint_window] + smoothed[-endpoint_window:]
    )
    threshold = max(0.025, movement_range * 0.18)
    start_threshold = standing_level + threshold
    end_threshold = standing_level + threshold * 0.65
    standing_limit = start_threshold
    min_standing_frames = max(3, int(fps * 0.2))
    reps: list[tuple[int, int, int]] = []
    state = "standing"
    standing_run = 0
    start_index = 0
    bottom_index = 0
    for index, value in enumerate(smoothed):
        if state == "standing":
            if value >= start_threshold and standing_run >= min_standing_frames:
                state = "descending"
                start_index = max(0, index - 1)
                bottom_index = index
            elif value <= standing_limit:
                standing_run += 1
            else:
                standing_run = 0
            continue
        elif state == "descending":
            if value > smoothed[bottom_index]:
                bottom_index = index
            elif value < smoothed[bottom_index] - movement_range * 0.04:
                state = "ascending"
        elif state == "ascending" and value <= end_threshold:
            if index - start_index >= max(2, int(fps * 0.25)):
                reps.append((start_index, bottom_index, index))
            state = "standing"
            standing_run = 1

    if not reps:
        raise AnalysisError("No complete squat repetitions could be detected.")

    rep_metrics = [
        _rep_metrics(number, valid, start, bottom, end, fps)
        for number, (start, bottom, end) in enumerate(reps, start=1)
    ]
    valid_rep_metrics = valid_reps(rep_metrics)
    durations = [rep.duration_seconds for rep in valid_rep_metrics if rep.duration_seconds is not None]
    descents = [rep.descent_duration_seconds for rep in valid_rep_metrics if rep.descent_duration_seconds is not None]
    ascents = [rep.ascent_duration_seconds for rep in valid_rep_metrics if rep.ascent_duration_seconds is not None]
    torso_values = [torso_angle(observation) for observation in valid]
    torso_values = [value for value in torso_values if value is not None]
    depths = [rep.depth_metric for rep in valid_rep_metrics if rep.depth_metric is not None]
    knee_angles = [rep.knee_angle_bottom for rep in valid_rep_metrics if rep.knee_angle_bottom is not None]
    hip_angles = [rep.hip_angle_bottom for rep in valid_rep_metrics if rep.hip_angle_bottom is not None]
    confidences = [observation.pose_confidence for observation in valid if observation.pose_confidence is not None]
    bilateral_pairs = (
        ("left_shoulder", "right_shoulder"),
        ("left_hip", "right_hip"),
        ("left_knee", "right_knee"),
        ("left_ankle", "right_ankle"),
        ("left_heel", "right_heel"),
        ("left_foot_index", "right_foot_index"),
    )
    bilateral_visibility = [
        sum(
            _point(observation, left) is not None
            and _point(observation, right) is not None
            for left, right in bilateral_pairs
        ) / len(bilateral_pairs)
        for observation in valid
    ]
    pose_detection_percentage = len(valid) / len(observations)
    average_pose_confidence = mean(confidences) if confidences else None
    bilateral_landmark_percentage = mean(bilateral_visibility) if bilateral_visibility else None
    rep_detection_confidence = mean(
        rep.confidence for rep in valid_rep_metrics if rep.confidence is not None
    ) if any(rep.confidence is not None for rep in valid_rep_metrics) else None
    measurement_confidence = (
        average_pose_confidence
        * pose_detection_percentage
        * rep_detection_confidence
        * (bilateral_landmark_percentage or 0.0)
        * 0.9
        if average_pose_confidence is not None
        and rep_detection_confidence is not None
        and bilateral_landmark_percentage is not None
        else None
    )
    if (
        measurement_confidence is not None
        and pose_detection_percentage >= 0.8
        and measurement_confidence >= 0.65
    ):
        quality_status = "RELIABLE"
    elif (
        measurement_confidence is not None
        and pose_detection_percentage >= 0.55
        and measurement_confidence >= 0.4
    ):
        quality_status = "LIMITED"
    else:
        quality_status = "INSUFFICIENT"
    trajectory_step = max(1, len(valid) // 300)
    hip_trajectory = [
        {"timestamp_seconds": observation.timestamp_seconds, "hip_y": hip_y}
        for observation, hip_y in (
            (observation, _average_y(observation, ("left_hip", "right_hip")))
            for observation in valid[::trajectory_step]
        )
        if hip_y is not None
    ]
    torso_angle_trajectory = [
        {"timestamp_seconds": observation.timestamp_seconds, "torso_angle": angle}
        for observation, angle in (
            (observation, torso_angle(observation))
            for observation in valid[::trajectory_step]
        )
        if angle is not None
    ]
    camera_view = classify_camera_view(observations)
    return SquatAnalysis(
        reps=rep_metrics,
        average_rep_duration=mean(durations) if durations else None,
        average_descent_duration=mean(descents) if descents else None,
        average_ascent_duration=mean(ascents) if ascents else None,
        rep_consistency=(1 - pstdev(durations) / mean(durations))
        if len(durations) > 1 and mean(durations) > 0
        else None,
        average_torso_angle=mean(torso_values) if torso_values else None,
        maximum_torso_angle=max(torso_values) if torso_values else None,
        average_depth_metric=mean(depths) if depths else None,
        average_knee_angle_bottom=mean(knee_angles) if knee_angles else None,
        average_hip_angle_bottom=mean(hip_angles) if hip_angles else None,
        confidence_score=measurement_confidence,
        processed_frame_count=len(observations),
        valid_pose_frame_count=len(valid),
        pose_detection_percentage=pose_detection_percentage,
        average_pose_confidence=average_pose_confidence,
        bilateral_landmark_percentage=bilateral_landmark_percentage,
        rep_detection_confidence=rep_detection_confidence,
        measurement_confidence=measurement_confidence,
        quality_status=quality_status,
        processing_time_seconds=0.0,
        hip_trajectory=hip_trajectory,
        torso_angle_trajectory=torso_angle_trajectory,
        view_type=camera_view.view,
        view_confidence=camera_view.confidence,
        view_evidence=camera_view.evidence,
    )
