"""Evidence-gated coaching suggestions over persisted analysis evidence."""

from dataclasses import dataclass
from typing import Optional, Sequence

COACHING_VERSION = "evidence-coaching-v1"


@dataclass(frozen=True)
class Intervention:
    category: str
    pattern: str
    cue: str
    drill: str
    accessory: Optional[str]
    dosage: str
    reassessment_metric: str
    when_not_to_use: str


INTERVENTIONS = {
    "DEPTH_CONSISTENCY": Intervention(
        category="DEPTH_CONSISTENCY",
        pattern="within_video_depth_variation",
        cue="Control the descent and reproduce the same bottom position on every repetition.",
        drill="Paused squat with a consistent bottom position.",
        accessory="Tempo squat",
        dosage="1–3 sets of 2–4 reps at a controlled load.",
        reassessment_metric="On the next comparable squat video, check whether bottom knee-angle variation decreases across repetitions while maintaining the intended depth.",
        when_not_to_use="Do not use as a definitive depth-failure conclusion when camera orientation is UNKNOWN.",
    ),
    "TEMPO_CONTROL": Intervention(
        category="TEMPO_CONTROL",
        pattern="within_video_descent_variation",
        cue="Use a controlled, repeatable descent tempo across the set.",
        drill="Tempo squat with a consistent descent.",
        accessory=None,
        dosage="1–3 sets of 2–4 reps at a controlled load.",
        reassessment_metric="Rep-to-rep descent-duration variation",
        when_not_to_use="Do not infer fatigue or a physiological cause from tempo variation alone.",
    ),
}


@dataclass(frozen=True)
class CoachingRecommendation:
    source: str
    category: str
    evidence_level: str
    pattern: str
    summary: str
    cv_evidence: str
    user_evidence: Optional[str]
    combined_interpretation: str
    cue: str
    drill: str
    accessory: Optional[str]
    dosage: str
    reassessment_metric: str
    limitation: str
    status: str = "NOT_TESTED"


def intervention_status(before: Optional[float], after: Optional[float]) -> str:
    if before is None or after is None:
        return "INCONCLUSIVE"
    if after < before:
        return "IMPROVED"
    if after > before:
        return "WORSENED"
    return "UNCHANGED"


def _depth_recommendation(
    comparison: object,
    quality: str,
    view: str,
    user_observation: Optional[object],
) -> CoachingRecommendation:
    intervention = INTERVENTIONS["DEPTH_CONSISTENCY"]
    if quality == "LIMITED":
        level = "LIMITED"
    elif view == "SIDE":
        level = "SUPPORTED"
    else:
        level = "OBSERVATIONAL"
    source = "MIXED" if user_observation else "CV"
    limitation = (
        "Camera orientation is UNKNOWN, so LiftLab cannot independently confirm a true depth failure."
        if view == "UNKNOWN"
        else "This is a measurement-based pattern, not a diagnosis of its cause."
    )
    user_evidence = getattr(user_observation, "note", None)
    combined = (
        "The measured change is consistent with the athlete-reported depth inconsistency."
        if user_observation
        else "The measured change is an observed within-video variation; no athlete confirmation is present."
    )
    return CoachingRecommendation(
        source=source,
        category=intervention.category,
        evidence_level=level,
        pattern=intervention.pattern,
        summary=(
            f"Rep {comparison.rep_b} showed a meaningful change in the measured "
            f"bottom knee-angle pattern compared with Rep {comparison.rep_a} "
            f"({comparison.value_a:.2f}° to {comparison.value_b:.2f}°, "
            f"difference {comparison.difference:+.2f}°)."
        ),
        cv_evidence=(
            f"Rep {comparison.rep_b} showed a {comparison.difference:+.2f}° change "
            f"in bottom knee-angle measurement compared with Rep {comparison.rep_a}."
        ),
        user_evidence=user_evidence,
        combined_interpretation=combined,
        cue=intervention.cue,
        drill=intervention.drill,
        accessory=intervention.accessory,
        dosage=intervention.dosage,
        reassessment_metric=intervention.reassessment_metric,
        limitation=limitation,
    )


