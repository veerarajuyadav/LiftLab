from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class AnalysisRequest:
    video_path: Path
    lift_type: str


@dataclass(frozen=True)
class AnalysisResult:
    """Placeholder contract for future pose, bar, velocity, and technique metrics."""

    rep_count: int | None = None
    depth: float | None = None
    bar_path: str | None = None
    mean_velocity: float | None = None
    peak_velocity: float | None = None
    technique_score: float | None = None
    rep_consistency: float | None = None


class AnalysisService(Protocol):
    def analyze(self, request: AnalysisRequest) -> AnalysisResult:
        """Analyze a video after a future computer-vision implementation exists."""
        ...
