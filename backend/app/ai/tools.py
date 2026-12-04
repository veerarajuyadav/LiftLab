"""Small, read-only tools exposed to the AI Coach."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class ToolTrace:
    tool: str
    arguments: dict[str, Any]
    result_summary: str


class CoachToolRegistry:
    def __init__(self, state: dict[str, Any], previous_interventions: list[dict[str, Any]]) -> None:
        self.state = state
        self.previous_interventions = previous_interventions
        self.traces: list[ToolTrace] = []
        self._tools: dict[str, Callable[[dict[str, Any]], Any]] = {
            "get_athlete_state": lambda _: state,
            "get_coach_context": lambda _: state,
            "get_recovery_summary": lambda _: state["recovery"],
            "get_recent_checkins": lambda _: {"data_state": state["recovery"]["status"]},
            "get_training_history": lambda _: state["training_load"],
            "get_recent_training": lambda _: state["training_load"],
            "get_training_load": lambda _: state["training_load"],
            "get_current_program": lambda _: state["training_phase"],
            "get_training_phase": lambda _: state["training_phase"],
            "get_lift_performance": self._lift_performance,
            "get_lift_trend": self._lift_performance,
            "get_plateau_status": self._plateau,
            "get_relative_lift_status": self._relative,
            "get_recent_rpe": self._recent_rpe,
            "get_recent_video_findings": self._video_findings,
            "get_personal_baseline": self._baseline,
            "get_previous_interventions": lambda _: previous_interventions,
        }

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> Any:
        if name not in self._tools:
            raise ValueError(f"Unknown coach tool: {name}")
        args = arguments or {}
        result = self._tools[name](args)
        self.traces.append(ToolTrace(
            tool=name,
            arguments=args,
            result_summary=self._summary(result),
        ))
        return result

    def available_tools(self) -> list[str]:
        return sorted(self._tools)

    def _lift_performance(self, arguments: dict[str, Any]) -> Any:
        return self.state["performance"].get(arguments.get("lift"), {"data_state": "UNAVAILABLE"})

    def _plateau(self, arguments: dict[str, Any]) -> Any:
        return self.state["plateau"].get(arguments.get("lift"), {"status": "INSUFFICIENT_DATA"})

    def _relative(self, arguments: dict[str, Any]) -> Any:
        return self.state["relative_lift_status"].get(arguments.get("lift"), {"status": "INSUFFICIENT_DATA"})

    def _recent_rpe(self, arguments: dict[str, Any]) -> Any:
        lift = self._lift_performance(arguments)
        return {
            "reported_rpe": [row["reported_rpe"] for row in lift.get("recent_sets", [])],
            "data_state": lift.get("data_state", "UNAVAILABLE"),
        }

    def _video_findings(self, arguments: dict[str, Any]) -> Any:
        lift = arguments.get("lift")
        return [
            item for item in self.state["video_context"]["recent"]
            if lift is None or item.get("lift") == lift
        ]

    def _baseline(self, arguments: dict[str, Any]) -> Any:
        return self.state["baseline"].get(arguments.get("lift"), {"data_state": "UNAVAILABLE"})

    @staticmethod
    def _summary(result: Any) -> str:
        if isinstance(result, dict):
            return f"object keys={sorted(result.keys())[:12]}"
        if isinstance(result, list):
            return f"list length={len(result)}"
        return str(result)[:160]
