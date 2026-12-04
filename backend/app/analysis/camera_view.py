from dataclasses import dataclass
from statistics import median
from typing import Optional, Sequence

from .models import FrameObservation


MIN_LANDMARK_VISIBILITY = 0.60
MIN_EVIDENCE_FRAMES = 10
SIDE_WIDTH_RATIO_MAX = 0.22


@dataclass(frozen=True)
class CameraView:
    view: str
    confidence: Optional[float]
    evidence: str


def _point(observation: FrameObservation, name: str):
    point = observation.landmarks.get(name)
    if point is None or point.visibility < MIN_LANDMARK_VISIBILITY:
        return None
    return point


def _midpoint(first, second) -> tuple[float, float]:
    return ((first.x + second.x) / 2, (first.y + second.y) / 2)


def _distance(first, second) -> float:
    return ((first.x - second.x) ** 2 + (first.y - second.y) ** 2) ** 0.5


def _distance_xy(first: tuple[float, float], second: tuple[float, float]) -> float:
    return ((first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2) ** 0.5


def classify_camera_view(observations: Sequence[FrameObservation]) -> CameraView:
    ratios: list[float] = []
    for observation in observations:
        shoulder_left = _point(observation, "left_shoulder")
        shoulder_right = _point(observation, "right_shoulder")
        hip_left = _point(observation, "left_hip")
        hip_right = _point(observation, "right_hip")
        knee_left = _point(observation, "left_knee")
        knee_right = _point(observation, "right_knee")
        if not all((shoulder_left, shoulder_right, hip_left, hip_right, knee_left, knee_right)):
            continue
        torso_length = _distance_xy(
            _midpoint(shoulder_left, shoulder_right),
            _midpoint(hip_left, hip_right),
        )
        if torso_length <= 0:
            continue
        ratios.append(
            (
                _distance(shoulder_left, shoulder_right)
                + _distance(hip_left, hip_right)
                + _distance(knee_left, knee_right)
            ) / (3 * torso_length)
        )

    if len(ratios) < MIN_EVIDENCE_FRAMES:
        return CameraView(
            "UNKNOWN",
            None,
            "Insufficient bilateral orientation evidence across valid frames.",
        )

    width_ratio = median(ratios)
    if width_ratio <= SIDE_WIDTH_RATIO_MAX:
        confidence = min(0.95, 0.70 + (SIDE_WIDTH_RATIO_MAX - width_ratio))
        return CameraView(
            "SIDE",
            confidence,
            "Consistently narrow left-right landmark separation relative to torso length.",
        )
    return CameraView(
        "UNKNOWN",
        0.50,
        "Landmark geometry does not distinguish a side view from front/diagonal views reliably.",
    )
