from typing import Any

from .errors import AnalysisError
from .models import FrameObservation, Landmark

LANDMARK_NAMES = (
    "left_shoulder",
    "right_shoulder",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_heel",
    "right_heel",
    "left_foot_index",
    "right_foot_index",
)


class PoseDetector:
    def __init__(self) -> None:
        try:
            import mediapipe as mp
        except ImportError as error:
            raise AnalysisError(
                "MediaPipe is not installed. Install backend requirements before processing videos."
            ) from error

        self._cv2 = self._load_cv2()
        self._pose = mp.solutions.pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmark_enum = mp.solutions.pose.PoseLandmark

    @staticmethod
    def _load_cv2() -> Any:
        try:
            import cv2
        except ImportError as error:
            raise AnalysisError(
                "OpenCV is not installed. Install backend requirements before processing videos."
            ) from error
        return cv2

    def detect(self, frame: Any, frame_index: int, timestamp_seconds: float) -> FrameObservation:
        rgb_frame = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
        result = self._pose.process(rgb_frame)
        landmarks: dict[str, Landmark] = {}
        if result.pose_landmarks:
            for name in LANDMARK_NAMES:
                landmark = result.pose_landmarks.landmark[
                    getattr(self._landmark_enum, name.upper())
                ]
                landmarks[name] = Landmark(
                    x=float(landmark.x),
                    y=float(landmark.y),
                    z=float(landmark.z),
                    visibility=float(landmark.visibility),
                )

        confidence = (
            sum(landmarks.get(name, Landmark(0.0, 0.0, 0.0, 0.0)).visibility for name in LANDMARK_NAMES)
            / len(LANDMARK_NAMES)
            if landmarks
            else None
        )
        return FrameObservation(
            frame_index=frame_index,
            timestamp_seconds=timestamp_seconds,
            landmarks=landmarks,
            pose_confidence=confidence,
        )

    def close(self) -> None:
        self._pose.close()

    def __enter__(self) -> "PoseDetector":
        return self

    def __exit__(self, _type: Any, _value: Any, _traceback: Any) -> None:
        self.close()