def _tempo_recommendation(
    comparison: object,
    quality: str,
) -> CoachingRecommendation:
    intervention = INTERVENTIONS["TEMPO_CONTROL"]
    level = "LIMITED" if quality == "LIMITED" else "SUPPORTED"
    return CoachingRecommendation(
        source="CV",
        category=intervention.category,
        evidence_level=level,
        pattern=intervention.pattern,
        summary=(
            f"Rep {comparison.rep_b} had a {abs(comparison.difference):.2f} s "
            "change in descent duration compared with the preceding repetition."
        ),
        cv_evidence=(
            f"Rep {comparison.rep_b} descent duration changed by "
            f"{comparison.difference:+.2f} s compared with Rep {comparison.rep_a}."
        ),
        user_evidence=None,
        combined_interpretation="The measured tempo change is an observed within-video variation.",
        cue=intervention.cue,
        drill=intervention.drill,
        accessory=intervention.accessory,
        dosage=intervention.dosage,
        reassessment_metric=intervention.reassessment_metric,
        limitation="Tempo variation is reported without inferring fatigue or cause.",
    )


def _user_only_depth_recommendation(quality: str) -> CoachingRecommendation:
    intervention = INTERVENTIONS["DEPTH_CONSISTENCY"]
    return CoachingRecommendation(
        source="USER",
        category=intervention.category,
        evidence_level="LIMITED" if quality == "LIMITED" else "OBSERVATIONAL",
        pattern="user_reported_depth_inconsistency",
        summary="The athlete marked a repetition as not reaching sufficient depth.",
        cv_evidence="No matching actionable CV variation was available.",
        user_evidence="The athlete marked a repetition as not reaching sufficient depth.",
        combined_interpretation="This recommendation is based on the athlete report only.",
        cue=intervention.cue,
        drill=intervention.drill,
        accessory=intervention.accessory,
        dosage=intervention.dosage,
        reassessment_metric=intervention.reassessment_metric,
        limitation="This is an athlete report and was not independently confirmed by CV measurements.",
    )


def generate_coaching(
    *,
    quality: Optional[str],
    view: Optional[str],
    comparisons: Sequence[object],
    user_confirmed: Sequence[object] = (),
) -> tuple[str, list[CoachingRecommendation], list[str]]:
    """Return at most one primary evidence-gated coaching recommendation."""
    if quality == "INSUFFICIENT" or quality is None:
        return "INSUFFICIENT", [], ["Insufficient video evidence for a reliable coaching conclusion."]

    meaningful = [item for item in comparisons if item.severity == "MEANINGFUL_VARIATION"]
    depth = next((item for item in meaningful if item.category == "DEPTH" and item.metric == "knee_angle_bottom"), None)
    tempo = next((item for item in meaningful if item.category == "TEMPO" and item.metric == "descent_duration_seconds"), None)
    confirmed_depth_observation = next(
        (item for item in user_confirmed if getattr(item, "category", None) == "DEPTH_INCONSISTENCY"),
        None,
    )
    confirmed_depth = confirmed_depth_observation is not None
    if depth is not None:
        return (
            "LIMITED" if quality == "LIMITED" else "OBSERVATIONAL" if view != "SIDE" else "SUPPORTED",
            [_depth_recommendation(depth, quality, view or "UNKNOWN", confirmed_depth_observation)],
            [],
        )
    if confirmed_depth:
        return (
            "LIMITED" if quality == "LIMITED" else "OBSERVATIONAL",
            [_user_only_depth_recommendation(quality)],
            ["The recommendation is based on an athlete report without matching actionable CV variation."],
        )
    if tempo is not None and quality != "LIMITED":
        return "SUPPORTED", [_tempo_recommendation(tempo, quality)], []
    limitations = ["No actionable within-video pattern met the coaching evidence gate."]
    if quality == "LIMITED":
        limitations.append("LIMITED analysis permits only low-risk observational guidance.")
    return "LIMITED" if quality == "LIMITED" else "OBSERVATIONAL", [], limitations
