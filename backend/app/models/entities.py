from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class Athlete(Base):
    __tablename__ = "athletes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    experience_level: Mapped[str] = mapped_column(String(80), nullable=False)
    bodyweight: Mapped[float] = mapped_column(Float, nullable=False)
    weight_class: Mapped[str] = mapped_column(String(40), nullable=False)
    units: Mapped[str] = mapped_column(String(10), nullable=False, default="kg")
    primary_goal: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    secondary_goal: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    target_lift: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    target_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    competition_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    target_weight_class: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    check_ins: Mapped[list["RecoveryCheckIn"]] = relationship(
        back_populates="athlete", cascade="all, delete-orphan"
    )


class RecoveryCheckIn(Base):
    __tablename__ = "recovery_check_ins"
    __table_args__ = (
        UniqueConstraint("athlete_id", "check_in_date", name="uq_recovery_checkin_athlete_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    athlete_id: Mapped[int] = mapped_column(ForeignKey("athletes.id"), nullable=False)
    check_in_date: Mapped[date] = mapped_column(Date, nullable=False)
    sleep_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sleep_quality: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sleep_consistency: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    readiness: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    soreness: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    energy: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    motivation: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    stress: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    training_readiness: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pain_present: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pain_location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    pain_severity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pain_exercise: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    pain_trend: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    pain_affects_training: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    athlete: Mapped["Athlete"] = relationship(back_populates="check_ins")


class CoachConversation(Base):
    __tablename__ = "coach_conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    athlete_id: Mapped[int] = mapped_column(ForeignKey("athletes.id"), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    messages: Mapped[list["CoachMessage"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    decisions: Mapped[list["CoachDecision"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class CoachMessage(Base):
    __tablename__ = "coach_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("coach_conversations.id"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    structured_response_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    conversation: Mapped["CoachConversation"] = relationship(back_populates="messages")


class CoachDecision(Base):
    __tablename__ = "coach_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("coach_conversations.id"), nullable=False
    )
    message_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("coach_messages.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PROPOSED")
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False)
    recommendation_json: Mapped[str] = mapped_column(Text, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(20), nullable=False)
    validation_errors_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    conversation: Mapped["CoachConversation"] = relationship(back_populates="decisions")


class CoachingKnowledgeItem(Base):
    __tablename__ = "coaching_knowledge_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[str] = mapped_column(String(80), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    knowledge_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    version: Mapped[str] = mapped_column(String(80), nullable=False)


class TrainingBlock(Base):
    __tablename__ = "training_blocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phase: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    week_number: Mapped[int] = mapped_column(Integer, nullable=False)
    total_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="active")

    sessions: Mapped[list["TrainingSession"]] = relationship(back_populates="training_block")


class TrainingSession(Base):
    __tablename__ = "training_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    training_block_id: Mapped[int] = mapped_column(ForeignKey("training_blocks.id"), nullable=False)
    week_number: Mapped[int] = mapped_column(Integer, nullable=False)
    day: Mapped[str] = mapped_column(String(20), nullable=False)
    session_type: Mapped[str] = mapped_column(String(80), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="completed")

    training_block: Mapped["TrainingBlock"] = relationship(back_populates="sessions")
    sets: Mapped[list["Set"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class Exercise(Base):
    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    lift_type: Mapped[str] = mapped_column(String(30), nullable=False)

    sets: Mapped[list["Set"]] = relationship(back_populates="exercise")


class Set(Base):
    __tablename__ = "sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("training_sessions.id"), nullable=False)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"), nullable=False)
    set_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_prescription: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    planned_weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    planned_reps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    target_rpe_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_rpe_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_reps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    actual_rpe_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    actual_rpe_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="planned")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    session: Mapped["TrainingSession"] = relationship(back_populates="sets")
    exercise: Mapped["Exercise"] = relationship(back_populates="sets")


