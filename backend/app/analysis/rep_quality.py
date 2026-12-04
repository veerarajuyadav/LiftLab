from collections.abc import Sequence


MIN_VALID_REP_CONFIDENCE = 0.65


def valid_reps(reps: Sequence[object]) -> list[object]:
    """Return persisted rep records that meet the shared evidence threshold."""
    return [
        rep
        for rep in reps
        if (getattr(rep, "confidence", None) or 0.0) >= MIN_VALID_REP_CONFIDENCE
    ]
