from datetime import date

from sqlalchemy import select

from ..database import Base, SessionLocal, engine, migrate_legacy_session_schema, migrate_legacy_sets
from ..models import Athlete, Exercise, TrainingBlock


def seed_database() -> None:
    """Create only the local athlete/program foundation, not training history."""
    Base.metadata.create_all(bind=engine)
    migrate_legacy_session_schema()
    migrate_legacy_sets()
    with SessionLocal() as db:
        if db.scalar(select(Athlete).limit(1)) is None:
            db.add(
                Athlete(
                    name="Veera",
                    experience_level="Intermediate",
                    bodyweight=82.4,
                    weight_class="83kg",
                    units="kg",
                )
            )

        block = db.scalar(
            select(TrainingBlock).where(
                TrainingBlock.name == "Strength Realization",
                TrainingBlock.phase == 3,
            )
        )
        if block is None:
            db.add(
                TrainingBlock(
                    name="Strength Realization",
                    phase=3,
                    week_number=10,
                    total_weeks=12,
                    start_date=date(2026, 9, 21),
                    end_date=date(2026, 12, 13),
                    status="active",
                )
            )

        existing_exercises = set(db.scalars(select(Exercise.name)).all())
        exercise_names = {
            "Competition Squat": "squat",
            "Pause Squat": "squat",
            "Competition Bench": "bench",
            "Bench Press": "bench",
            "Paused Bench Press": "bench",
            "Deadlift": "deadlift",
            "Sumo Squat": "squat",
            "DB Press": "other",
            "Upper-body hypertrophy": "other",
            "Cardio + abs": "other",
            "Cardio + core": "other",
            "Other exercises": "other",
        }
        db.add_all(
            Exercise(name=name, lift_type=lift_type)
            for name, lift_type in exercise_names.items()
            if name not in existing_exercises
        )
        db.commit()
        print("LiftLab foundation is ready; training history is imported separately.")
