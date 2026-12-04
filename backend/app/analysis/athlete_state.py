"""Deterministic athlete-state and future-coach context aggregation."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from statistics import mean
from typing import Any, Iterable, Optional

RECOVERY_THRESHOLDS = {
    "good_sleep_hours": 7.0,
    "good_readiness": 7.0,
    "good_soreness_max": 4.0,
    "good_stress_max": 5.0,
    "minimum_checkins_for_trend": 3,
    "performance_sessions_for_trend": 3,
    "plateau_sessions": 4,
}

AVAILABLE = "AVAILABLE"
LIMITED = "LIMITED"
INSUFFICIENT = "INSUFFICIENT"
UNAVAILABLE = "UNAVAILABLE"


def _values(items: Iterable[Any], field: str) -> list[float]:
    return [
        float(value)
        for item in items
        if (value := getattr(item, field, None)) is not None
    ]


def _average(items: Iterable[Any], field: str) -> Optional[float]:
    values = _values(items, field)
    return round(mean(values), 2) if values else None


def _trend(values: list[float]) -> str:
    if len(values) < 2:
        return "INSUFFICIENT_DATA"
    if values[-1] > values[0] * 1.05:
        return "INCREASING"
    if values[-1] < values[0] * 0.95:
        return "DECREASING"
    return "STABLE"


def _quality(count: int, minimum: int = 1) -> str:
    if count == 0:
        return UNAVAILABLE
    if count < minimum:
        return LIMITED
    return AVAILABLE


def summarize_recovery(
    check_ins: list[Any],
    *,
    as_of: Optional[date] = None,
) -> dict[str, Any]:
    """Summarize reported recovery without presenting it as medical assessment."""
    today = as_of or date.today()
    recent = [
        item for item in check_ins
        if item.check_in_date >= today - timedelta(days=6) and item.check_in_date <= today
    ]
    ordered = sorted(recent, key=lambda item: item.check_in_date)
    if not ordered:
        return {
            "status": "INSUFFICIENT_DATA",
            "classification_basis": "No recovery check-ins were recorded in the last 7 days.",
            "window_days": 7,
            "check_in_count": 0,
            "adherence": 0.0,
            "sleep": {"average_hours": None, "average_quality": None, "trend": "INSUFFICIENT_DATA", "data_state": UNAVAILABLE},
            "readiness": {"average": None, "data_state": UNAVAILABLE},
            "soreness": {"average": None, "data_state": UNAVAILABLE},
            "energy": {"average": None, "data_state": UNAVAILABLE},
            "stress": {"average": None, "data_state": UNAVAILABLE},
            "motivation": {"average": None, "data_state": UNAVAILABLE},
            "pain": {"present_count": 0, "trend": "INSUFFICIENT_DATA", "data_state": UNAVAILABLE},
        }

    sleep_hours = _values(ordered, "sleep_hours")
    sleep_quality = _values(ordered, "sleep_quality")
    readiness = _values(ordered, "readiness")
    soreness = _values(ordered, "soreness")
    energy = _values(ordered, "energy")
    stress = _values(ordered, "stress")
    motivation = _values(ordered, "motivation")
    pain_items = [item for item in ordered if item.pain_present]
    good_signals = [
        _average(ordered, "sleep_hours") is not None
        and _average(ordered, "sleep_hours") >= RECOVERY_THRESHOLDS["good_sleep_hours"],
        _average(ordered, "readiness") is not None
        and _average(ordered, "readiness") >= RECOVERY_THRESHOLDS["good_readiness"],
        _average(ordered, "soreness") is None
        or _average(ordered, "soreness") <= RECOVERY_THRESHOLDS["good_soreness_max"],
        _average(ordered, "stress") is None
        or _average(ordered, "stress") <= RECOVERY_THRESHOLDS["good_stress_max"],
    ]
    degraded_signals = [
        _average(ordered, "sleep_hours") is not None
        and _average(ordered, "sleep_hours") < 6.0,
        _average(ordered, "readiness") is not None
        and _average(ordered, "readiness") < 5.0,
        _average(ordered, "soreness") is not None
        and _average(ordered, "soreness") >= 7.0,
        _average(ordered, "stress") is not None
        and _average(ordered, "stress") >= 8.0,
    ]
    if len(degraded_signals) >= 2 and sum(degraded_signals) >= 2:
        status = "POOR"
    elif sum(good_signals) >= 3 and not any(degraded_signals):
        status = "GOOD"
    else:
        status = "MODERATE"
    return {
        "status": status,
        "classification_basis": "Training-readiness heuristic from athlete-reported check-ins; not medically validated.",
        "window_days": 7,
        "check_in_count": len(ordered),
        "adherence": round(len(ordered) / 7, 2),
        "sleep": {
            "average_hours": round(mean(sleep_hours), 2) if sleep_hours else None,
            "average_quality": round(mean(sleep_quality), 2) if sleep_quality else None,
            "trend": _trend(sleep_hours),
            "data_state": _quality(len(sleep_hours), 3),
        },
        "readiness": {"average": round(mean(readiness), 2) if readiness else None, "data_state": _quality(len(readiness), 3)},
        "soreness": {"average": round(mean(soreness), 2) if soreness else None, "data_state": _quality(len(soreness), 3)},
        "energy": {"average": round(mean(energy), 2) if energy else None, "data_state": _quality(len(energy), 3)},
        "stress": {"average": round(mean(stress), 2) if stress else None, "data_state": _quality(len(stress), 3)},
        "motivation": {"average": round(mean(motivation), 2) if motivation else None, "data_state": _quality(len(motivation), 3)},
        "pain": {
            "present_count": len(pain_items),
            "trend": _trend([float(item.pain_severity) for item in pain_items if item.pain_severity is not None]),
            "data_state": _quality(len(ordered), 2),
            "athlete_reported": True,
        },
    }


def _e1rm(weight: Optional[float], reps: Optional[int]) -> Optional[float]:
    if weight is None or reps is None or reps < 1 or reps > 10:
        return None
    return round(weight * (1 + reps / 30), 2)


def summarize_training_load(sessions: list[Any], *, as_of: Optional[date] = None) -> dict[str, Any]:
    today = as_of or date.today()
    windows: dict[int, list[Any]] = {}
    result: dict[str, Any] = {}
    for window in (7, 14):
        start = today - timedelta(days=window - 1)
        window_sessions = [item for item in sessions if item.date and start <= item.date <= today]
        windows[window] = window_sessions
        sets = [training_set for session in window_sessions for training_set in session.sets]
        actual_sets = [
            item for item in sets
            if item.actual_weight_kg is not None and item.actual_reps is not None
        ]
        lifts = defaultdict(int)
        for item in actual_sets:
            lifts[item.exercise.lift_type] += 1
        result[f"last_{window}_days"] = {
            "sessions": len(window_sessions),
            "hard_sets": sum(
                1 for item in actual_sets
                if item.actual_rpe_min is not None and item.actual_rpe_min >= 8
            ),
            "total_reps": sum(item.actual_reps for item in actual_sets),
            "estimated_tonnage_kg": round(
                sum(item.actual_weight_kg * item.actual_reps for item in actual_sets), 2
            ) if actual_sets else None,
            "lift_exposures": dict(lifts),
            "recent_rpe": round(mean([
                (item.actual_rpe_min + (item.actual_rpe_max or item.actual_rpe_min)) / 2
                for item in actual_sets if item.actual_rpe_min is not None
            ]), 2) if any(item.actual_rpe_min is not None for item in actual_sets) else None,
            "intensity_distribution": {
                "rpe_6_or_less": sum(
                    1 for item in actual_sets
                    if item.actual_rpe_min is not None and item.actual_rpe_min <= 6
                ),
                "rpe_7": sum(
                    1 for item in actual_sets
                    if item.actual_rpe_min is not None and 6 < item.actual_rpe_min < 8
                ),
                "rpe_8_plus": sum(
                    1 for item in actual_sets
                    if item.actual_rpe_min is not None and item.actual_rpe_min >= 8
                ),
                "unreported": sum(1 for item in actual_sets if item.actual_rpe_min is None),
            },
            "data_state": _quality(len(window_sessions)),
        }
    current_sets = [
        training_set for session in windows[7] for training_set in session.sets
        if training_set.actual_weight_kg is not None and training_set.actual_reps is not None
    ]
    prior_sets = [
        training_set for session in windows[14]
        if not session.date or session.date < today - timedelta(days=6)
        for training_set in session.sets
        if training_set.actual_weight_kg is not None and training_set.actual_reps is not None
    ]
    current_volume = sum(item.actual_weight_kg * item.actual_reps for item in current_sets)
    prior_volume = sum(item.actual_weight_kg * item.actual_reps for item in prior_sets)
    result["volume_trend"] = (
        "INCREASING" if current_volume > prior_volume * 1.05
        else "DECREASING" if prior_volume and current_volume < prior_volume * 0.95
        else "STABLE" if prior_volume else "INSUFFICIENT_DATA"
    )
    result["frequency_trend"] = (
        "INCREASING" if len(windows[7]) > sum(
            1 for session in windows[14]
            if session.date and session.date < today - timedelta(days=6)
        )
        else "INSUFFICIENT_DATA" if not prior_sets
        else "STABLE"
    )
    return result


def summarize_performance(sessions: list[Any]) -> dict[str, Any]:
    by_lift: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for session in sorted(sessions, key=lambda item: item.date or date.min):
        for item in session.sets:
            if item.exercise.lift_type not in {"squat", "bench", "deadlift"}:
                continue
            e1rm = _e1rm(item.actual_weight_kg, item.actual_reps)
            if item.actual_weight_kg is None and e1rm is None:
                continue
            by_lift[item.exercise.lift_type].append({
                "date": session.date.isoformat() if session.date else None,
                "load_kg": item.actual_weight_kg,
                "reps": item.actual_reps,
                "reported_rpe": (
                    (item.actual_rpe_min + (item.actual_rpe_max or item.actual_rpe_min)) / 2
                    if item.actual_rpe_min is not None else None
                ),
                "e1rm": e1rm,
                "source_set_id": item.id,
                "provenance": "CALCULATED" if e1rm is not None else "MEASURED",
                "confidence": "Moderate" if e1rm is not None else "Limited",
            })
    output: dict[str, Any] = {}
    for lift in ("squat", "bench", "deadlift"):
        rows = by_lift[lift]
        e1rms = [row["e1rm"] for row in rows if row["e1rm"] is not None]
        output[lift] = {
            "recent_sets": rows[-10:],
            "best_recent_e1rm": max(e1rms) if e1rms else None,
            "trend": _trend(e1rms[-5:]),
            "consistency": round(len(e1rms) / len(rows), 2) if rows else None,
            "data_state": _quality(len(rows), RECOVERY_THRESHOLDS["performance_sessions_for_trend"]),
        }
    return output


def detect_plateaus(performance: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for lift, data in performance.items():
        rows = data["recent_sets"]
        e1rms = [row["e1rm"] for row in rows if row["e1rm"] is not None]
        if len(e1rms) < RECOVERY_THRESHOLDS["plateau_sessions"]:
            result[lift] = {
                "status": "INSUFFICIENT_DATA",
                "evidence": ["Fewer than 4 usable comparable sets are available."],
                "confidence": "Low",
            }
            continue
        change = e1rms[-1] - e1rms[-4]
        rpes = [row["reported_rpe"] for row in rows[-4:] if row["reported_rpe"] is not None]
        if abs(change) <= max(2.5, e1rms[-4] * 0.02):
            result[lift] = {
                "status": "POSSIBLE_PLATEAU",
                "evidence": ["Estimated strength was approximately flat across the latest four usable sets."],
                "confidence": "Moderate",
                "e1rm_change": round(change, 2),
                "rpe_change": round(rpes[-1] - rpes[0], 2) if len(rpes) >= 2 else None,
            }
        else:
            result[lift] = {
                "status": "NO_PLATEAU",
                "evidence": ["Estimated strength changed beyond the conservative plateau band."],
                "confidence": "Moderate",
                "e1rm_change": round(change, 2),
            }
    return result


def relative_lift_status(performance: dict[str, Any]) -> dict[str, Any]:
    available = {
        lift: data["best_recent_e1rm"]
        for lift, data in performance.items()
        if data["best_recent_e1rm"] is not None
    }
    if len(available) < 2:
        return {lift: {"status": "INSUFFICIENT_DATA", "provenance": "UNAVAILABLE"} for lift in performance}
    return {
        lift: {
            "status": (
                "INSUFFICIENT_DATA" if data["best_recent_e1rm"] is None
                else "RELATIVE_PROGRESS" if data["trend"] == "INCREASING"
                else "RELATIVE_DECLINE" if data["trend"] == "DECREASING"
                else "RELATIVE_STAGNATION"
            ),
            "provenance": "UNAVAILABLE" if data["best_recent_e1rm"] is None else "CALCULATED",
            "comparison_scope": "Athlete-specific recent e1RM trend; not a universal strength standard.",
        }
        for lift, data in performance.items()
    }


def training_phase_context(
    sessions: list[Any],
    athlete: Any,
    *,
    as_of: Optional[date] = None,
) -> dict[str, Any]:
    dated = [item for item in sessions if item.date]
    current = max(dated, key=lambda item: item.date) if dated else None
    block = current.training_block if current else None
    competition_date = getattr(athlete, "competition_date", None)
    days_until = (competition_date - (as_of or date.today())).days if competition_date else None
    if block is None:
        phase = "PHASE_UNKNOWN"
        data_state = UNAVAILABLE
    elif block.phase is None:
        phase = "PHASE_UNKNOWN"
        data_state = LIMITED
    else:
        phase = f"PHASE_{block.phase}"
        data_state = AVAILABLE
    return {
        "block": {"id": block.id if block else None, "name": block.name if block else None, "provenance": "MEASURED" if block else "UNAVAILABLE"},
        "phase": phase,
        "week": current.week_number if current else None,
        "week_position": (
            f"{current.week_number} of {block.total_weeks}"
            if current and block else None
        ),
        "days_until_competition": days_until,
        "competition_proximity": "AVAILABLE" if competition_date else "UNAVAILABLE",
        "data_state": data_state,
    }


def build_athlete_state(
    athlete: Any,
    sessions: list[Any],
    check_ins: list[Any],
    videos: list[Any],
    *,
    as_of: Optional[date] = None,
) -> dict[str, Any]:
    performance = summarize_performance(sessions)
    recent_videos = []
    for video in sorted(
        videos,
        key=lambda item: item.uploaded_at.isoformat() if item.uploaded_at else "",
        reverse=True,
    )[:10]:
        analysis = video.analysis_result
        if analysis is None:
            continue
        recent_videos.append({
            "video_id": video.id,
            "filename": video.original_filename,
            "lift": video.lift_type,
            "quality": analysis.quality_status,
            "measurement_confidence": analysis.measurement_confidence,
            "camera_view": analysis.view_type,
            "findings": [
                {"category": item.category, "message": item.message, "provenance": "MEASURED"}
                for item in getattr(analysis, "observations", [])
            ],
            "data_state": AVAILABLE if analysis.quality_status == "RELIABLE" else LIMITED,
            "provenance": "MEASURED",
        })
    reliable_video_counts: dict[str, int] = defaultdict(int)
    for video in videos:
        analysis = video.analysis_result
        if analysis is not None and analysis.quality_status == "RELIABLE":
            reliable_video_counts[video.lift_type or "unknown"] += 1
    baseline = {
        lift: {
            "sample_count": reliable_video_counts.get(lift, 0),
            "data_state": (
                AVAILABLE if reliable_video_counts.get(lift, 0) >= 3
                else LIMITED if reliable_video_counts.get(lift, 0) > 0
                else UNAVAILABLE
            ),
            "provenance": "CALCULATED",
            "note": "Sample availability only; detailed personal baseline metrics remain served by the existing baseline endpoint.",
        }
        for lift in ("squat", "bench", "deadlift")
    }
    recovery = summarize_recovery(check_ins, as_of=as_of)
    return {
        "profile": {
            "id": athlete.id,
            "name": athlete.name,
            "experience_level": athlete.experience_level,
            "bodyweight_kg": athlete.bodyweight,
            "weight_class": athlete.weight_class,
            "goals": {
                "primary": athlete.primary_goal,
                "secondary": athlete.secondary_goal,
                "target_lift": athlete.target_lift,
                "target_value": athlete.target_value,
                "target_date": athlete.target_date.isoformat() if athlete.target_date else None,
                "competition_date": athlete.competition_date.isoformat() if athlete.competition_date else None,
                "target_weight_class": athlete.target_weight_class,
                "data_state": AVAILABLE if athlete.primary_goal or athlete.target_lift else UNAVAILABLE,
                "provenance": "ATHLETE_REPORTED",
            },
        },
        "recovery": recovery,
        "training_load": summarize_training_load(sessions, as_of=as_of),
        "performance": performance,
        "baseline": baseline,
        "plateau": detect_plateaus(performance),
        "relative_lift_status": relative_lift_status(performance),
        "training_phase": training_phase_context(sessions, athlete, as_of=as_of),
        "video_context": {"recent": recent_videos, "data_state": _quality(len(recent_videos), 2)},
        "data_quality": {
            "recovery": recovery["status"],
            "performance": {
                lift: data["data_state"] for lift, data in performance.items()
            },
        },
    }


def build_coach_context(state: dict[str, Any]) -> dict[str, Any]:
    """Return a concise, provenance-preserving future-coach input object."""
    return {
        "context_version": "coach-context-v1",
        "profile": state["profile"],
        "current_training": {
            "phase": state["training_phase"],
            "load": state["training_load"],
            "performance": state["performance"],
        },
        "recovery": state["recovery"],
        "baseline": state["baseline"],
        "plateau": state["plateau"],
        "relative_lift_status": state["relative_lift_status"],
        "video_context": state["video_context"],
        "data_quality": state["data_quality"],
        "decision_boundary": "Context only. No automatic programming change or medical conclusion is generated.",
    }
