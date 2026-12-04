from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DATABASE_URL = f"sqlite:///{Path(__file__).resolve().parents[1] / 'liftlab.db'}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection: object, connection_record: object) -> None:
    del connection_record
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as db:
        yield db


def migrate_legacy_session_schema() -> None:
    inspector = inspect(engine)
    if "training_blocks" not in inspector.get_table_names():
        return

    block_columns = {column["name"]: column for column in inspector.get_columns("training_blocks")}
    session_columns = {column["name"]: column for column in inspector.get_columns("training_sessions")}
    needs_block_rebuild = block_columns.get("phase", {}).get("nullable") is False or block_columns.get(
        "phase", {}
    ).get("nullable") == 0
    needs_session_rebuild = (
        "week_number" not in session_columns
        or session_columns.get("date", {}).get("nullable") is False
        or session_columns.get("date", {}).get("nullable") == 0
    )
    if not needs_block_rebuild and not needs_session_rebuild:
        return

    with engine.begin() as connection:
        connection.execute(text("PRAGMA foreign_keys=OFF"))
        connection.execute(text("DROP TABLE IF EXISTS video_attachments"))
        if needs_block_rebuild:
            connection.execute(
                text(
                    """
                    CREATE TABLE training_blocks_new (
                        id INTEGER PRIMARY KEY,
                        name VARCHAR(120) NOT NULL,
                        phase INTEGER,
                        week_number INTEGER NOT NULL,
                        total_weeks INTEGER NOT NULL,
                        start_date DATE,
                        end_date DATE,
                        status VARCHAR(30) NOT NULL
                    )
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO training_blocks_new
                    SELECT id, name, phase, week_number, total_weeks, start_date, end_date, status
                    FROM training_blocks
                    """
                )
            )
            connection.execute(text("DROP TABLE training_blocks"))
            connection.execute(text("ALTER TABLE training_blocks_new RENAME TO training_blocks"))
        if needs_session_rebuild:
            connection.execute(
                text(
                    """
                    CREATE TABLE training_sessions_new (
                        id INTEGER PRIMARY KEY,
                        date DATE,
                        training_block_id INTEGER NOT NULL REFERENCES training_blocks(id),
                        week_number INTEGER NOT NULL,
                        day VARCHAR(20) NOT NULL,
                        session_type VARCHAR(80) NOT NULL,
                        notes TEXT,
                        status VARCHAR(30) NOT NULL
                    )
                    """
                )
            )
            connection.execute(
                text(
                    """
                    INSERT INTO training_sessions_new
                    SELECT id, date, training_block_id,
                           (SELECT week_number FROM training_blocks
                            WHERE training_blocks.id = training_sessions.training_block_id),
                           day, session_type, notes, status
                    FROM training_sessions
                    """
                )
            )
            connection.execute(text("DROP TABLE training_sessions"))
            connection.execute(text("ALTER TABLE training_sessions_new RENAME TO training_sessions"))
        connection.execute(text("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(bind=engine)


def migrate_legacy_sets() -> None:
    """Replace the first schema's set table while preserving its recorded work."""
    inspector = inspect(engine)
    if "sets" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("sets")}
    if "weight_kg" not in columns:
        return

    with engine.begin() as connection:
        connection.execute(text("PRAGMA foreign_keys=OFF"))
        connection.execute(text("DROP TABLE IF EXISTS video_attachments"))
        connection.execute(
            text(
                """
                CREATE TABLE sets_new (
                    id INTEGER PRIMARY KEY,
                    session_id INTEGER NOT NULL REFERENCES training_sessions(id),
                    exercise_id INTEGER NOT NULL REFERENCES exercises(id),
                    set_number INTEGER NOT NULL,
                    planned_weight_kg FLOAT,
                    planned_reps INTEGER,
                    target_rpe_min FLOAT,
                    target_rpe_max FLOAT,
                    actual_weight_kg FLOAT,
                    actual_reps INTEGER,
                    actual_rpe_min FLOAT,
                    actual_rpe_max FLOAT,
                    status VARCHAR(30) NOT NULL DEFAULT 'planned',
                    notes TEXT
                )
                """
            )
        )
        connection.execute(
            text(
                """
                INSERT INTO sets_new (
                    id, session_id, exercise_id, set_number,
                    actual_weight_kg, actual_reps, actual_rpe_min, actual_rpe_max,
                    status, notes
                )
                SELECT
                    sets.id, sets.session_id, sets.exercise_id, sets.set_number,
                    sets.weight_kg, sets.reps,
                    CASE WHEN sets.rpe IS NULL THEN NULL ELSE CAST(sets.rpe AS INTEGER) END,
                    CASE WHEN sets.rpe IS NULL THEN NULL
                         WHEN sets.rpe != CAST(sets.rpe AS INTEGER)
                         THEN CAST(sets.rpe AS INTEGER) + 1
                         ELSE sets.rpe END,
                    COALESCE(
                        (SELECT training_sessions.status
                         FROM training_sessions
                         WHERE training_sessions.id = sets.session_id),
                        'completed'
                    ),
                    sets.notes
                FROM sets
                """
            )
        )
        connection.execute(text("DROP TABLE sets"))
        connection.execute(text("ALTER TABLE sets_new RENAME TO sets"))
        connection.execute(text("PRAGMA foreign_keys=ON"))

    Base.metadata.create_all(bind=engine)


def migrate_source_prescription_schema() -> None:
    inspector = inspect(engine)
    if "sets" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("sets")}
    if "source_prescription" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE sets ADD COLUMN source_prescription TEXT")
            )


