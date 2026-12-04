from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class AthleteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    experience_level: str
    bodyweight: float
    weight_class: str
    units: str
    primary_goal: Optional[str]
    secondary_goal: Optional[str]
    target_lift: Optional[str]
    target_value: Optional[float]
    target_date: Optional[date]
    competition_date: Optional[date]
    target_weight_class: Optional[str]


class RecoveryCheckInCreate(BaseModel):
    check_in_date: date
    sleep_hours: Optional[float] = Field(default=None, ge=0, le=24)
    sleep_quality: Optional[int] = Field(default=None, ge=1, le=10)
    sleep_consistency: Optional[int] = Field(default=None, ge=1, le=10)
    readiness: Optional[int] = Field(default=None, ge=1, le=10)
    soreness: Optional[int] = Field(default=None, ge=1, le=10)
    energy: Optional[int] = Field(default=None, ge=1, le=10)
    motivation: Optional[int] = Field(default=None, ge=1, le=10)
    stress: Optional[int] = Field(default=None, ge=1, le=10)
    training_readiness: Optional[int] = Field(default=None, ge=1, le=10)
    pain_present: bool = False
    pain_location: Optional[str] = None
    pain_severity: Optional[int] = Field(default=None, ge=0, le=10)
    pain_exercise: Optional[str] = None
    pain_trend: Optional[str] = None
    pain_affects_training: Optional[bool] = None
    notes: Optional[str] = None


