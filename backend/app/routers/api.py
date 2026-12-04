from datetime import date, datetime, timezone
import json
import logging
import time
from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi import File, Form, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..models import (
    AnalysisResult,
    AnalysisFrame,
    Athlete,
    RecoveryCheckIn,
    Exercise,
    Set,
    TrainingBlock,
    TrainingSession,
    VideoAttachment,
    RepAnalysis,
    RPEEstimation,
    PersonalInterpretation,
    WithinVideoComparison,
    UserConfirmedObservation,
    CoachingRecommendation,
    ProfessionalCoachingRecommendation,
    CoachConversation,
    CoachMessage,
    CoachDecision,
)
from ..schemas import (
    VideoRead,
    AthleteRead,
    ExerciseRead,
    SetCreate,
    SetRead,
    SetUpdate,
    SessionCreate,
    SessionRead,
    TrainingContextUpdate,
    TrainingBlockRead,
    RecoveryCheckInCreate,
    RecoveryCheckInRead,
)
from ..analysis.errors import AnalysisError
from ..analysis.baseline import (
    BaselineRepSample,
    BaselineVideoSample,
    calculate_baseline,
    current_metrics,
    deviations,
    historical_candidates,
    trend_observations,
)
from ..analysis.squat_analyzer import analyze_squat_video, landmarks_json
from ..analysis.observations import OBSERVATION_VERSION, generate_observations
from ..analysis.rpe import (
    RPE_ESTIMATION_VERSION,
    aggregate_historical_rpe,
    analyzer_for,
    parse_rpe_range,
)
from ..analysis.rep_quality import valid_reps
from ..analysis.within_video import (
    WITHIN_VIDEO_VERSION,
    generate_within_video_comparisons,
)
from ..analysis.coaching import COACHING_VERSION, generate_coaching
from ..analysis.professional_coaching import (
    PROFESSIONAL_COACHING_VERSION,
    generate_professional_coaching,
)
from ..schemas.coaching import UserConfirmedObservationCreate
from ..analysis.interpretation import (
    INTERPRETATION_VERSION,
    generate_interpretation,
    serialize_list,
)
from ..analysis.athlete_state import build_athlete_state, build_coach_context, summarize_recovery
from ..schemas import BaselineRead
from ..schemas.coach import CoachConversationCreate, CoachMessageCreate, CoachDecisionStatusUpdate
from ..ai.prompt import AI_COACH_VERSION
from ..ai.provider import configured_provider
from ..ai.service import AICoachService

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)
VIDEO_UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads" / "videos"
ALLOWED_VIDEO_TYPES = {"video/mp4": ".mp4", "video/quicktime": ".mov"}
MAX_VIDEO_SIZE_BYTES = 500 * 1024 * 1024


@router.get("/athlete", response_model=AthleteRead)
def get_athlete(db: Session = Depends(get_db)) -> Athlete:
    athlete = db.scalar(select(Athlete).order_by(Athlete.id).limit(1))
    if athlete is None:
        raise HTTPException(status_code=404, detail="No athlete profile has been seeded.")
    return athlete


def _athlete_or_404(athlete_id: int, db: Session) -> Athlete:
    athlete = db.get(Athlete, athlete_id)
    if athlete is None:
        raise HTTPException(status_code=404, detail="Athlete not found.")
    return athlete


def _state_inputs(athlete_id: int, db: Session) -> tuple[Athlete, list[TrainingSession], list[RecoveryCheckIn], list[VideoAttachment]]:
    athlete = _athlete_or_404(athlete_id, db)
    sessions = list(db.scalars(
        session_query().where(TrainingSession.status != "missed")
    ).unique().all())
    check_ins = list(db.scalars(
        select(RecoveryCheckIn)
        .where(RecoveryCheckIn.athlete_id == athlete_id)
        .order_by(RecoveryCheckIn.check_in_date.asc())
    ).all())
    videos = list(db.scalars(
        select(VideoAttachment)
        .options(
            selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.observations)
        )
        .order_by(VideoAttachment.uploaded_at.desc())
    ).all())
    return athlete, sessions, check_ins, videos


@router.post(
    "/athletes/{athlete_id}/check-ins",
    response_model=RecoveryCheckInRead,
    status_code=status.HTTP_201_CREATED,
)
def create_recovery_check_in(
    athlete_id: int,
    payload: RecoveryCheckInCreate,
    db: Session = Depends(get_db),
) -> RecoveryCheckIn:
    _athlete_or_404(athlete_id, db)
    existing = db.scalar(
        select(RecoveryCheckIn).where(
            RecoveryCheckIn.athlete_id == athlete_id,
            RecoveryCheckIn.check_in_date == payload.check_in_date,
        )
    )
    values = payload.model_dump()
    now = datetime.now(timezone.utc)
    if existing is None:
        existing = RecoveryCheckIn(
            athlete_id=athlete_id,
            created_at=now,
            updated_at=now,
            **values,
        )
        db.add(existing)
    else:
        for field, value in values.items():
            setattr(existing, field, value)
        existing.updated_at = now
    db.commit()
    db.refresh(existing)
    return existing


@router.get(
    "/athletes/{athlete_id}/check-ins",
    response_model=list[RecoveryCheckInRead],
)
def get_recovery_check_ins(
    athlete_id: int,
    limit: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
) -> list[RecoveryCheckIn]:
    _athlete_or_404(athlete_id, db)
    return list(db.scalars(
        select(RecoveryCheckIn)
        .where(RecoveryCheckIn.athlete_id == athlete_id)
        .order_by(RecoveryCheckIn.check_in_date.desc())
        .limit(limit)
    ).all())


@router.get("/athletes/{athlete_id}/check-ins/latest")
def get_latest_recovery_check_in(
    athlete_id: int,
    db: Session = Depends(get_db),
) -> RecoveryCheckInRead | None:
    _athlete_or_404(athlete_id, db)
    return db.scalar(
        select(RecoveryCheckIn)
        .where(RecoveryCheckIn.athlete_id == athlete_id)
        .order_by(RecoveryCheckIn.check_in_date.desc())
        .limit(1)
    )


