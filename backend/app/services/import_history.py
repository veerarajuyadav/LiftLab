import argparse
import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import delete, select

from ..database import SessionLocal
from ..models import Athlete, Exercise, Set, TrainingBlock, TrainingSession, VideoAttachment
from .seed import seed_database


@dataclass(frozen=True)
class HistoryRow:
    date: date | None
    week_number: int
    training_day: str
    exercise: str
    planned: str
    target_rpe: str
    actual: str
    actual_rpe: str
    status: str
    notes: str


@dataclass(frozen=True)
class Prescription:
    weight_kg: float | None
    reps: int
    sets: int
    source: str


PRESCRIPTION_RE = re.compile(
    r"(?P<weight>\d+(?:\.\d+)?)(?:[-–](?P<weight_max>\d+(?:\.\d+)?))?"
    r"(?:\s*kg(?:\s+each\s+hand)?)?\s*x\s*(?P<sets>\d+)"
    r"(?:\s*x\s*(?P<reps>\d+))?",
    re.IGNORECASE,
)
RPE_RE = re.compile(r"(?P<min>\d+(?:\.\d+)?)(?:\s*-\s*(?P<max>\d+(?:\.\d+)?))?")


def import_history(source_path: Path) -> None:
    seed_database()
    rows = read_rows(source_path)
    with SessionLocal() as db:
        canonical_block = db.scalar(
            select(TrainingBlock).where(
                TrainingBlock.name == "Strength Realization",
                TrainingBlock.phase == 3,
            )
        )
        if canonical_block is None:
            raise RuntimeError("The canonical Phase 3 training block is missing.")

        history_block = db.scalar(
            select(TrainingBlock).where(TrainingBlock.name == "Imported real history")
        )
        if history_block is None:
            history_block = TrainingBlock(
                name="Imported real history",
                phase=None,
                week_number=1,
                total_weeks=10,
                status="historical",
            )
            db.add(history_block)
            db.flush()

        clear_training_history(db)
        exercises = ensure_exercises(db, rows)
        grouped_rows: dict[tuple[int, str, str], list[HistoryRow]] = defaultdict(list)
        for row in rows:
            date_key = row.date.isoformat() if row.date else ""
            grouped_rows[(row.week_number, row.training_day, date_key)].append(row)

        for group_rows in grouped_rows.values():
            first = group_rows[0]
            block = canonical_block if first.week_number >= 9 else history_block
            session = TrainingSession(
                date=first.date,
                training_block_id=block.id,
                week_number=first.week_number,
                day=first.training_day or "Unspecified",
                session_type=session_type(group_rows),
                status=session_status(group_rows),
                notes=imported_notes(join_notes(group_rows)),
            )
            db.add(session)
            db.flush()
            set_number = 1
            for row in group_rows:
                planned = parse_prescriptions(row.planned)
                actual = parse_prescriptions(row.actual)
                prescription_count = max(len(planned), len(actual))
                exercise = exercises[row.exercise]
                rpe_targets = parse_rpe_ranges(row.target_rpe)
                rpe_actuals = parse_rpe_ranges(row.actual_rpe)
                for index in range(prescription_count):
                    planned_item = planned[index] if index < len(planned) else None
                    actual_item = actual[index] if index < len(actual) else None
                    target_rpe = rpe_targets[min(index, len(rpe_targets) - 1)] if rpe_targets else (None, None)
                    actual_rpe = rpe_actuals[min(index, len(rpe_actuals) - 1)] if rpe_actuals else (None, None)
                    db.add(
                        Set(
                            session_id=session.id,
                            exercise_id=exercise.id,
                            set_number=set_number,
                            source_prescription=planned_item.source if planned_item else (
                                actual_item.source if actual_item else None
                            ),
                            planned_weight_kg=planned_item.weight_kg if planned_item else None,
                            planned_reps=planned_item.reps if planned_item else None,
                            target_rpe_min=target_rpe[0],
                            target_rpe_max=target_rpe[1],
                            actual_weight_kg=actual_item.weight_kg if actual_item else None,
                            actual_reps=actual_item.reps if actual_item else None,
                            actual_rpe_min=actual_rpe[0],
                            actual_rpe_max=actual_rpe[1],
                            status=row.status.lower(),
                            notes=prescription_notes(planned_item, actual_item, row.notes),
                        )
                    )
                    set_number += 1

        db.commit()
        print(f"Imported {len(rows)} confirmed history rows from {source_path}.")


