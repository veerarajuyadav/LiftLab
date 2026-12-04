from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Landmark:
    x: float
    y: float
    z: float
    visibility: float


@dataclass(frozen=True)
class FrameObservation:
    frame_index: int
    timestamp_seconds: float
    landmarks: dict[str, Landmark]
    pose_confidence: Optional[float]


@dataclass(frozen=True)
class VideoMetadata:
    width: int
    height: int
    fps: float
    frame_count: int
    duration_seconds: float
    codec: Optional[str]


@dataclass(frozen=True)
class RepMetrics:
    rep_number: int
    start_frame: int
    bottom_frame: int
    end_frame: int
    duration_seconds: Optional[float]
    descent_duration_seconds: Optional[float]
    ascent_duration_seconds: Optional[float]
    depth_metric: Optional[float]
    hip_knee_vertical_offset: Optional[float]
    torso_angle_start: Optional[float]
    torso_angle_bottom: Optional[float]
    torso_angle_ascent: Optional[float]
    torso_angle_mid_ascent: Optional[float]
    torso_angle_end: Optional[float]
    torso_angle_change: Optional[float]
    torso_angle_ascent_change: Optional[float]
    hip_angle_start: Optional[float]
    hip_angle_bottom: Optional[float]
    hip_angle_end: Optional[float]
    knee_angle_start: Optional[float]
    knee_angle_bottom: Optional[float]
    knee_angle_end: Optional[float]
    torso_angle_max: Optional[float]
    knee_travel: Optional[float]
    hip_travel: Optional[float]
    hip_horizontal_displacement: Optional[float]
    hip_vertical_displacement: Optional[float]
    knee_horizontal_displacement: Optional[float]
    knee_vertical_displacement: Optional[float]
    heel_position_change: Optional[float]
    left_right_difference: Optional[float]
    confidence: Optional[float]
    hip_trajectory: list[dict[str, float]]
    knee_trajectory: list[dict[str, float]]
    torso_angle_trajectory: list[dict[str, float]]


@dataclass(frozen=True)
class SquatAnalysis:
    reps: list[RepMetrics]
    average_rep_duration: Optional[float]
    average_descent_duration: Optional[float]
    average_ascent_duration: Optional[float]
    rep_consistency: Optional[float]
    average_torso_angle: Optional[float]
    maximum_torso_angle: Optional[float]
    average_depth_metric: Optional[float]
    average_knee_angle_bottom: Optional[float]
    average_hip_angle_bottom: Optional[float]
    confidence_score: Optional[float]
    processed_frame_count: int
    valid_pose_frame_count: int
    pose_detection_percentage: float
    average_pose_confidence: Optional[float]
    bilateral_landmark_percentage: Optional[float]
    rep_detection_confidence: Optional[float]
    measurement_confidence: Optional[float]
    quality_status: str
    processing_time_seconds: float
    hip_trajectory: list[dict[str, float]]
    torso_angle_trajectory: list[dict[str, float]]
    view_type: str = "UNKNOWN"
    view_confidence: Optional[float] = None
    view_evidence: str = "Camera-view evidence unavailable."