@router.get("/athletes/{athlete_id}/recovery-summary")
def get_recovery_summary(athlete_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    _athlete_or_404(athlete_id, db)
    check_ins = list(db.scalars(
        select(RecoveryCheckIn)
        .where(RecoveryCheckIn.athlete_id == athlete_id)
        .order_by(RecoveryCheckIn.check_in_date.asc())
    ).all())
    return {"athlete_id": athlete_id, **summarize_recovery(check_ins)}


@router.get("/athletes/{athlete_id}/state")
def get_athlete_state(athlete_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    athlete, sessions, check_ins, videos = _state_inputs(athlete_id, db)
    return build_athlete_state(athlete, sessions, check_ins, videos)


@router.get("/athletes/{athlete_id}/coach-context")
def get_coach_context(athlete_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    athlete, sessions, check_ins, videos = _state_inputs(athlete_id, db)
    state = build_athlete_state(athlete, sessions, check_ins, videos)
    return build_coach_context(state)


@router.post(
    "/athletes/{athlete_id}/coach/conversations",
    status_code=status.HTTP_201_CREATED,
)
def create_coach_conversation(
    athlete_id: int,
    payload: CoachConversationCreate,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _athlete_or_404(athlete_id, db)
    now = datetime.now(timezone.utc)
    conversation = CoachConversation(
        athlete_id=athlete_id,
        title=payload.title,
        created_at=now,
        updated_at=now,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return {
        "id": conversation.id,
        "athlete_id": athlete_id,
        "title": conversation.title,
        "status": conversation.status,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
    }


@router.get("/athletes/{athlete_id}/coach/conversations")
def get_coach_conversations(
    athlete_id: int,
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    _athlete_or_404(athlete_id, db)
    conversations = db.scalars(
        select(CoachConversation)
        .where(CoachConversation.athlete_id == athlete_id)
        .order_by(CoachConversation.updated_at.desc())
    ).all()
    return [
        {
            "id": item.id,
            "athlete_id": item.athlete_id,
            "title": item.title,
            "status": item.status,
            "created_at": item.created_at.isoformat(),
            "updated_at": item.updated_at.isoformat(),
        }
        for item in conversations
    ]


@router.get("/athletes/{athlete_id}/coach/conversations/{conversation_id}")
def get_coach_conversation(
    athlete_id: int,
    conversation_id: int,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _athlete_or_404(athlete_id, db)
    conversation = db.scalar(
        select(CoachConversation)
        .options(selectinload(CoachConversation.messages), selectinload(CoachConversation.decisions))
        .where(
            CoachConversation.id == conversation_id,
            CoachConversation.athlete_id == athlete_id,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Coach conversation not found.")
    return {
        "id": conversation.id,
        "athlete_id": athlete_id,
        "title": conversation.title,
        "status": conversation.status,
        "messages": [
            {
                "id": item.id,
                "role": item.role,
                "content": item.content,
                "structured_response": json.loads(item.structured_response_json)
                if item.structured_response_json else None,
                "provider": item.provider,
                "model": item.model,
                "created_at": item.created_at.isoformat(),
            }
            for item in sorted(conversation.messages, key=lambda message: message.created_at)
        ],
        "decisions": [
            {
                "id": item.id,
                "status": item.status,
                "decision": item.decision,
                "reason": item.reason,
                "evidence": json.loads(item.evidence_json),
                "recommendation": json.loads(item.recommendation_json),
                "validation_status": item.validation_status,
                "validation_errors": json.loads(item.validation_errors_json),
                "created_at": item.created_at.isoformat(),
            }
            for item in conversation.decisions
        ],
    }


@router.post("/athletes/{athlete_id}/coach/messages")
def send_coach_message(
    athlete_id: int,
    payload: CoachMessageCreate,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _athlete_or_404(athlete_id, db)
    conversation = (
        db.get(CoachConversation, payload.conversation_id)
        if payload.conversation_id is not None else None
    )
    if conversation is not None and conversation.athlete_id != athlete_id:
        raise HTTPException(status_code=403, detail="Conversation does not belong to this athlete.")
    now = datetime.now(timezone.utc)
    if conversation is None:
        conversation = CoachConversation(
            athlete_id=athlete_id,
            title=payload.content[:80],
            created_at=now,
            updated_at=now,
        )
        db.add(conversation)
        db.flush()
    conversation_history = [
        {"role": item.role, "content": item.content}
        for item in sorted(conversation.messages, key=lambda message: message.created_at)
        if item.role in {"user", "assistant"}
    ]
    user_message = CoachMessage(
        conversation_id=conversation.id,
        role="user",
        content=payload.content,
        created_at=now,
    )
    db.add(user_message)
    db.flush()
    result = AICoachService(configured_provider()).respond(
        athlete_id,
        payload.content,
        db,
        conversation_history=conversation_history,
    )
    assistant_content = result.get("message") or (
        result.get("response", {}).get("summary", "Structured coach response")
        if isinstance(result.get("response"), dict) else "Coach response unavailable."
    )
    assistant = CoachMessage(
        conversation_id=conversation.id,
        role="assistant",
        content=str(assistant_content),
        structured_response_json=json.dumps(result),
        provider=result.get("provider"),
        model=result.get("model"),
        created_at=datetime.now(timezone.utc),
    )
    db.add(assistant)
    db.flush()
    response_payload = result.get("response")
    validation = result.get("validation", {})
    if isinstance(response_payload, dict) and response_payload.get("recommendation") is not None:
        decision = CoachDecision(
            conversation_id=conversation.id,
            message_id=assistant.id,
            status="PROPOSED" if result.get("status") == "PROPOSED" else "REJECTED",
            decision=response_payload["recommendation"].get("action", "Proposed training change"),
            reason=response_payload.get("why", ""),
            evidence_json=json.dumps(response_payload.get("evidence", [])),
            recommendation_json=json.dumps(response_payload["recommendation"]),
            validation_status=validation.get("status", "UNKNOWN"),
            validation_errors_json=json.dumps(validation.get("errors", [])),
            created_at=datetime.now(timezone.utc),
        )
        db.add(decision)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "conversation_id": conversation.id,
        "message_id": assistant.id,
        **result,
    }


@router.patch("/athletes/{athlete_id}/coach/decisions/{decision_id}")
def update_coach_decision_status(
    athlete_id: int,
    decision_id: int,
    payload: CoachDecisionStatusUpdate,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _athlete_or_404(athlete_id, db)
    decision = db.scalar(
        select(CoachDecision)
        .join(CoachConversation)
        .where(
            CoachDecision.id == decision_id,
            CoachConversation.athlete_id == athlete_id,
        )
    )
    if decision is None:
        raise HTTPException(status_code=404, detail="Coach decision not found.")
    if payload.status not in {"PROPOSED", "APPROVED", "REJECTED"}:
        raise HTTPException(status_code=400, detail="Decision status must be PROPOSED, APPROVED, or REJECTED.")
    decision.status = payload.status
    db.commit()
    return {"id": decision.id, "status": decision.status, "applied": False}


@router.get("/training-blocks", response_model=list[TrainingBlockRead])
def get_training_blocks(db: Session = Depends(get_db)) -> list[TrainingBlock]:
    return list(db.scalars(select(TrainingBlock).order_by(TrainingBlock.id)).all())


@router.get("/exercises", response_model=list[ExerciseRead])
def get_exercises(db: Session = Depends(get_db)) -> list[Exercise]:
    return list(db.scalars(select(Exercise).order_by(Exercise.id)).all())


def session_query():
    return select(TrainingSession).options(
        selectinload(TrainingSession.training_block),
        selectinload(TrainingSession.sets).selectinload(Set.exercise),
    )


@router.get("/sessions", response_model=list[SessionRead])
def get_sessions(db: Session = Depends(get_db)) -> list[TrainingSession]:
    return list(db.scalars(session_query().order_by(TrainingSession.date.desc())).unique().all())


@router.get("/sessions/{session_id}", response_model=SessionRead)
def get_session(session_id: int, db: Session = Depends(get_db)) -> TrainingSession:
    session = db.scalar(session_query().where(TrainingSession.id == session_id))
    if session is None:
        raise HTTPException(status_code=404, detail="Training session not found.")
    return session


@router.post("/sessions", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
def create_session(payload: SessionCreate, db: Session = Depends(get_db)) -> TrainingSession:
    block = db.get(TrainingBlock, payload.training_block_id)
    if block is None:
        raise HTTPException(status_code=404, detail="Training block not found.")

    session = TrainingSession(
        date=payload.date,
        training_block_id=payload.training_block_id,
        week_number=payload.week_number,
        day=payload.day,
        session_type=payload.session_type,
        notes=payload.notes,
        status=payload.status,
    )
    db.add(session)
    db.flush()
    add_sets(session, payload.sets, db)
    db.commit()
    return db.scalar(session_query().where(TrainingSession.id == session.id))


@router.post("/sessions/{session_id}/sets", response_model=SetRead, status_code=status.HTTP_201_CREATED)
def create_set(session_id: int, payload: SetCreate, db: Session = Depends(get_db)) -> Set:
    session = db.get(TrainingSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Training session not found.")
    exercise = db.get(Exercise, payload.exercise_id)
    if exercise is None:
        raise HTTPException(status_code=404, detail="Exercise not found.")

    new_set = Set(session_id=session_id, **payload.model_dump())
    db.add(new_set)
    db.commit()
    return db.scalar(select(Set).options(selectinload(Set.exercise)).where(Set.id == new_set.id))


@router.patch("/sets/{set_id}", response_model=SetRead)
def update_set(set_id: int, payload: SetUpdate, db: Session = Depends(get_db)) -> Set:
    current_set = db.get(Set, set_id)
    if current_set is None:
        raise HTTPException(status_code=404, detail="Set not found.")
    if payload.exercise_id is not None and db.get(Exercise, payload.exercise_id) is None:
        raise HTTPException(status_code=404, detail="Exercise not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(current_set, field, value)
    db.commit()
    return db.scalar(select(Set).options(selectinload(Set.exercise)).where(Set.id == set_id))


@router.delete("/sets/{set_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_set(set_id: int, db: Session = Depends(get_db)) -> None:
    current_set = db.get(Set, set_id)
    if current_set is None:
        raise HTTPException(status_code=404, detail="Set not found.")
    db.delete(current_set)
    db.commit()


def video_query(include_analysis_details: bool = False):
    analysis = selectinload(VideoAttachment.analysis_result)
    analysis_options = (
        [
            analysis.selectinload(AnalysisResult.frames),
            analysis.selectinload(AnalysisResult.reps),
        ]
        if include_analysis_details
        else [
            analysis,
            analysis.noload(AnalysisResult.frames),
            analysis.selectinload(AnalysisResult.reps),
        ]
    )
    return select(VideoAttachment).options(
        *analysis_options,
    )


def validate_training_context(
    session_id: int | None,
    set_id: int | None,
    lift_type: str | None,
    db: Session,
) -> tuple[int | None, int | None]:
    session = db.get(TrainingSession, session_id) if session_id is not None else None
    if session_id is not None and session is None:
        raise HTTPException(status_code=404, detail="Training session not found.")

    selected_set = db.get(Set, set_id) if set_id is not None else None
    if set_id is not None and selected_set is None:
        raise HTTPException(status_code=404, detail="Set not found.")
    if session is not None and selected_set is None and lift_type is not None:
        if not any(item.exercise.lift_type == lift_type for item in session.sets):
            raise HTTPException(status_code=400, detail="Session does not contain the selected video lift.")
    if selected_set is not None:
        if session is not None and selected_set.session_id != session.id:
            raise HTTPException(status_code=400, detail="Set does not belong to the selected session.")
        if session is None:
            session = db.get(TrainingSession, selected_set.session_id)
            session_id = selected_set.session_id
        if lift_type is not None and selected_set.exercise.lift_type != lift_type:
            raise HTTPException(status_code=400, detail="Set exercise does not match the video lift.")
    return session_id, set_id


@router.post("/videos", response_model=VideoRead, status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    lift_type: str = Form(...),
    training_session_id: int | None = Form(default=None),
    set_id: int | None = Form(default=None),
    duration_seconds: float | None = Form(default=None),
    db: Session = Depends(get_db),
) -> VideoAttachment:
    suffix = Path(file.filename or "").suffix.lower()
    expected_suffix = ALLOWED_VIDEO_TYPES.get(file.content_type or "")
    if expected_suffix is None or suffix != expected_suffix:
        raise HTTPException(status_code=415, detail="Only MP4 and MOV video files are supported.")
    if duration_seconds is not None and duration_seconds < 0:
        raise HTTPException(status_code=422, detail="Video duration cannot be negative.")

    training_session_id, set_id = validate_training_context(
        training_session_id,
        set_id,
        lift_type,
        db,
    )

    VIDEO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_filename = f"{uuid4().hex}{suffix}"
    stored_path = VIDEO_UPLOAD_DIR / stored_filename
    file_size = 0
    try:
        with stored_path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                file_size += len(chunk)
                if file_size > MAX_VIDEO_SIZE_BYTES:
                    raise HTTPException(status_code=413, detail="Video file exceeds the 500 MB limit.")
                destination.write(chunk)
    except (OSError, HTTPException):
        stored_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    video = VideoAttachment(
        session_id=training_session_id,
        set_id=set_id,
        file_path=f"videos/{stored_filename}",
        original_filename=Path(file.filename or stored_filename).name,
        stored_filename=stored_filename,
        mime_type=file.content_type,
        file_size_bytes=file_size,
        duration_seconds=duration_seconds,
        lift_type=lift_type,
        uploaded_at=datetime.now(timezone.utc),
        processing_status="UPLOADED",
    )
    db.add(video)
    db.commit()
    return db.scalar(video_query().where(VideoAttachment.id == video.id))


@router.patch("/videos/{video_id}/training-context", response_model=VideoRead)
def update_video_training_context(
    video_id: int,
    payload: TrainingContextUpdate,
    db: Session = Depends(get_db),
) -> VideoAttachment:
    video = db.get(VideoAttachment, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")

    session_id, set_id = validate_training_context(
        payload.session_id,
        payload.set_id,
        video.lift_type,
        db,
    )
    video.session_id = session_id
    video.set_id = set_id
    db.commit()
    return db.scalar(video_query().where(VideoAttachment.id == video_id))


@router.get("/videos", response_model=list[VideoRead])
def get_videos(
    training_session_id: int | None = Query(default=None),
    set_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[VideoAttachment]:
    query = video_query()
    if training_session_id is not None:
        query = query.where(VideoAttachment.session_id == training_session_id)
    if set_id is not None:
        query = query.where(VideoAttachment.set_id == set_id)
    return list(
        db.scalars(query.order_by(VideoAttachment.uploaded_at.desc())).unique().all()
    )


@router.get("/videos/{video_id}", response_model=VideoRead)
def get_video(video_id: int, db: Session = Depends(get_db)) -> VideoAttachment:
    video = db.scalar(video_query(True).where(VideoAttachment.id == video_id))
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    return video


@router.get("/videos/{video_id}/observations")
def get_video_observations(video_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .options(
            selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps)
        )
        .where(VideoAttachment.id == video_id)
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    analysis = video.analysis_result
    baseline_data: dict[str, object] | None = None
    if analysis is not None:
        all_videos = list(
            db.scalars(
                baseline_video_query()
                .where(VideoAttachment.lift_type == "squat")
                .order_by(VideoAttachment.uploaded_at.asc())
            ).unique().all()
        )
        samples = [baseline_sample(item) for item in all_videos]
        historical, _ = historical_candidates(samples, video_id)
        baseline_data = calculate_baseline(historical)
    observations = (
        generate_observations(analysis, analysis.reps, baseline_data)
        if analysis is not None
        else []
    )
    return {
        "video_id": video_id,
        "observation_version": OBSERVATION_VERSION,
        "observations": [
            {
                **observation.__dict__,
                "observation_version": OBSERVATION_VERSION,
            }
            for observation in observations
        ],
    }


@router.get("/videos/{video_id}/within-video")
def get_within_video_comparisons(
    video_id: int, db: Session = Depends(get_db)
) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .options(selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps))
        .where(VideoAttachment.id == video_id)
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    analysis = video.analysis_result
    if analysis is None or analysis.analysis_status != "COMPLETED":
        return {
            "video_id": video_id,
            "comparison_version": WITHIN_VIDEO_VERSION,
            "comparisons": [],
            "summary": "No reliable within-video comparison is available.",
            "limitations": ["A completed analysis is required."],
        }
    comparisons = generate_within_video_comparisons(analysis, analysis.reps)
    now = datetime.now(timezone.utc)
    existing = db.scalars(
        select(WithinVideoComparison).where(
            WithinVideoComparison.analysis_result_id == analysis.id,
            WithinVideoComparison.comparison_version == WITHIN_VIDEO_VERSION,
        )
    ).all()
    existing_by_key = {(item.rep_a, item.rep_b, item.metric): item for item in existing}
    records: list[WithinVideoComparison] = []
    current_keys = set()
    for item in comparisons:
        key = (item.rep_a, item.rep_b, item.metric)
        current_keys.add(key)
        record = existing_by_key.get(key)
        if record is None:
            record = WithinVideoComparison(
                analysis_result_id=analysis.id,
                comparison_version=WITHIN_VIDEO_VERSION,
                created_at=now,
                updated_at=now,
            )
            db.add(record)
        for field, value in item.__dict__.items():
            setattr(record, field, value)
        record.updated_at = now
        records.append(record)
    for key, record in existing_by_key.items():
        if key not in current_keys:
            db.delete(record)
    db.commit()
    limitations = []
    if analysis.view_type == "UNKNOWN":
        limitations.append(
            "Camera orientation is UNKNOWN; depth-related observations are qualified and are not classified as definitive depth failure."
        )
    if analysis.quality_status == "LIMITED":
        limitations.append("Current analysis quality is LIMITED.")
    summary = (
        "No reliable within-video comparison is available."
        if not comparisons
        else f"{len(comparisons)} adjacent repetition comparisons generated from valid repetitions."
    )
    return {
        "video_id": video_id,
        "comparison_version": WITHIN_VIDEO_VERSION,
        "comparisons": [
            {
                **item.__dict__,
                "id": record.id,
                "created_at": record.created_at.isoformat(),
                "updated_at": record.updated_at.isoformat(),
            }
            for item, record in zip(comparisons, records)
        ],
        "summary": summary,
        "limitations": limitations,
    }


@router.get("/videos/{video_id}/coaching")
def get_video_coaching(video_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .options(selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps))
        .where(VideoAttachment.id == video_id)
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    analysis = video.analysis_result
    if analysis is None:
        return {
            "video_id": video_id,
            "version": COACHING_VERSION,
            "evidence_level": "INSUFFICIENT",
            "recommendations": [],
            "limitations": ["A completed analysis is required."],
            "user_confirmed_observations": [],
        }

    comparisons = generate_within_video_comparisons(analysis, analysis.reps)
    confirmed = db.scalars(
        select(UserConfirmedObservation)
        .where(UserConfirmedObservation.analysis_result_id == analysis.id)
        .order_by(UserConfirmedObservation.id.asc())
    ).all()
    evidence_level, generated, limitations = generate_coaching(
        quality=analysis.quality_status,
        view=analysis.view_type,
        comparisons=comparisons,
        user_confirmed=confirmed,
    )
    now = datetime.now(timezone.utc)
    existing = db.scalars(
        select(CoachingRecommendation).where(
            CoachingRecommendation.analysis_result_id == analysis.id,
            CoachingRecommendation.intervention_version == COACHING_VERSION,
        )
    ).all()
    by_category = {item.category: item for item in existing}
    records: list[CoachingRecommendation] = []
    categories = set()
    for item in generated:
        categories.add(item.category)
        record = by_category.get(item.category)
        if record is None:
            record = CoachingRecommendation(
                analysis_result_id=analysis.id,
                intervention_version=COACHING_VERSION,
                created_at=now,
                updated_at=now,
            )
            db.add(record)
        for field, value in item.__dict__.items():
            setattr(record, field, value)
        record.updated_at = now
        records.append(record)
    for record in existing:
        if record.category not in categories:
            db.delete(record)
    db.commit()
    return {
        "video_id": video_id,
        "version": COACHING_VERSION,
        "evidence_level": evidence_level,
        "recommendations": [
            {
                "id": record.id,
                **item.__dict__,
                "intervention_version": COACHING_VERSION,
                "created_at": record.created_at.isoformat(),
                "updated_at": record.updated_at.isoformat(),
            }
            for item, record in zip(generated, records)
        ],
        "limitations": limitations,
        "user_confirmed_observations": [
            {
                "id": item.id,
                "category": item.category,
                "rep_number": item.rep_number,
                "note": item.note,
                "source": "USER",
                "created_at": item.created_at.isoformat(),
            }
            for item in confirmed
        ],
    }


@router.post("/videos/{video_id}/coaching/user-observation", status_code=status.HTTP_201_CREATED)
def add_user_confirmed_observation(
    video_id: int,
    payload: UserConfirmedObservationCreate,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .options(selectinload(VideoAttachment.analysis_result))
        .where(VideoAttachment.id == video_id)
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    if video.analysis_result is None:
        raise HTTPException(status_code=409, detail="A completed analysis is required.")
    record = UserConfirmedObservation(
        analysis_result_id=video.analysis_result.id,
        category=payload.category,
        rep_number=payload.rep_number,
        note=payload.note,
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    return {
        "id": record.id,
        "video_id": video_id,
        "category": record.category,
        "rep_number": record.rep_number,
        "note": record.note,
        "source": "USER",
        "created_at": record.created_at.isoformat(),
    }


@router.get("/videos/{video_id}/professional-coaching")
def get_professional_coaching(video_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .options(
            selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps),
            selectinload(VideoAttachment.set).selectinload(Set.exercise),
        )
        .where(VideoAttachment.id == video_id)
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    analysis = video.analysis_result
    exercise = video.set.exercise if video.set is not None else None
    if analysis is None:
        return {
            "video_id": video_id,
            "version": PROFESSIONAL_COACHING_VERSION,
            "status": "INSUFFICIENT",
            "recommendation": None,
            "limitations": ["A completed analysis is required."],
        }

    comparisons = generate_within_video_comparisons(analysis, analysis.reps)
    confirmed = db.scalars(
        select(UserConfirmedObservation)
        .where(UserConfirmedObservation.analysis_result_id == analysis.id)
        .order_by(UserConfirmedObservation.id.asc())
    ).all()
    actual_rpe = None
    if video.set is not None and video.set.actual_rpe_min is not None:
        actual_rpe = (
            video.set.actual_rpe_min
            + (video.set.actual_rpe_max or video.set.actual_rpe_min)
        ) / 2
    status_value, generated, limitations = generate_professional_coaching(
        exercise=exercise.lift_type if exercise is not None else video.lift_type,
        quality=analysis.quality_status,
        view=analysis.view_type,
        comparisons=comparisons,
        reference_load=(
            video.set.actual_weight_kg or video.set.planned_weight_kg
            if video.set is not None
            else None
        ),
        actual_rpe=actual_rpe,
        measurement_confidence=analysis.measurement_confidence,
        user_confirmed=confirmed,
    )
    existing = db.scalar(
        select(ProfessionalCoachingRecommendation).where(
            ProfessionalCoachingRecommendation.analysis_result_id == analysis.id,
            ProfessionalCoachingRecommendation.coaching_version == PROFESSIONAL_COACHING_VERSION,
        )
    )
    if generated is None:
        if existing is not None:
            db.delete(existing)
            db.commit()
        return {
            "video_id": video_id,
            "version": PROFESSIONAL_COACHING_VERSION,
            "status": status_value,
            "recommendation": None,
            "limitations": limitations,
        }

    now = datetime.now(timezone.utc)
    if existing is None:
        existing = ProfessionalCoachingRecommendation(
            analysis_result_id=analysis.id,
            coaching_version=PROFESSIONAL_COACHING_VERSION,
            created_at=now,
            updated_at=now,
        )
        db.add(existing)
    for field, value in generated.__dict__.items():
        setattr(
            existing,
            field,
            json.dumps(value) if field in {"data_flags", "key_findings"} else value,
        )
    existing.updated_at = now
    db.commit()
    db.refresh(existing)
    payload = {
        field: getattr(existing, field)
        for field in generated.__dict__
    }
    payload.update({
        "id": existing.id,
        "version": PROFESSIONAL_COACHING_VERSION,
        "data_flags": json.loads(existing.data_flags),
        "key_findings": json.loads(existing.key_findings or "[]"),
        "created_at": existing.created_at.isoformat(),
        "updated_at": existing.updated_at.isoformat(),
    })
    return {
        "video_id": video_id,
        "version": PROFESSIONAL_COACHING_VERSION,
        "status": status_value,
        "recommendation": payload,
        "limitations": limitations,
    }


def persist_rpe_estimation(
    db: Session,
    video: VideoAttachment,
    analysis: AnalysisResult | None,
    selected_set: Set | None,
    estimate: object,
) -> RPEEstimation:
    if analysis is None:
        raise HTTPException(status_code=409, detail="RPE requires a completed analysis.")
    now = datetime.now(timezone.utc)
    record = db.scalar(
        select(RPEEstimation).where(
            RPEEstimation.analysis_result_id == analysis.id,
            RPEEstimation.estimator_version == RPE_ESTIMATION_VERSION,
        )
    )
    values = {
        "analysis_result_id": analysis.id,
        "estimator_version": RPE_ESTIMATION_VERSION,
        "estimated_rpe_min": estimate.estimated_rpe_min,
        "estimated_rpe_max": estimate.estimated_rpe_max,
        "confidence": estimate.confidence,
        "estimation_method": estimate.estimation_method,
        "evidence_available": estimate.evidence_available,
        "evidence_limitations": json.dumps(estimate.evidence_limitations),
        "degradation": estimate.degradation,
        "degradation_evidence": json.dumps(estimate.degradation_evidence),
        "supporting_evidence": json.dumps(estimate.supporting_evidence),
        "comparison_state": estimate.comparison_state,
        "comparison_observation": estimate.comparison_observation,
        "reason": estimate.reason,
    }
    if record is None:
        record = RPEEstimation(created_at=now, updated_at=now, **values)
        db.add(record)
        db.flush()
    else:
        for key, value in values.items():
            setattr(record, key, value)
        record.updated_at = now
    return record


def build_rpe_estimate(
    video: VideoAttachment,
    analysis: AnalysisResult | None,
    selected_set: Set | None,
) -> object:
    target = parse_rpe_range(
        selected_set.target_rpe_min if selected_set else None,
        selected_set.target_rpe_max if selected_set else None,
    )
    reported = parse_rpe_range(
        selected_set.actual_rpe_min if selected_set else None,
        selected_set.actual_rpe_max if selected_set else None,
    )
    return analyzer_for(video.lift_type).analyze(
        quality_status=analysis.quality_status if analysis else None,
        measurement_confidence=analysis.measurement_confidence if analysis else None,
        reps=analysis.reps if analysis else [],
        target_rpe=target,
        reported_rpe=reported,
        planned_reps=selected_set.planned_reps if selected_set else None,
        rep_consistency=analysis.rep_consistency if analysis else None,
    )


def build_training_context(
    video: VideoAttachment, selected_set: Set | None
) -> dict[str, object]:
    session = video.session
    return {
        "exercise": video.lift_type,
        "variation": selected_set.exercise.name if selected_set else None,
        "load_kg": (
            selected_set.actual_weight_kg or selected_set.planned_weight_kg
            if selected_set
            else None
        ),
        "actual_reps": selected_set.actual_reps if selected_set else None,
        "planned_reps": selected_set.planned_reps if selected_set else None,
        "target_rpe": (
            (selected_set.target_rpe_min, selected_set.target_rpe_max)
            if selected_set
            else None
        ),
        "reported_rpe": (
            (selected_set.actual_rpe_min, selected_set.actual_rpe_max)
            if selected_set
            else None
        ),
        "week": session.week_number if session else None,
        "phase": session.training_block.phase
        if session and session.training_block
        else None,
    }


def persist_personal_interpretations(
    db: Session,
    video: VideoAttachment,
    analysis: AnalysisResult,
    observations: list[object],
    baseline: dict[str, object] | None,
    rpe: RPEEstimation | None,
) -> list[PersonalInterpretation]:
    context = build_training_context(video, video.set)
    if rpe is not None:
        context["reported_rpe"] = (
            video.set.actual_rpe_min,
            video.set.actual_rpe_max,
        ) if video.set else None
    generated = generate_interpretation(
        analysis_quality=analysis.quality_status,
        observations=observations,
        baseline=baseline,
        rpe=rpe,
        training_context=context,
    )
    existing = db.scalars(
        select(PersonalInterpretation).where(
            PersonalInterpretation.analysis_result_id == analysis.id,
            PersonalInterpretation.interpretation_version == INTERPRETATION_VERSION,
        )
    ).all()
    for record in existing:
        db.delete(record)
    db.flush()
    now = datetime.now(timezone.utc)
    records = [
        PersonalInterpretation(
            analysis_result_id=analysis.id,
            observation_id=item.observation_id,
            category=item.category,
            interpretation_type=item.interpretation_type,
            statement=item.statement,
            evidence=serialize_list(item.evidence),
            confidence=item.confidence,
            severity=item.severity,
            baseline_comparison=item.baseline_comparison,
            training_context=json.dumps(item.training_context),
            limitations=serialize_list(item.limitations),
            interpretation_version=INTERPRETATION_VERSION,
            created_at=now,
            updated_at=now,
        )
        for item in generated.interpretations
    ]
    db.add_all(records)
    db.flush()
    return records


def interpretation_payload(
    records: list[PersonalInterpretation],
) -> dict[str, object]:
    overall = next((record for record in records if record.category == "OVERALL"), None)
    status = overall.interpretation_type if overall else "INSUFFICIENT_EVIDENCE"
    return {
        "interpretation_version": INTERPRETATION_VERSION,
        "status": status,
        "overall": (
            {
                "statement": overall.statement,
                "evidence": json.loads(overall.evidence),
                "confidence": overall.confidence,
                "severity": overall.severity,
                "baseline_comparison": overall.baseline_comparison,
                "limitations": json.loads(overall.limitations),
            }
            if overall
            else None
        ),
        "interpretations": [
            {
                "id": record.id,
                "observation_id": record.observation_id,
                "category": record.category,
                "interpretation_type": record.interpretation_type,
                "statement": record.statement,
                "evidence": json.loads(record.evidence),
                "confidence": record.confidence,
                "severity": record.severity,
                "baseline_comparison": record.baseline_comparison,
                "training_context": json.loads(record.training_context),
                "limitations": json.loads(record.limitations),
                "created_at": record.created_at.isoformat(),
                "updated_at": record.updated_at.isoformat(),
            }
            for record in records
        ],
    }


def get_baseline_data(db: Session, video_id: int) -> dict[str, object]:
    all_videos = list(
        db.scalars(
            baseline_video_query()
            .where(VideoAttachment.lift_type == "squat")
            .order_by(VideoAttachment.uploaded_at.asc())
        ).unique().all()
    )
    current = next((video for video in all_videos if video.id == video_id), None)
    if current is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    samples = [baseline_sample(video) for video in all_videos]
    current_sample = baseline_sample(current)
    historical, excluded = historical_candidates(samples, video_id)
    baseline = calculate_baseline(historical)
    return {
        **baseline,
        "video_id": video_id,
        "current": current_metrics(current_sample),
        "deviations": deviations(current_metrics(current_sample), baseline),
        "excluded_videos": excluded,
        "trends": trend_observations(historical + [current_sample]),
    }


@router.get("/videos/{video_id}/interpretation")
def get_video_interpretation(video_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .where(VideoAttachment.id == video_id)
        .options(
            selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps),
            selectinload(VideoAttachment.session).selectinload(TrainingSession.training_block),
            selectinload(VideoAttachment.set).selectinload(Set.exercise),
        )
    )
    if video is None or video.analysis_result is None:
        raise HTTPException(status_code=404, detail="Completed analysis not found.")
    analysis = video.analysis_result
    records = db.scalars(
        select(PersonalInterpretation)
        .where(
            PersonalInterpretation.analysis_result_id == analysis.id,
            PersonalInterpretation.interpretation_version == INTERPRETATION_VERSION,
        )
        .order_by(PersonalInterpretation.id.asc())
    ).all()
    if not records:
        baseline_data = get_baseline_data(db, video_id)
        observations = generate_observations(analysis, analysis.reps, baseline_data)
        rpe = db.scalar(
            select(RPEEstimation).where(
                RPEEstimation.analysis_result_id == analysis.id,
                RPEEstimation.estimator_version == RPE_ESTIMATION_VERSION,
            )
        )
        records = persist_personal_interpretations(
            db, video, analysis, observations, baseline_data, rpe
        )
        db.commit()
    return {"video_id": video_id, **interpretation_payload(records)}


@router.get("/videos/{video_id}/rpe")
def get_video_rpe(video_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    video = db.scalar(
        select(VideoAttachment)
        .where(VideoAttachment.id == video_id)
        .options(
            selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps),
            selectinload(VideoAttachment.session).selectinload(TrainingSession.training_block),
            selectinload(VideoAttachment.set).selectinload(Set.exercise),
        )
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")

    analysis = video.analysis_result
    selected_set = video.set
    target = parse_rpe_range(
        selected_set.target_rpe_min if selected_set else None,
        selected_set.target_rpe_max if selected_set else None,
    )
    reported = parse_rpe_range(
        selected_set.actual_rpe_min if selected_set else None,
        selected_set.actual_rpe_max if selected_set else None,
    )
    persisted = db.scalar(
        select(RPEEstimation).where(
            RPEEstimation.analysis_result_id == analysis.id if analysis else False,
            RPEEstimation.estimator_version == RPE_ESTIMATION_VERSION,
        )
    ) if analysis is not None else None
    if persisted is None:
        result = build_rpe_estimate(video, analysis, selected_set)
        persisted = persist_rpe_estimation(db, video, analysis, selected_set, result)
        db.commit()

    rows: list[dict[str, object]] = []
    historical_records = db.scalars(
        select(RPEEstimation)
        .join(AnalysisResult, RPEEstimation.analysis_result_id == AnalysisResult.id)
        .join(VideoAttachment, AnalysisResult.video_id == VideoAttachment.id)
        .where(
            RPEEstimation.estimator_version == RPE_ESTIMATION_VERSION,
            VideoAttachment.id != video_id,
        )
        .options(
            selectinload(RPEEstimation.analysis_result)
            .selectinload(AnalysisResult.video)
            .selectinload(VideoAttachment.session)
            .selectinload(TrainingSession.training_block),
            selectinload(RPEEstimation.analysis_result)
            .selectinload(AnalysisResult.video)
            .selectinload(VideoAttachment.set),
        )
        .order_by(VideoAttachment.uploaded_at.asc())
    ).unique().all()
    for historical_record in historical_records:
        historical_video = historical_record.analysis_result.video
        historical_set = historical_video.set
        historical_session = historical_video.session
        if historical_set is None:
            continue
        historical_reported = parse_rpe_range(
            historical_set.actual_rpe_min, historical_set.actual_rpe_max
        )
        rows.append(
            {
                "video_id": historical_video.id,
                "reported_rpe": sum(historical_reported) / 2 if historical_reported else None,
                "estimated_rpe": (
                    (historical_record.estimated_rpe_min + historical_record.estimated_rpe_max) / 2
                    if historical_record.estimated_rpe_min is not None
                    and historical_record.estimated_rpe_max is not None
                    else None
                ),
                "confidence": historical_record.confidence,
                "exercise": historical_video.lift_type,
                "load_kg": historical_set.actual_weight_kg or historical_set.planned_weight_kg,
                "reps": historical_set.actual_reps,
                "week": historical_session.week_number if historical_session else None,
                "phase": (
                    historical_session.training_block.phase
                    if historical_session and historical_session.training_block
                    else None
                ),
                "estimator_version": historical_record.estimator_version,
            }
        )

    return {
        "video_id": video_id,
        "exercise": video.lift_type,
        "planned": {
            "weight_kg": selected_set.planned_weight_kg if selected_set else None,
            "reps": selected_set.planned_reps if selected_set else None,
            "target_rpe_min": target[0] if target else None,
            "target_rpe_max": target[1] if target else None,
        },
        "actual": {
            "weight_kg": selected_set.actual_weight_kg if selected_set else None,
            "reps": selected_set.actual_reps if selected_set else None,
            "reported_rpe_min": reported[0] if reported else None,
            "reported_rpe_max": reported[1] if reported else None,
            "status": selected_set.status if selected_set else None,
        },
        "estimate": {
            **{
                key: value
                for key, value in {
                    "estimated_rpe_min": persisted.estimated_rpe_min,
                    "estimated_rpe_max": persisted.estimated_rpe_max,
                    "confidence": persisted.confidence,
                    "estimation_method": persisted.estimation_method,
                    "evidence_available": persisted.evidence_available,
                    "evidence_limitations": json.loads(persisted.evidence_limitations),
                    "degradation": persisted.degradation,
                    "degradation_evidence": json.loads(persisted.degradation_evidence),
                    "supporting_evidence": json.loads(persisted.supporting_evidence),
                    "comparison_state": persisted.comparison_state,
                    "comparison_observation": persisted.comparison_observation,
                    "reason": persisted.reason,
                }.items()
            },
            "estimator_version": persisted.estimator_version,
            "created_at": persisted.created_at.isoformat(),
            "updated_at": persisted.updated_at.isoformat(),
        },
        "historical": aggregate_historical_rpe(rows),
    }


def baseline_video_query():
    return select(VideoAttachment).options(
        selectinload(VideoAttachment.analysis_result).selectinload(AnalysisResult.reps),
        selectinload(VideoAttachment.session).selectinload(TrainingSession.training_block),
        selectinload(VideoAttachment.set).selectinload(Set.exercise),
    )


def baseline_sample(video: VideoAttachment) -> BaselineVideoSample:
    analysis = video.analysis_result
    session = video.session
    selected_set = video.set
    reps = [
        BaselineRepSample(
            values={
                "knee_angle_bottom": rep.knee_angle_bottom,
                "hip_angle_bottom": rep.hip_angle_bottom,
                "hip_knee_vertical_offset": rep.hip_knee_vertical_offset,
                "torso_angle_bottom": rep.torso_angle_bottom,
                "torso_angle_mid_ascent": rep.torso_angle_mid_ascent,
                "torso_angle_ascent_change": rep.torso_angle_ascent_change,
                "duration_seconds": rep.duration_seconds,
                "descent_duration_seconds": rep.descent_duration_seconds,
                "ascent_duration_seconds": rep.ascent_duration_seconds,
                "hip_vertical_displacement": rep.hip_vertical_displacement,
                "knee_vertical_displacement": rep.knee_vertical_displacement,
            }
        )
        for rep in (analysis.reps if analysis is not None else [])
    ]
    target_rpe = (
        (selected_set.target_rpe_min + selected_set.target_rpe_max) / 2
        if selected_set is not None
        and selected_set.target_rpe_min is not None
        and selected_set.target_rpe_max is not None
        else selected_set.target_rpe_min if selected_set is not None else None
    )
    actual_rpe = (
        (selected_set.actual_rpe_min + selected_set.actual_rpe_max) / 2
        if selected_set is not None
        and selected_set.actual_rpe_min is not None
        and selected_set.actual_rpe_max is not None
        else selected_set.actual_rpe_min if selected_set is not None else None
    )
    return BaselineVideoSample(
        video_id=video.id,
        analysis_status=analysis.analysis_status if analysis is not None else "PENDING",
        quality_status=analysis.quality_status if analysis is not None else None,
        pose_detection_percentage=analysis.pose_detection_percentage if analysis is not None else None,
        bilateral_landmark_percentage=analysis.bilateral_landmark_percentage if analysis is not None else None,
        measurement_confidence=analysis.measurement_confidence if analysis is not None else None,
        view_type=analysis.view_type if analysis is not None else None,
        reps=reps,
        rep_consistency=analysis.rep_consistency if analysis is not None else None,
        session_id=video.session_id,
        set_id=video.set_id,
        exercise=selected_set.exercise.name if selected_set is not None else None,
        load_kg=(
            selected_set.actual_weight_kg or selected_set.planned_weight_kg
            if selected_set is not None
            else None
        ),
        planned_reps=selected_set.planned_reps if selected_set is not None else None,
        actual_reps=selected_set.actual_reps if selected_set is not None else None,
        target_rpe=target_rpe,
        actual_rpe=actual_rpe,
        week_number=session.week_number if session is not None else None,
        phase=session.training_block.phase if session is not None else None,
        date=session.date.isoformat() if session is not None and session.date is not None else None,
        chronology_key=(
            (0, session.date.isoformat())
            if session is not None and session.date is not None
            else (
                (
                    1,
                    f"{session.week_number:06d}:"
                    f"{video.uploaded_at.isoformat() if video.uploaded_at is not None else ''}",
                )
                if session is not None
                else (
                    (
                        2,
                        video.uploaded_at.isoformat()
                        if video.uploaded_at is not None
                        else f"{video.id:020d}",
                    )
                )
            )
        ),
        chronology_source=(
            "session_date"
            if session is not None and session.date is not None
            else "training_week"
            if session is not None
            else "upload"
        ),
    )


@router.get("/videos/{video_id}/baseline", response_model=BaselineRead)
def get_video_baseline(video_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    current_video = db.scalar(baseline_video_query().where(VideoAttachment.id == video_id))
    if current_video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    all_videos = list(
        db.scalars(
            baseline_video_query()
            .where(VideoAttachment.lift_type == "squat")
            .order_by(VideoAttachment.uploaded_at.asc())
        ).unique().all()
    )
    current_sample = baseline_sample(current_video)
    all_samples = [baseline_sample(video) for video in all_videos]
    historical_samples, excluded_videos = historical_candidates(
        all_samples,
        current_video.id,
    )
    baseline = calculate_baseline(historical_samples)
    return {
        "video_id": video_id,
        **baseline,
        "current": current_metrics(current_sample),
        "deviations": deviations(current_metrics(current_sample), baseline),
        "excluded_videos": excluded_videos,
        "trends": trend_observations(historical_samples + [current_sample]),
    }


@router.post("/videos/{video_id}/process", response_model=VideoRead)
def process_video(video_id: int, db: Session = Depends(get_db)) -> VideoAttachment:
    processing_started = time.perf_counter()
    video = db.get(VideoAttachment, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")

    result = db.scalar(select(AnalysisResult).where(AnalysisResult.video_id == video_id))
    if result is None:
        result = AnalysisResult(video_id=video_id, analysis_status="PROCESSING")
        db.add(result)
    else:
        result.analysis_status = "PROCESSING"
        result.error_message = None
    video.processing_status = "PROCESSING"
    db.commit()

    try:
        db.execute(delete(AnalysisFrame).where(AnalysisFrame.analysis_result_id == result.id))
        db.execute(delete(RepAnalysis).where(RepAnalysis.analysis_result_id == result.id))
        for field in (
            "analyzed_at",
            "analyzer_version",
            "view_type",
            "view_confidence",
            "view_evidence",
            "video_width",
            "video_height",
            "video_fps",
            "video_frame_count",
            "video_duration_seconds",
            "video_codec",
            "total_reps",
            "average_rep_duration",
            "average_descent_duration",
            "average_ascent_duration",
            "rep_consistency",
            "average_torso_angle",
            "maximum_torso_angle",
            "average_depth_metric",
            "average_knee_angle_bottom",
            "average_hip_angle_bottom",
            "confidence_score",
            "average_hip_knee_vertical_offset",
            "processed_frame_count",
            "valid_pose_frame_count",
            "pose_detection_percentage",
            "average_pose_confidence",
            "bilateral_landmark_percentage",
            "processing_time_seconds",
            "rep_detection_confidence",
            "measurement_confidence",
            "quality_status",
            "hip_trajectory_json",
            "torso_angle_trajectory_json",
        ):
            setattr(result, field, None)
        if video.lift_type != "squat":
            raise AnalysisError("V2 squat analysis currently supports squat videos only.")
        stored_path = VIDEO_UPLOAD_DIR / (video.stored_filename or "")
        metadata, observations, analysis = analyze_squat_video(stored_path)
        video.duration_seconds = metadata.duration_seconds
        video.processing_status = "COMPLETED"
        video.processed = True
        result.analysis_status = "COMPLETED"
        result.analyzed_at = datetime.now(timezone.utc)
        result.analyzer_version = "squat-cv-v1"
        result.error_message = None
        result.view_type = analysis.view_type
        result.view_confidence = analysis.view_confidence
        result.view_evidence = analysis.view_evidence
        result.video_width = metadata.width
        result.video_height = metadata.height
        result.video_fps = metadata.fps
        result.video_frame_count = metadata.frame_count
        result.video_duration_seconds = metadata.duration_seconds
        result.video_codec = metadata.codec
        result.total_reps = len(valid_reps(analysis.reps))
        result.average_rep_duration = analysis.average_rep_duration
        result.average_descent_duration = analysis.average_descent_duration
        result.average_ascent_duration = analysis.average_ascent_duration
        result.rep_consistency = analysis.rep_consistency
        result.average_torso_angle = analysis.average_torso_angle
        result.maximum_torso_angle = analysis.maximum_torso_angle
        result.average_depth_metric = analysis.average_depth_metric
        result.average_knee_angle_bottom = analysis.average_knee_angle_bottom
        result.average_hip_angle_bottom = analysis.average_hip_angle_bottom
        result.confidence_score = analysis.confidence_score
        result.average_hip_knee_vertical_offset = analysis.average_depth_metric
        result.processed_frame_count = analysis.processed_frame_count
        result.valid_pose_frame_count = analysis.valid_pose_frame_count
        result.pose_detection_percentage = analysis.pose_detection_percentage
        result.average_pose_confidence = analysis.average_pose_confidence
        result.bilateral_landmark_percentage = analysis.bilateral_landmark_percentage
        result.processing_time_seconds = analysis.processing_time_seconds
        result.rep_detection_confidence = analysis.rep_detection_confidence
        result.measurement_confidence = analysis.measurement_confidence
        result.quality_status = analysis.quality_status
        result.hip_trajectory_json = json.dumps(analysis.hip_trajectory, separators=(",", ":"))
        result.torso_angle_trajectory_json = json.dumps(
            analysis.torso_angle_trajectory, separators=(",", ":")
        )
        db.add_all(
            [
                AnalysisFrame(
                    analysis_result_id=result.id,
                    frame_index=observation.frame_index,
                    timestamp_seconds=observation.timestamp_seconds,
                    landmarks_json=landmarks_json(observation),
                    pose_confidence=observation.pose_confidence,
                )
                for observation in observations
            ]
        )
        db.add_all(
            [
                RepAnalysis(
                    analysis_result_id=result.id,
                    **{
                        **{
                            key: value
                            for key, value in rep.__dict__.items()
                            if key not in {
                                "hip_trajectory",
                                "knee_trajectory",
                                "torso_angle_trajectory",
                            }
                        },
                        "hip_trajectory_json": json.dumps(
                            rep.hip_trajectory, separators=(",", ":")
                        ),
                        "knee_trajectory_json": json.dumps(
                            rep.knee_trajectory, separators=(",", ":")
                        ),
                        "torso_angle_trajectory_json": json.dumps(
                            rep.torso_angle_trajectory, separators=(",", ":")
                        ),
                    },
                )
                for rep in analysis.reps
            ]
        )
        db.commit()
        db.expire(result, ["reps"])
        selected_set = db.get(Set, video.set_id) if video.set_id is not None else None
        persist_rpe_estimation(
            db,
            video,
            result,
            selected_set,
            build_rpe_estimate(video, result, selected_set),
        )
        db.commit()
        db.expire(result, ["reps"])
        baseline_data = get_baseline_data(db, video.id)
        rpe_record = db.scalar(
            select(RPEEstimation).where(
                RPEEstimation.analysis_result_id == result.id,
                RPEEstimation.estimator_version == RPE_ESTIMATION_VERSION,
            )
        )
        persist_personal_interpretations(
            db,
            video,
            result,
            generate_observations(result, result.reps, baseline_data),
            baseline_data,
            rpe_record,
        )
        db.commit()
        logger.info(
            "Squat analysis complete video=%s frames=%s processed=%s pose=%s (%.1f%%) "
            "reps=%s confidence=%s processing_seconds=%.2f",
            video.id,
            metadata.frame_count,
            analysis.processed_frame_count,
            analysis.valid_pose_frame_count,
            analysis.pose_detection_percentage * 100,
            len(analysis.reps),
            analysis.measurement_confidence,
            analysis.processing_time_seconds,
        )
    except AnalysisError as error:
        video.processing_status = "FAILED"
        video.processed = False
        result.analysis_status = "FAILED"
        result.error_message = str(error)
        result.processing_time_seconds = time.perf_counter() - processing_started
        result.quality_status = "INSUFFICIENT"
        db.commit()
        logger.warning("Squat analysis failed video=%s error=%s", video_id, error)
    except Exception as error:
        logger.exception("Unexpected video analysis failure for video %s", video_id)
        db.rollback()
        video.processing_status = "FAILED"
        video.processed = False
        result.analysis_status = "FAILED"
        result.error_message = "Unexpected video analysis failure."
        result.processing_time_seconds = time.perf_counter() - processing_started
        result.quality_status = "INSUFFICIENT"
        db.commit()
        raise HTTPException(status_code=500, detail=str(error)) from error

    return db.scalar(video_query(True).where(VideoAttachment.id == video_id))


@router.delete("/videos/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(video_id: int, db: Session = Depends(get_db)) -> None:
    video = db.get(VideoAttachment, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found.")
    result_ids = select(AnalysisResult.id).where(AnalysisResult.video_id == video_id)
    db.execute(delete(AnalysisFrame).where(AnalysisFrame.analysis_result_id.in_(result_ids)))
    db.execute(delete(RepAnalysis).where(RepAnalysis.analysis_result_id.in_(result_ids)))
    db.execute(delete(RPEEstimation).where(RPEEstimation.analysis_result_id.in_(result_ids)))
    db.execute(delete(PersonalInterpretation).where(PersonalInterpretation.analysis_result_id.in_(result_ids)))
    db.execute(delete(AnalysisResult).where(AnalysisResult.video_id == video_id))
    db.delete(video)
    db.commit()
    if video.stored_filename:
        (VIDEO_UPLOAD_DIR / video.stored_filename).unlink(missing_ok=True)


def add_sets(session: TrainingSession, payloads: list[SetCreate], db: Session) -> None:
    for payload in payloads:
        if db.get(Exercise, payload.exercise_id) is None:
            raise HTTPException(status_code=404, detail=f"Exercise {payload.exercise_id} not found.")
        session.sets.append(Set(**payload.model_dump()))