def migrate_video_schema() -> None:
    inspector = inspect(engine)
    if "video_attachments" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("video_attachments")}
    additions = {
        "original_filename": "VARCHAR(255)",
        "stored_filename": "VARCHAR(255)",
        "mime_type": "VARCHAR(100)",
        "file_size_bytes": "INTEGER",
        "duration_seconds": "FLOAT",
        "lift_type": "VARCHAR(30)",
        "uploaded_at": "DATETIME",
        "processing_status": "VARCHAR(30) NOT NULL DEFAULT 'UPLOADED'",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE video_attachments ADD COLUMN {name} {definition}"))
    Base.metadata.create_all(bind=engine)


def migrate_analysis_schema() -> None:
    inspector = inspect(engine)
    if "analysis_results" not in inspector.get_table_names():
        Base.metadata.create_all(bind=engine)
        return

    columns = {column["name"] for column in inspector.get_columns("analysis_results")}
    rep_columns = (
        {column["name"] for column in inspector.get_columns("rep_analyses")}
        if "rep_analyses" in inspector.get_table_names()
        else set()
    )
    additions = {
        "view_type": "VARCHAR(20)",
        "view_confidence": "FLOAT",
        "view_evidence": "TEXT",
        "video_width": "INTEGER",
        "video_height": "INTEGER",
        "video_fps": "FLOAT",
        "video_frame_count": "INTEGER",
        "video_duration_seconds": "FLOAT",
        "video_codec": "VARCHAR(20)",
        "total_reps": "INTEGER",
        "average_rep_duration": "FLOAT",
        "average_descent_duration": "FLOAT",
        "average_ascent_duration": "FLOAT",
        "rep_consistency": "FLOAT",
        "average_torso_angle": "FLOAT",
        "maximum_torso_angle": "FLOAT",
        "average_depth_metric": "FLOAT",
        "average_knee_angle_bottom": "FLOAT",
        "average_hip_angle_bottom": "FLOAT",
        "confidence_score": "FLOAT",
        "average_hip_knee_vertical_offset": "FLOAT",
        "processed_frame_count": "INTEGER",
        "valid_pose_frame_count": "INTEGER",
        "pose_detection_percentage": "FLOAT",
        "average_pose_confidence": "FLOAT",
        "bilateral_landmark_percentage": "FLOAT",
        "processing_time_seconds": "FLOAT",
        "rep_detection_confidence": "FLOAT",
        "measurement_confidence": "FLOAT",
        "quality_status": "VARCHAR(20)",
        "hip_trajectory_json": "TEXT",
        "torso_angle_trajectory_json": "TEXT",
    }
    rep_additions = {
        "hip_knee_vertical_offset": "FLOAT",
        "torso_angle_mid_ascent": "FLOAT",
        "torso_angle_end": "FLOAT",
        "torso_angle_change": "FLOAT",
        "torso_angle_ascent_change": "FLOAT",
        "hip_angle_start": "FLOAT",
        "hip_angle_bottom": "FLOAT",
        "hip_angle_end": "FLOAT",
        "knee_angle_start": "FLOAT",
        "knee_angle_bottom": "FLOAT",
        "knee_angle_end": "FLOAT",
        "hip_horizontal_displacement": "FLOAT",
        "hip_vertical_displacement": "FLOAT",
        "knee_horizontal_displacement": "FLOAT",
        "knee_vertical_displacement": "FLOAT",
        "hip_trajectory_json": "TEXT",
        "knee_trajectory_json": "TEXT",
        "torso_angle_trajectory_json": "TEXT",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(
                    text(f"ALTER TABLE analysis_results ADD COLUMN {name} {definition}")
                )
        for name, definition in rep_additions.items():
            if name in rep_columns:
                continue
            if "rep_analyses" in inspector.get_table_names():
                connection.execute(
                    text(f"ALTER TABLE rep_analyses ADD COLUMN {name} {definition}")
                )
    Base.metadata.create_all(bind=engine)


def migrate_rpe_schema() -> None:
    """Create the versioned RPE estimation table for existing databases."""
    Base.metadata.create_all(bind=engine)


def migrate_interpretation_schema() -> None:
    """Create the versioned personal interpretation table."""
    Base.metadata.create_all(bind=engine)


def migrate_within_video_schema() -> None:
    """Create persisted versioned adjacent-repetition comparisons."""
    Base.metadata.create_all(bind=engine)


def migrate_coaching_schema() -> None:
    """Create persisted user observations and evidence-gated recommendations."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "coaching_recommendations" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("coaching_recommendations")}
    additions = {
        "cv_evidence": "TEXT",
        "user_evidence": "TEXT",
        "combined_interpretation": "TEXT",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(
                    text(f"ALTER TABLE coaching_recommendations ADD COLUMN {name} {definition}")
                )


def migrate_professional_coaching_schema() -> None:
    """Create the versioned professional prescription table."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "professional_coaching_recommendations" not in inspector.get_table_names():
        return
    columns = {
        column["name"]
        for column in inspector.get_columns("professional_coaching_recommendations")
    }
    if "measurement_confidence" not in columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE professional_coaching_recommendations "
                "ADD COLUMN measurement_confidence FLOAT"
            ))
    additions = {
        "coach_summary": "TEXT",
        "overall_status": "VARCHAR(40)",
        "key_findings": "TEXT",
        "why_it_matters": "TEXT",
        "action": "TEXT",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(text(
                    f"ALTER TABLE professional_coaching_recommendations "
                    f"ADD COLUMN {name} {definition}"
                ))


def migrate_athlete_state_schema() -> None:
    """Create additive athlete goals and daily recovery check-ins."""
    Base.metadata.create_all(bind=engine)


def migrate_ai_coach_schema() -> None:
    """Create local-only coach conversations, decisions, and knowledge tables."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    athlete_columns = {
        column["name"] for column in inspector.get_columns("athletes")
    } if "athletes" in inspector.get_table_names() else set()
    additions = {
        "primary_goal": "VARCHAR(120)",
        "secondary_goal": "VARCHAR(120)",
        "target_lift": "VARCHAR(30)",
        "target_value": "FLOAT",
        "target_date": "DATE",
        "competition_date": "DATE",
        "target_weight_class": "VARCHAR(40)",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in athlete_columns:
                connection.execute(text(f"ALTER TABLE athletes ADD COLUMN {name} {definition}"))
    Base.metadata.create_all(bind=engine)
