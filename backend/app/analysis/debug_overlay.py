from pathlib import Path
from typing import Any, Optional

from .metrics import _average_joint_angle, _point, torso_angle
from .models import FrameObservation, RepMetrics, SquatAnalysis

SKELETON_EDGES = (
    ("left_shoulder", "left_hip"),
    ("right_shoulder", "right_hip"),
    ("left_hip", "left_knee"),
    ("right_hip", "right_knee"),
    ("left_knee", "left_ankle"),
    ("right_knee", "right_ankle"),
)


def _phase(frame_index: int, rep: RepMetrics) -> str:
    if frame_index < rep.start_frame:
        return "STANDING"
    if frame_index < rep.bottom_frame:
        return "DESCENT"
    if frame_index == rep.bottom_frame:
        return "BOTTOM"
    if frame_index <= rep.end_frame:
        return "ASCENT"
    return "STANDING"


def _active_rep(frame_index: int, reps: list[RepMetrics]) -> Optional[RepMetrics]:
    for rep in reps:
        if rep.start_frame <= frame_index <= rep.end_frame:
            return rep
    return None


def _pixel(point: Any, width: int, height: int) -> tuple[int, int]:
    return (int(point.x * width), int(point.y * height))


def _draw_text(cv2: Any, frame: Any, text: str, origin: tuple[int, int], color: tuple[int, int, int]) -> None:
    cv2.putText(
        frame,
        text,
        origin,
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        color,
        2,
        cv2.LINE_AA,
    )


def _annotate_frame(
    cv2: Any,
    frame: Any,
    observation: FrameObservation,
    analysis: SquatAnalysis,
) -> None:
    height, width = frame.shape[:2]
    visible_points = {
        name: _point(observation, name)
        for name in (
            "left_shoulder",
            "right_shoulder",
            "left_hip",
            "right_hip",
            "left_knee",
            "right_knee",
            "left_ankle",
            "right_ankle",
        )
    }
    for first_name, second_name in SKELETON_EDGES:
        first = visible_points[first_name]
        second = visible_points[second_name]
        if first is not None and second is not None:
            cv2.line(
                frame,
                _pixel(first, width, height),
                _pixel(second, width, height),
                (255, 190, 0),
                2,
            )
    for point in visible_points.values():
        if point is not None:
            cv2.circle(frame, _pixel(point, width, height), 5, (0, 220, 255), -1)

    active_rep = _active_rep(observation.frame_index, analysis.reps)
    if active_rep is None:
        return
    phase = _phase(observation.frame_index, active_rep)
    knee_angle = _average_joint_angle(observation, "hip", "knee", "ankle")
    hip_angle = _average_joint_angle(observation, "shoulder", "hip", "knee")
    torso = torso_angle(observation)
    lines = (
        f"Rep: {active_rep.rep_number}  Phase: {phase}",
        f"Knee angle: {knee_angle:.1f} deg" if knee_angle is not None else "Knee angle: unavailable",
        f"Hip angle: {hip_angle:.1f} deg" if hip_angle is not None else "Hip angle: unavailable",
        f"Torso inclination: {torso:.1f} deg" if torso is not None else "Torso inclination: unavailable",
        f"Frames: {active_rep.start_frame} / {active_rep.bottom_frame} / {active_rep.end_frame}",
    )
    for line_number, text in enumerate(lines):
        _draw_text(cv2, frame, text, (20, 35 + line_number * 28), (255, 255, 255))


def create_overlay(
    video_path: Path,
    observations: list[FrameObservation],
    analysis: SquatAnalysis,
    output_path: Path,
) -> Path:
    try:
        import cv2
    except ImportError as error:
        raise RuntimeError("OpenCV is required to create a debug overlay.") from error

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise RuntimeError("The video could not be opened for overlay rendering.")
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = float(capture.get(cv2.CAP_PROP_FPS))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height),
    )
    if not writer.isOpened():
        capture.release()
        raise RuntimeError("The debug overlay video could not be created.")
    try:
        for observation in observations:
            success, frame = capture.read()
            if not success:
                break
            _annotate_frame(cv2, frame, observation, analysis)
            writer.write(frame)
    finally:
        capture.release()
        writer.release()
    return output_path


def create_contact_sheet(
    overlay_path: Path,
    frame_indices: list[int],
    output_path: Path,
) -> Path:
    try:
        import cv2
    except ImportError as error:
        raise RuntimeError("OpenCV is required to create a debug contact sheet.") from error

    capture = cv2.VideoCapture(str(overlay_path))
    if not capture.isOpened():
        raise RuntimeError("The debug overlay could not be opened.")
    frames: list[Any] = []
    try:
        wanted = set(frame_indices)
        current_index = 0
        while wanted:
            success, frame = capture.read()
            if not success:
                break
            if current_index in wanted:
                frames.append((current_index, frame))
                wanted.remove(current_index)
            current_index += 1
    finally:
        capture.release()
    if not frames:
        raise RuntimeError("No requested overlay frames were available.")

    tile_width = 480
    tiles = []
    for frame_index, frame in frames:
        scale = tile_width / frame.shape[1]
        tile = cv2.resize(frame, (tile_width, int(frame.shape[0] * scale)))
        _draw_text(cv2, tile, f"Frame {frame_index}", (12, 28), (0, 255, 255))
        tiles.append(tile)
    while len(tiles) < len(frame_indices):
        tiles.append(tiles[-1].copy())
    rows = []
    for index in range(0, len(tiles), 2):
        row_tiles = tiles[index : index + 2]
        row_tiles += [row_tiles[-1].copy()] * (2 - len(row_tiles))
        rows.append(cv2.hconcat(row_tiles))
    sheet = cv2.vconcat(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output_path), sheet):
        raise RuntimeError("The debug contact sheet could not be written.")
    return output_path
