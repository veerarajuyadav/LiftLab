"""Deterministic evidence contract, registry builder, and provenance reconstruction."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .intent import IntentClassification


@dataclass(frozen=True)
class EvidenceItem:
    evidence_id: str
    statement: str
    source: str
    data_state: str
    source_reference: str
    confidence: str
    timestamp: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvidenceRegistry:
    def __init__(self, items: list[EvidenceItem] | None = None) -> None:
        self.items: list[EvidenceItem] = items or []
        self._by_id: dict[str, EvidenceItem] = {item.evidence_id: item for item in self.items}

    def get(self, evidence_id: str) -> EvidenceItem | None:
        return self._by_id.get(evidence_id)

    def ids(self) -> list[str]:
        return [item.evidence_id for item in self.items]

    def prompt_view(self) -> list[dict[str, Any]]:
        return [
            {
                "evidence_id": item.evidence_id,
                "statement": item.statement,
                "source": item.source,
                "data_state": item.data_state,
                "timestamp": item.timestamp,
            }
            for item in self.items
        ]


def build_evidence_registry(
    context: dict[str, Any],
    classification: IntentClassification,
    tool_results: dict[str, Any],
) -> EvidenceRegistry:
    items: list[EvidenceItem] = []
    counter = 1

    def add(
        *,
        statement: str,
        source: str,
        data_state: str,
        source_reference: str,
        confidence: str,
        timestamp: str | None = None,
    ) -> None:
        nonlocal counter
        items.append(
            EvidenceItem(
                evidence_id=f"E{counter}",
                statement=statement,
                source=source,
                data_state=data_state,
                source_reference=source_reference,
                confidence=confidence,
                timestamp=timestamp,
            )
        )
        counter += 1

    training = context.get("current_training", {})
    performance = training.get("performance", {})
    lifts = [classification.relevant_lift] if classification.relevant_lift else ["squat", "bench", "deadlift"]
    categories = set(classification.required_evidence_categories)

    if "performance" in categories or "rpe" in categories or "e1rm" in categories or "training_history" in categories:
        for lift in lifts:
            perf = performance.get(lift, {})
            recent_sets = perf.get("recent_sets", [])
            if recent_sets:
                latest = recent_sets[-1]
                weight = latest.get("weight_kg")
                reps = latest.get("reps")
                date_str = latest.get("date")
                if weight is not None and reps is not None:
                    add(
                        statement=f"Latest recorded {lift} set: {weight} kg x {reps} reps.",
                        source="FACT",
                        data_state="MEASURED",
                        source_reference=f"training_history:{lift}",
                        confidence="HIGH",
                        timestamp=date_str,
                    )
                if "rpe" in categories or classification.intent in {"STRENGTH_LOOKUP", "PERFORMANCE_ANALYSIS"}:
                    reported_rpe = latest.get("reported_rpe")
                    target_rpe = latest.get("target_rpe")
                    if reported_rpe is not None:
                        add(
                            statement=f"Last athlete-reported {lift} RPE was {reported_rpe}.",
                            source="ATHLETE_REPORTED",
                            data_state="REPORTED",
                            source_reference=f"training_history:{lift}:rpe",
                            confidence="HIGH",
                            timestamp=date_str,
                        )
                    else:
                        add(
                            statement=f"No athlete-reported {lift} RPE is recorded for the latest set.",
                            source="FACT",
                            data_state="UNAVAILABLE",
                            source_reference=f"training_history:{lift}:rpe",
                            confidence="HIGH",
                            timestamp=date_str,
                        )
                    if target_rpe is not None:
                        add(
                            statement=f"Programmed target {lift} RPE on the latest set was {target_rpe}.",
                            source="FACT",
                            data_state="MEASURED",
                            source_reference=f"training_history:{lift}:target_rpe",
                            confidence="HIGH",
                            timestamp=date_str,
                        )
            if "e1rm" in categories or classification.intent in {"STRENGTH_LOOKUP", "PROGRESSION_ANALYSIS", "GOAL_PLANNING", "PERFORMANCE_ANALYSIS"}:
                best_e1rm = perf.get("best_recent_e1rm")
                if best_e1rm is not None:
                    add(
                        statement=f"Calculated recent {lift} e1RM is {best_e1rm} kg.",
                        source="CALCULATED",
                        data_state="CALCULATED",
                        source_reference=f"athlete_state:performance:{lift}:e1rm",
                        confidence="MODERATE",
                    )
                if classification.intent == "STRENGTH_LOOKUP":
                    add(
                        statement="No validated true 1RM is recorded in LiftLab.",
                        source="FACT",
                        data_state="UNAVAILABLE",
                        source_reference="athlete_state:data_quality:validated_1rm",
                        confidence="HIGH",
                    )

    if "trend" in categories or "plateau" in categories:
        plateau_map = context.get("plateau", {})
        for lift in lifts:
            perf = performance.get(lift, {})
            trend = perf.get("trend")
            if trend:
                add(
                    statement=f"{lift.capitalize()} performance trend is classified as {trend}.",
                    source="CALCULATED",
                    data_state="CALCULATED",
                    source_reference=f"athlete_state:performance:{lift}:trend",
                    confidence="MODERATE",
                )
            plateau = plateau_map.get(lift, {})
            if plateau.get("status"):
                add(
                    statement=f"{lift.capitalize()} plateau status is {plateau['status']}.",
                    source="CALCULATED",
                    data_state="CALCULATED" if plateau["status"] != "INSUFFICIENT_DATA" else "UNAVAILABLE",
                    source_reference=f"athlete_state:plateau:{lift}",
                    confidence="MODERATE",
                )

    if "phase" in categories or "program" in categories or "training_load" in categories:
        phase = training.get("phase") or {}
        if phase.get("block_name"):
            add(
                statement=f"Current training block is {phase['block_name']} (Week {phase.get('week_number')} of {phase.get('total_weeks')}).",
                source="FACT",
                data_state="MEASURED",
                source_reference="athlete_state:training_phase",
                confidence="HIGH",
            )
        load = training.get("load") or {}
        if load.get("last_7d_sessions") is not None:
            add(
                statement=f"Last 7 days recorded {load['last_7d_sessions']} training sessions ({load.get('last_7d_volume_kg')} kg volume).",
                source="FACT",
                data_state="MEASURED",
                source_reference="athlete_state:training_load",
                confidence="HIGH",
            )

    if "recovery" in categories:
        recovery = context.get("recovery", {})
        if recovery.get("status") == "INSUFFICIENT_DATA":
            add(
                statement="No recovery check-ins or sleep logs are recorded in the last 7 days.",
                source="FACT",
                data_state="UNAVAILABLE",
                source_reference="athlete_state:recovery",
                confidence="HIGH",
            )
        else:
            sleep_avg = (recovery.get("sleep") or {}).get("average_hours")
            if sleep_avg is not None:
                add(
                    statement=f"Athlete-reported 7-day average sleep is {sleep_avg} hours.",
                    source="ATHLETE_REPORTED",
                    data_state="REPORTED",
                    source_reference="athlete_state:recovery:sleep",
                    confidence="MODERATE",
                )
            pain = recovery.get("pain") or {}
            if pain.get("present_count", 0) > 0:
                add(
                    statement=f"Athlete reported pain in {pain['present_count']} recent recovery check-in(s).",
                    source="ATHLETE_REPORTED",
                    data_state="REPORTED",
                    source_reference="athlete_state:recovery:pain",
                    confidence="HIGH",
                )

    if "video" in categories:
        recent_videos = [
            video for video in (context.get("video_context", {}).get("recent") or [])
            if not classification.relevant_lift or video.get("lift") == classification.relevant_lift
        ][:2]
        if not recent_videos:
            add(
                statement="No recent analyzed video is available for this lift.",
                source="FACT",
                data_state="UNAVAILABLE",
                source_reference="athlete_state:video_context",
                confidence="HIGH",
            )
        for video in recent_videos:
            vid_id = video.get("video_id")
            quality = video.get("quality")
            camera = video.get("camera_view")
            findings = video.get("findings") or []
            finding_text = findings[0].get("message") if findings else "no stored observations"
            add(
                statement=f"Video {vid_id} ({video.get('lift')}) has {quality} quality, {camera} camera view, and finding: {finding_text}.",
                source="OBSERVED",
                data_state="MEASURED" if quality in {"RELIABLE", "LIMITED"} else "UNAVAILABLE",
                source_reference=f"video:{vid_id}",
                confidence="MODERATE" if quality == "RELIABLE" else "LIMITED",
            )

    if "baseline" in categories and classification.relevant_lift:
        baseline = (context.get("baseline") or {}).get(classification.relevant_lift, {})
        if baseline:
            add(
                statement=f"Personal baseline for {classification.relevant_lift} is {baseline.get('data_state')} ({baseline.get('sample_count', 0)} reliable videos).",
                source="CALCULATED",
                data_state=baseline.get("data_state") if baseline.get("data_state") in {"UNAVAILABLE"} else "CALCULATED",
                source_reference=f"athlete_state:baseline:{classification.relevant_lift}",
                confidence="MODERATE",
            )

    if "goals" in categories:
        goals = (context.get("profile") or {}).get("goals") or {}
        if goals.get("data_state") == "UNAVAILABLE":
            add(
                statement="No athlete competition date or target goal is stored in LiftLab.",
                source="FACT",
                data_state="UNAVAILABLE",
                source_reference="athlete_state:profile:goals",
                confidence="HIGH",
            )

    if "interventions" in categories:
        interventions = tool_results.get("get_previous_interventions") or []
        if interventions:
            latest_int = interventions[-1]
            add(
                statement=f"Previous coaching intervention: {latest_int.get('issue')} -> {latest_int.get('recommendation')} ({latest_int.get('status')}).",
                source="FACT",
                data_state="MEASURED",
                source_reference=f"professional_coaching:{latest_int.get('video_id')}",
                confidence="HIGH",
            )

    return EvidenceRegistry(items)


def reconstruct_evidence(
    parsed_response: dict[str, Any],
    registry: EvidenceRegistry,
) -> tuple[dict[str, Any], list[str]]:
    """Reconstruct evidence items deterministically from registry IDs."""
    unknown_ids: list[str] = []
    reconstructed: list[dict[str, Any]] = []
    for raw_item in parsed_response.get("evidence", []):
        if not isinstance(raw_item, dict):
            reconstructed.append(raw_item)
            continue
        evidence_id = raw_item.get("evidence_id")
        if isinstance(evidence_id, str) and evidence_id.strip():
            item = registry.get(evidence_id.strip())
            if item is None:
                unknown_ids.append(f"UNKNOWN_EVIDENCE_ID: {evidence_id.strip()}")
                continue
            reconstructed_item = item.as_dict()
            if isinstance(raw_item.get("explanation"), str) and raw_item["explanation"].strip():
                reconstructed_item["explanation"] = raw_item["explanation"].strip()
            if isinstance(raw_item.get("relevance"), str) and raw_item["relevance"].strip():
                reconstructed_item["relevance"] = raw_item["relevance"].strip()
            reconstructed.append(reconstructed_item)
        else:
            reconstructed.append(raw_item)
    updated = dict(parsed_response)
    updated["evidence"] = reconstructed
    return updated, unknown_ids