class VideoAttachment(Base):
    __tablename__ = "video_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("training_sessions.id"), nullable=True
    )
    set_id: Mapped[Optional[int]] = mapped_column(ForeignKey("sets.id"), nullable=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    processed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    stored_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lift_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    uploaded_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="UPLOADED"
    )

    session: Mapped[Optional["TrainingSession"]] = relationship()
    set: Mapped[Optional["Set"]] = relationship()
    analysis_result: Mapped[Optional["AnalysisResult"]] = relationship(
        back_populates="video", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def training_session_id(self) -> Optional[int]:
        return self.session_id


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    video_id: Mapped[int] = mapped_column(
        ForeignKey("video_attachments.id"), nullable=False, unique=True
    )
    analysis_status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    analyzed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    analyzer_version: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    view_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    view_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    view_evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    video_width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_fps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    video_frame_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    video_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    video_codec: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    total_reps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    average_rep_duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_descent_duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_ascent_duration: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rep_consistency: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_torso_angle: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    maximum_torso_angle: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_depth_metric: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_knee_angle_bottom: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_hip_angle_bottom: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_hip_knee_vertical_offset: Mapped[Optional[float]] = mapped_column(
        Float, nullable=True
    )
    processed_frame_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    valid_pose_frame_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    pose_detection_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    average_pose_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bilateral_landmark_percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    processing_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rep_detection_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    measurement_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    hip_trajectory_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    torso_angle_trajectory_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    video: Mapped["VideoAttachment"] = relationship(back_populates="analysis_result")
    frames: Mapped[list["AnalysisFrame"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    reps: Mapped[list["RepAnalysis"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    observations: Mapped[list["Observation"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    rpe_estimations: Mapped[list["RPEEstimation"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    personal_interpretations: Mapped[list["PersonalInterpretation"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    within_video_comparisons: Mapped[list["WithinVideoComparison"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    coaching_recommendations: Mapped[list["CoachingRecommendation"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )
    user_confirmed_observations: Mapped[list["UserConfirmedObservation"]] = relationship(
        back_populates="analysis_result", cascade="all, delete-orphan"
    )


class AnalysisFrame(Base):
    __tablename__ = "analysis_frames"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    frame_index: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    landmarks_json: Mapped[str] = mapped_column(Text, nullable=False)
    pose_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    analysis_result: Mapped["AnalysisResult"] = relationship(back_populates="frames")


class RepAnalysis(Base):
    __tablename__ = "rep_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    rep_number: Mapped[int] = mapped_column(Integer, nullable=False)
    start_frame: Mapped[int] = mapped_column(Integer, nullable=False)
    bottom_frame: Mapped[int] = mapped_column(Integer, nullable=False)
    end_frame: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    descent_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ascent_duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    depth_metric: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_start: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_bottom: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_ascent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_mid_ascent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_end: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_change: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_ascent_change: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_angle_start: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_angle_bottom: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_angle_end: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knee_angle_start: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knee_angle_bottom: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knee_angle_end: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    torso_angle_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knee_travel: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_travel: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_horizontal_displacement: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_vertical_displacement: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knee_horizontal_displacement: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    knee_vertical_displacement: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    heel_position_change: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    left_right_difference: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_knee_vertical_offset: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hip_trajectory_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    knee_trajectory_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    torso_angle_trajectory_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    analysis_result: Mapped["AnalysisResult"] = relationship(back_populates="reps")


class Observation(Base):
    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    rep_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    metric: Mapped[str] = mapped_column(String(80), nullable=False)
    observation_type: Mapped[str] = mapped_column(String(40), nullable=False)
    observed_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    baseline_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    deviation: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    deviation_unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    observation_version: Mapped[str] = mapped_column(String(20), nullable=False, default="v3.1")
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    analysis_result: Mapped["AnalysisResult"] = relationship(back_populates="observations")


class WithinVideoComparison(Base):
    __tablename__ = "within_video_comparisons"
    __table_args__ = (
        UniqueConstraint(
            "analysis_result_id", "comparison_version", "rep_a", "rep_b", "metric",
            name="uq_within_video_comparison",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    rep_a: Mapped[int] = mapped_column(Integer, nullable=False)
    rep_b: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    metric: Mapped[str] = mapped_column(String(80), nullable=False)
    value_a: Mapped[float] = mapped_column(Float, nullable=False)
    value_b: Mapped[float] = mapped_column(Float, nullable=False)
    difference: Mapped[float] = mapped_column(Float, nullable=False)
    difference_unit: Mapped[str] = mapped_column(String(20), nullable=False)
    relative_difference: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    severity: Mapped[str] = mapped_column(String(30), nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    comparison_type: Mapped[str] = mapped_column(String(40), nullable=False)
    comparison_version: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    analysis_result: Mapped["AnalysisResult"] = relationship(
        back_populates="within_video_comparisons"
    )


class UserConfirmedObservation(Base):
    __tablename__ = "user_confirmed_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    rep_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)

    analysis_result: Mapped["AnalysisResult"] = relationship(
        back_populates="user_confirmed_observations"
    )


class CoachingRecommendation(Base):
    __tablename__ = "coaching_recommendations"
    __table_args__ = (
        UniqueConstraint(
            "analysis_result_id", "intervention_version", "category",
            name="uq_coaching_recommendation_version_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    observation_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(30), nullable=False)
    pattern: Mapped[str] = mapped_column(String(80), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    cv_evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    combined_interpretation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cue: Mapped[str] = mapped_column(Text, nullable=False)
    drill: Mapped[str] = mapped_column(Text, nullable=False)
    accessory: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dosage: Mapped[str] = mapped_column(Text, nullable=False)
    reassessment_metric: Mapped[str] = mapped_column(Text, nullable=False)
    limitation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="NOT_TESTED")
    intervention_version: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    analysis_result: Mapped["AnalysisResult"] = relationship(
        back_populates="coaching_recommendations"
    )


class ProfessionalCoachingRecommendation(Base):
    __tablename__ = "professional_coaching_recommendations"
    __table_args__ = (
        UniqueConstraint(
            "analysis_result_id", "coaching_version", "technique_issue",
            name="uq_professional_coaching_analysis_version_issue",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(ForeignKey("analysis_results.id"), nullable=False)
    coaching_version: Mapped[str] = mapped_column(String(80), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    technique_issue: Mapped[str] = mapped_column(String(80), nullable=False)
    technical_finding: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    coach_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    overall_status: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    key_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    why_it_matters: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)
    measurement_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    exercise: Mapped[str] = mapped_column(String(120), nullable=False)
    why_this_intervention: Mapped[str] = mapped_column(Text, nullable=False)
    primary_correction: Mapped[str] = mapped_column(Text, nullable=False)
    sets: Mapped[int] = mapped_column(Integer, nullable=False)
    reps: Mapped[int] = mapped_column(Integer, nullable=False)
    load_percentage_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    load_percentage_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    load_reference: Mapped[str] = mapped_column(String(40), nullable=False)
    reference_load_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prescribed_load_min_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prescribed_load_max_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_rpe_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_rpe_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tempo: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rest_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    frequency: Mapped[str] = mapped_column(Text, nullable=False)
    duration_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    placement: Mapped[str] = mapped_column(Text, nullable=False)
    progression_rule: Mapped[str] = mapped_column(Text, nullable=False)
    regression_rule: Mapped[str] = mapped_column(Text, nullable=False)
    reassessment_metric: Mapped[str] = mapped_column(Text, nullable=False)
    reassessment_target: Mapped[str] = mapped_column(Text, nullable=False)
    limitation: Mapped[str] = mapped_column(Text, nullable=False)
    data_flags: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="NOT_REASSESSED")
    reassessment_video_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    before_metric: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    after_metric: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    metric_change: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    effectiveness: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)


class RPEEstimation(Base):
    __tablename__ = "rpe_estimations"
    __table_args__ = (
        UniqueConstraint("analysis_result_id", "estimator_version", name="uq_rpe_analysis_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    estimator_version: Mapped[str] = mapped_column(String(80), nullable=False)
    estimated_rpe_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    estimated_rpe_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)
    estimation_method: Mapped[str] = mapped_column(String(100), nullable=False)
    evidence_available: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evidence_limitations: Mapped[str] = mapped_column(Text, nullable=False)
    degradation: Mapped[str] = mapped_column(String(20), nullable=False)
    degradation_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    comparison_state: Mapped[str] = mapped_column(String(40), nullable=False)
    comparison_observation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    analysis_result: Mapped["AnalysisResult"] = relationship(back_populates="rpe_estimations")


class PersonalInterpretation(Base):
    __tablename__ = "personal_interpretations"
    __table_args__ = (
        UniqueConstraint(
            "analysis_result_id",
            "interpretation_version",
            "category",
            "interpretation_type",
            name="uq_personal_interpretation_version_category",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    analysis_result_id: Mapped[int] = mapped_column(
        ForeignKey("analysis_results.id"), nullable=False
    )
    observation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("observations.id"), nullable=True
    )
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    interpretation_type: Mapped[str] = mapped_column(String(50), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    baseline_comparison: Mapped[str] = mapped_column(Text, nullable=False)
    training_context: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    interpretation_version: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(nullable=False)
    updated_at: Mapped[datetime] = mapped_column(nullable=False)

    analysis_result: Mapped["AnalysisResult"] = relationship(
        back_populates="personal_interpretations"
    )