def read_rows(source_path: Path) -> list[HistoryRow]:
    with source_path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        required = {
            "date", "week", "training_day", "exercise_variation",
            "planned_weight_reps", "target_rpe", "actual_weight_reps",
            "actual_rpe", "status", "notes",
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"History CSV is missing columns: {', '.join(sorted(missing))}")
        rows = []
        for raw in reader:
            week_match = re.fullmatch(r"W(\d+)", raw["week"].strip(), re.IGNORECASE)
            if week_match is None:
                raise ValueError(f"Invalid week value: {raw['week']!r}")
            rows.append(
                HistoryRow(
                    date=date.fromisoformat(raw["date"]) if raw["date"].strip() else None,
                    week_number=int(week_match.group(1)),
                    training_day=raw["training_day"].strip(),
                    exercise=raw["exercise_variation"].strip(),
                    planned=raw["planned_weight_reps"].strip(),
                    target_rpe=raw["target_rpe"].strip(),
                    actual=raw["actual_weight_reps"].strip(),
                    actual_rpe=raw["actual_rpe"].strip(),
                    status=normalize_status(raw["status"]),
                    notes=raw["notes"].strip(),
                )
            )
        return rows


def parse_prescriptions(value: str) -> list[Prescription]:
    if not value:
        return []
    prescriptions = []
    for source in re.split(r"\s*(?:->|\+)\s*", value):
        match = PRESCRIPTION_RE.search(source.replace("×", "x"))
        if match is None:
            continue
        weight = float(match["weight"])
        if match["weight_max"]:
            weight = None
        prescriptions.append(
            Prescription(
                weight_kg=weight,
                reps=int(match["reps"] or match["sets"]),
                sets=int(match["sets"] if match["reps"] else 1),
                source=source.strip(),
            )
        )
    expanded: list[Prescription] = []
    for prescription in prescriptions:
        expanded.extend(
            Prescription(prescription.weight_kg, prescription.reps, 1, prescription.source)
            for _ in range(prescription.sets)
        )
    return expanded


def parse_rpe_ranges(value: str) -> list[tuple[float | None, float | None]]:
    if not value:
        return []
    return [
        (float(match["min"]), float(match["max"] or match["min"]))
        for match in RPE_RE.finditer(value)
    ]


def ensure_exercises(db, rows: list[HistoryRow]) -> dict[str, Exercise]:
    names = {row.exercise for row in rows}
    existing = {
        exercise.name: exercise
        for exercise in db.scalars(select(Exercise).where(Exercise.name.in_(names))).all()
    }
    for name in names - existing.keys():
        existing[name] = Exercise(name=name, lift_type=lift_type_for(name))
        db.add(existing[name])
    db.flush()
    return existing


def clear_training_history(db) -> None:
    sessions = db.scalars(select(TrainingSession)).all()
    session_ids = [
        session.id
        for session in sessions
        if session.status != "planned"
        or session.training_block.name == "Imported real history"
        or (session.notes or "").startswith("Imported CSV:")
    ]
    if session_ids:
        db.execute(delete(VideoAttachment).where(VideoAttachment.session_id.in_(session_ids)))
        db.execute(delete(Set).where(Set.session_id.in_(session_ids)))
        db.execute(delete(TrainingSession).where(TrainingSession.id.in_(session_ids)))


def normalize_status(value: str) -> str:
    status = value.strip().lower()
    if status not in {"completed", "planned", "partial", "missed", "modified"}:
        raise ValueError(f"Unsupported history status: {value!r}")
    return status


def session_status(rows: list[HistoryRow]) -> str:
    statuses = {row.status for row in rows}
    if "partial" in statuses:
        return "partial"
    if "planned" in statuses:
        return "planned"
    if "missed" in statuses:
        return "missed"
    if "modified" in statuses:
        return "modified"
    return "completed"


def session_type(rows: list[HistoryRow]) -> str:
    names = list(dict.fromkeys(row.exercise for row in rows))
    return names[0] if len(names) == 1 else "Mixed training"


def join_notes(rows: list[HistoryRow]) -> str | None:
    notes = [row.notes for row in rows if row.notes]
    return " ".join(dict.fromkeys(notes)) or None


def imported_notes(notes: str | None) -> str:
    return f"Imported CSV: {notes}" if notes else "Imported CSV"


def prescription_notes(
    planned: Prescription | None, actual: Prescription | None, notes: str
) -> str | None:
    details = []
    if planned and planned.weight_kg is None:
        details.append(f"Planned prescription: {planned.source}")
    if actual and actual.weight_kg is None:
        details.append(f"Actual prescription: {actual.source}")
    if notes:
        details.append(notes)
    return " ".join(details) or None


def lift_type_for(name: str) -> str:
    lowered = name.lower()
    if "bench" in lowered or "press" in lowered:
        return "bench"
    if "deadlift" in lowered:
        return "deadlift"
    if "squat" in lowered:
        return "squat"
    return "other"


def main() -> None:
    parser = argparse.ArgumentParser(description="Import confirmed LiftLab training history CSV.")
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    import_history(args.source)


if __name__ == "__main__":
    main()
