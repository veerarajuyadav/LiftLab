from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .errors import AnalysisError
from .models import VideoMetadata


def _open_cv() -> Any:
    try:
        import cv2
    except ImportError as error:
        raise AnalysisError(
            "OpenCV is not installed. Install backend requirements before processing videos."
        ) from error
    return cv2


def open_video(path: Path) -> tuple[Any, VideoMetadata]:
    if not path.is_file():
        raise AnalysisError("The stored video file could not be found.")

    cv2 = _open_cv()
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        raise AnalysisError("The video could not be opened or decoded by OpenCV.")

    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    codec_value = int(capture.get(cv2.CAP_PROP_FOURCC))
    codec = "".join(
        chr((codec_value >> (8 * index)) & 0xFF)
        for index in range(4)
        if (codec_value >> (8 * index)) & 0xFF
    ) or None

    if width <= 0 or height <= 0:
        capture.release()
        raise AnalysisError("The video has no valid resolution metadata.")
    if fps <= 0:
        capture.release()
        raise AnalysisError("The video has no valid FPS metadata.")
    if frame_count <= 0:
        capture.release()
        raise AnalysisError("The video contains no readable frames.")

    return capture, VideoMetadata(
        width=width,
        height=height,
        fps=fps,
        frame_count=frame_count,
        duration_seconds=frame_count / fps,
        codec=codec,
    )


def iter_video_frames(capture: Any, metadata: VideoMetadata) -> Iterator[tuple[int, float, Any]]:
    try:
        for frame_index in range(metadata.frame_count):
            success, frame = capture.read()
            if not success:
                break
            yield frame_index, frame_index / metadata.fps, frame
    finally:
        capture.release()
