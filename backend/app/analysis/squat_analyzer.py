import json
import time
from dataclasses import replace
from pathlib import Path

from .errors import AnalysisError
from .metrics import analyze_squat
from .models import FrameObservation, SquatAnalysis
from .pose_detector import PoseDetector
from .video_processor import iter_video_frames, open_video


def analyze_squat_video(
    video_path: Path,
) -> tuple[object, list[FrameObservation], SquatAnalysis]:
    started_at = time.perf_counter()
    capture, metadata = open_video(video_path)
    observations: list[FrameObservation] = []
    try:
        with PoseDetector() as detector:
            for frame_index, timestamp, frame in iter_video_frames(capture, metadata):
                observations.append(detector.detect(frame, frame_index, timestamp))
    except AnalysisError:
        raise
    except Exception as error:
        raise AnalysisError(f"Pose detection failed: {error}") from error

    if not observations:
        raise AnalysisError("The video contained no frames that could be analyzed.")
    analysis = analyze_squat(observations, metadata.fps)
    return metadata, observations, replace(
        analysis,
        processing_time_seconds=time.perf_counter() - started_at,
    )


def landmarks_json(observation: FrameObservation) -> str:
    return json.dumps(
        {
            name: {
                "x": point.x,
                "y": point.y,
                "z": point.z,
                "visibility": point.visibility,
            }
            for name, point in observation.landmarks.items()
        },
        separators=(",", ":"),
    )