class RecoveryCheckInRead(RecoveryCheckInCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    athlete_id: int
    created_at: datetime
    updated_at: datetime


class TrainingBlockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phase: Optional[int]
    week_number: int
    total_weeks: int
    start_date: Optional[date]
    end_date: Optional[date]
    status: str


class ExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    lift_type: str


class SetCreate(BaseModel):
    exercise_id: int
    set_number: int = Field(ge=1)
    source_prescription: Optional[str] = None
    planned_weight_kg: Optional[float] = Field(default=None, ge=0)
    planned_reps: Optional[int] = Field(default=None, ge=1)
    target_rpe_min: Optional[float] = Field(default=None, ge=1, le=10)
    target_rpe_max: Optional[float] = Field(default=None, ge=1, le=10)
    actual_weight_kg: Optional[float] = Field(default=None, ge=0)
    actual_reps: Optional[int] = Field(default=None, ge=1)
    actual_rpe_min: Optional[float] = Field(default=None, ge=1, le=10)
    actual_rpe_max: Optional[float] = Field(default=None, ge=1, le=10)
    status: str = "planned"
    notes: Optional[str] = None


class SetUpdate(BaseModel):
    exercise_id: Optional[int] = None
    set_number: Optional[int] = Field(default=None, ge=1)
    source_prescription: Optional[str] = None
    planned_weight_kg: Optional[float] = Field(default=None, ge=0)
    planned_reps: Optional[int] = Field(default=None, ge=1)
    target_rpe_min: Optional[float] = Field(default=None, ge=1, le=10)
    target_rpe_max: Optional[float] = Field(default=None, ge=1, le=10)
    actual_weight_kg: Optional[float] = Field(default=None, ge=0)
    actual_reps: Optional[int] = Field(default=None, ge=1)
    actual_rpe_min: Optional[float] = Field(default=None, ge=1, le=10)
    actual_rpe_max: Optional[float] = Field(default=None, ge=1, le=10)
    status: Optional[str] = None
    notes: Optional[str] = None


class SetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    exercise_id: int
    set_number: int
    source_prescription: Optional[str]
    planned_weight_kg: Optional[float]
    planned_reps: Optional[int]
    target_rpe_min: Optional[float]
    target_rpe_max: Optional[float]
    actual_weight_kg: Optional[float]
    actual_reps: Optional[int]
    actual_rpe_min: Optional[float]
    actual_rpe_max: Optional[float]
    status: str
    notes: Optional[str]
    exercise: ExerciseRead


class SessionCreate(BaseModel):
    date: Optional[date] = None
    training_block_id: int
    week_number: int = Field(ge=1)
    day: str
    session_type: str
    notes: Optional[str] = None
    status: str = "planned"
    sets: list[SetCreate] = Field(default_factory=list)


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date: Optional[date]
    training_block_id: int
    week_number: int
    day: str
    session_type: str
    notes: Optional[str]
    status: str
    training_block: TrainingBlockRead
    sets: list[SetRead]


class AnalysisResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    video_id: int
    analysis_status: str
    analyzed_at: Optional[datetime]
    analyzer_version: Optional[str]
    error_message: Optional[str]
    view_type: Optional[str]
    view_confidence: Optional[float]
    view_evidence: Optional[str]
    video_width: Optional[int]
    video_height: Optional[int]
    video_fps: Optional[float]
    video_frame_count: Optional[int]
    video_duration_seconds: Optional[float]
    video_codec: Optional[str]
    total_reps: Optional[int]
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
    average_hip_knee_vertical_offset: Optional[float]
    processed_frame_count: Optional[int]
    valid_pose_frame_count: Optional[int]
    pose_detection_percentage: Optional[float]
    average_pose_confidence: Optional[float]
    bilateral_landmark_percentage: Optional[float]
    processing_time_seconds: Optional[float]
    rep_detection_confidence: Optional[float]
    measurement_confidence: Optional[float]
    quality_status: Optional[str]
    hip_trajectory_json: Optional[str]
    torso_angle_trajectory_json: Optional[str]
    frames: list["AnalysisFrameRead"] = Field(default_factory=list)
    reps: list["RepAnalysisRead"] = Field(default_factory=list)


class ObservationRead(BaseModel):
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
    observation_version: str


class AnalysisFrameRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    frame_index: int
    timestamp_seconds: float
    landmarks_json: str
    pose_confidence: Optional[float]


class RepAnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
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
    hip_trajectory_json: Optional[str]
    knee_trajectory_json: Optional[str]
    torso_angle_trajectory_json: Optional[str]


class BaselineMetricRead(BaseModel):
    key: str
    label: str
    median: Optional[float]
    mad: Optional[float]
    sample_count: int
    robust_lower: Optional[float]
    robust_upper: Optional[float]


class BaselineVideoContextRead(BaseModel):
    video_id: int
    session_id: Optional[int]
    set_id: Optional[int]
    exercise: Optional[str]
    load_kg: Optional[float]
    planned_reps: Optional[int]
    actual_reps: Optional[int]
    target_rpe: Optional[float]
    actual_rpe: Optional[float]
    week_number: Optional[int]
    phase: Optional[int]
    date: Optional[str]


class BaselineExcludedVideoRead(BaseModel):
    video_id: int
    reason: str


class BaselineDeviationRead(BaseModel):
    key: str
    label: str
    current: Optional[float]
    baseline: Optional[float]
    difference: Optional[float]


class BaselineTrendRead(BaseModel):
    key: str
    label: str
    direction: str
    change: float
    sample_count: int


class BaselineRead(BaseModel):
    video_id: int
    state: str
    strength: Optional[str]
    videos_included: int
    valid_reps_included: int
    metrics: list[BaselineMetricRead]
    current: dict[str, Optional[float]]
    deviations: list[BaselineDeviationRead]
    included_videos: list[BaselineVideoContextRead]
    excluded_videos: list[BaselineExcludedVideoRead]
    trends: list[BaselineTrendRead]


class VideoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_filename: Optional[str]
    stored_filename: Optional[str]
    file_path: str
    mime_type: Optional[str]
    file_size_bytes: Optional[int]
    duration_seconds: Optional[float]
    lift_type: Optional[str]
    training_session_id: Optional[int]
    set_id: Optional[int]
    uploaded_at: Optional[datetime]
    processing_status: str
    analysis_result: Optional[AnalysisResultRead]


class TrainingContextUpdate(BaseModel):
    session_id: Optional[int] = None
    set_id: Optional[int] = None
