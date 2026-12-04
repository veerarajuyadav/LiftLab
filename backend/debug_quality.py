import argparse
import json
from pathlib import Path
from statistics import mean

from app.analysis.metrics import _average_y, _point
from app.analysis.squat_analyzer import analyze_squat_video

VISIBILITY_THRESHOLD = 0.45
BILATERAL_PAIRS = (
    ("shoulder", "left_shoulder", "right_shoulder"),
    ("hip", "left_hip", "right_hip"),
    ("knee", "left_knee", "right_knee"),
    ("ankle", "left_ankle", "right_ankle"),
    ("heel", "left_heel", "right_heel"),
    ("foot_index", "left_foot_index", "right_foot_index"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnose squat video measurement quality.")
    parser.add_argument("video", type=Path)
    args = parser.parse_args()

    metadata, observations, analysis = analyze_squat_video(args.video)
    valid_observations = [
        observation
        for observation in observations
        if _average_y(observation, ("left_hip", "right_hip")) is not None
        and _average_y(observation, ("left_knee", "right_knee")) is not None
    ]
    print(
        json.dumps(
            {
                "video": args.video.name,
                "fps": metadata.fps,
                "frames": metadata.frame_count,
                "valid_pose_frames": len(valid_observations),
                "pose_visibility": analysis.pose_detection_percentage,
                "average_pose_confidence": analysis.average_pose_confidence,
                "bilateral_visibility": analysis.bilateral_landmark_percentage,
                "rep_detection_confidence": analysis.rep_detection_confidence,
                "measurement_confidence": analysis.measurement_confidence,
                "quality_status": analysis.quality_status,
                "quality_factors": {
                    "pose_confidence": analysis.average_pose_confidence,
                    "pose_coverage": analysis.pose_detection_percentage,
                    "rep_confidence": analysis.rep_detection_confidence,
                    "bilateral_visibility": analysis.bilateral_landmark_percentage,
                    "unknown_view_factor": 0.9,
                },
            },
            indent=2,
        )
    )
    for label, left_name, right_name in BILATERAL_PAIRS:
        left_values = [
            observation.landmarks.get(left_name).visibility
            for observation in valid_observations
            if observation.landmarks.get(left_name) is not None
        ]
        right_values = [
            observation.landmarks.get(right_name).visibility
            for observation in valid_observations
            if observation.landmarks.get(right_name) is not None
        ]
        both_visible = sum(
            _point(observation, left_name) is not None
            and _point(observation, right_name) is not None
            for observation in valid_observations
        )
        print(
            json.dumps(
                {
                    "landmark_pair": label,
                    "left_mean_visibility": mean(left_values) if left_values else None,
                    "right_mean_visibility": mean(right_values) if right_values else None,
                    "both_visible_percentage": both_visible / len(valid_observations),
                    "left_below_threshold_frames": sum(
                        value < VISIBILITY_THRESHOLD for value in left_values
                    ),
                    "right_below_threshold_frames": sum(
                        value < VISIBILITY_THRESHOLD for value in right_values
                    ),
                }
            )
        )
    for rep in analysis.reps:
        print(
            json.dumps(
                {
                    "rep": rep.rep_number,
                    "start_frame": rep.start_frame,
                    "bottom_frame": rep.bottom_frame,
                    "end_frame": rep.end_frame,
                    "duration_seconds": rep.duration_seconds,
                    "descent_seconds": rep.descent_duration_seconds,
                    "ascent_seconds": rep.ascent_duration_seconds,
                    "knee_angle_bottom": rep.knee_angle_bottom,
                    "hip_angle_bottom": rep.hip_angle_bottom,
                    "torso_angle_bottom": rep.torso_angle_bottom,
                    "torso_angle_ascent_change": rep.torso_angle_ascent_change,
                    "confidence": rep.confidence,
                    "measurements_available": all(
                        value is not None
                        for value in (
                            rep.knee_angle_bottom,
                            rep.hip_angle_bottom,
                            rep.torso_angle_bottom,
                        )
                    ),
                }
            )
        )


if __name__ == "__main__":
    main()
