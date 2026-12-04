import argparse
from pathlib import Path

from app.analysis.debug_overlay import create_contact_sheet, create_overlay
from app.analysis.squat_analyzer import analyze_squat_video


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a development squat landmark overlay.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--output", type=Path, default=Path("debug") / "squat-overlay.mp4")
    parser.add_argument("--contact-sheet", type=Path, default=None)
    args = parser.parse_args()

    metadata, observations, analysis = analyze_squat_video(args.video)
    output = create_overlay(args.video, observations, analysis, args.output)
    contact_sheet = args.contact_sheet or output.with_suffix(".jpg")
    create_contact_sheet(
        output,
        [
            frame
            for rep in analysis.reps
            for frame in (rep.start_frame, rep.bottom_frame, rep.end_frame)
        ],
        contact_sheet,
    )
    print(f"Video: {args.video.name}")
    print(f"FPS: {metadata.fps:.2f}")
    print(f"Frames: {metadata.frame_count}")
    print(f"Reps: {len(analysis.reps)}")
    for rep in analysis.reps:
        print(
            f"Rep {rep.rep_number}: start={rep.start_frame} "
            f"bottom={rep.bottom_frame} end={rep.end_frame}"
        )
    print(f"Overlay: {output}")
    print(f"Contact sheet: {contact_sheet}")


if __name__ == "__main__":
    main()
