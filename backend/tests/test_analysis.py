import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.analysis.errors import AnalysisError
from app.analysis.camera_view import classify_camera_view
from app.analysis.metrics import _average_joint_angle
from app.analysis.metrics import _joint_angle
from app.analysis.metrics import analyze_squat
from app.analysis.metrics import torso_angle
from app.analysis.models import FrameObservation, Landmark
from app.analysis.pose_detector import LANDMARK_NAMES
from app.analysis.video_processor import open_video
from app.analysis.observations import generate_observations
from app.analysis.within_video import generate_within_video_comparisons


def comparison_rep(number: int, **values: float) -> SimpleNamespace:
    defaults = {
        "confidence": 0.96,
        "knee_angle_bottom": None,
        "hip_knee_vertical_offset": None,
        "descent_duration_seconds": None,
        "duration_seconds": None,
        "ascent_duration_seconds": None,
        "torso_angle_bottom": None,
        "torso_angle_ascent_change": None,
        "hip_vertical_displacement": None,
        "left_right_difference": None,
    }
    return SimpleNamespace(rep_number=number, **{**defaults, **values})


def synthetic_observations(hip_values: list[float] | None = None) -> list[FrameObservation]:
    values = hip_values or (
        [0.30] * 8
        + [0.30, 0.36, 0.44, 0.52, 0.60, 0.52, 0.44, 0.36, 0.30]
        + [0.30] * 5
    ) * 2
    observations = []
    for index, hip_y in enumerate(values):
        landmarks = {}
        for side in ("left", "right"):
            landmarks[f"{side}_shoulder"] = Landmark(0.45, hip_y - 0.25, 0.0, 0.95)
            landmarks[f"{side}_hip"] = Landmark(0.45, hip_y, 0.0, 0.95)
            landmarks[f"{side}_knee"] = Landmark(0.45, 0.52, 0.0, 0.95)
            landmarks[f"{side}_ankle"] = Landmark(0.45, 0.85, 0.0, 0.95)
            landmarks[f"{side}_heel"] = Landmark(0.45, 0.85, 0.0, 0.95)
            landmarks[f"{side}_foot_index"] = Landmark(0.50, 0.85, 0.0, 0.95)
        observations.append(FrameObservation(index, index / 30, landmarks, 0.95))
    return observations


class AnalysisTests(unittest.TestCase):
    def test_camera_view_returns_unknown_without_enough_orientation_evidence(self) -> None:
        self.assertEqual(classify_camera_view(synthetic_observations()[:5]).view, "UNKNOWN")

    def test_camera_view_classifies_clear_side_and_preserves_ambiguous_geometry(self) -> None:
        def observations(widths: tuple[float, float, float]) -> list[FrameObservation]:
            shoulder, hip, knee = widths
            result = []
            for index in range(12):
                landmarks = {
                    "left_shoulder": Landmark(0.5 - shoulder / 2, 0.2, 0.0, 0.95),
                    "right_shoulder": Landmark(0.5 + shoulder / 2, 0.2, 0.0, 0.95),
                    "left_hip": Landmark(0.5 - hip / 2, 0.5, 0.0, 0.95),
                    "right_hip": Landmark(0.5 + hip / 2, 0.5, 0.0, 0.95),
                    "left_knee": Landmark(0.5 - knee / 2, 0.7, 0.0, 0.95),
                    "right_knee": Landmark(0.5 + knee / 2, 0.7, 0.0, 0.95),
                }
                result.append(FrameObservation(index, index / 30, landmarks, 0.95))
            return result

        self.assertEqual(classify_camera_view(observations((0.05, 0.04, 0.03))).view, "SIDE")
        self.assertEqual(classify_camera_view(observations((0.40, 0.35, 0.30))).view, "UNKNOWN")

    def test_insufficient_quality_generates_no_observations(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "INSUFFICIENT",
            "measurement_confidence": 0.1,
        })()
        self.assertEqual(generate_observations(analysis, []), [])

    def test_observations_describe_tempo_and_torso_variation(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "RELIABLE",
            "measurement_confidence": 0.8,
            "bilateral_landmark_percentage": 1.0,
            "rep_consistency": 0.8,
        })()
        reps = [
            type("Rep", (), {
                "confidence": 0.8,
                "descent_duration_seconds": 0.8,
                "torso_angle_ascent_change": 8.3,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })(),
            type("Rep", (), {
                "confidence": 0.8,
                "descent_duration_seconds": 0.6,
                "torso_angle_ascent_change": 1.9,
                "depth_metric": 0.105,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })(),
        ]
        observations = generate_observations(analysis, reps)
        self.assertEqual({item.category for item in observations}, {"TEMPO", "TORSO", "DEPTH", "REPETITION_CONSISTENCY"})
        self.assertTrue(all(item.confidence <= 0.8 for item in observations))

    def test_observations_use_all_four_valid_reps(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "RELIABLE",
            "measurement_confidence": 0.8,
            "bilateral_landmark_percentage": 1.0,
            "rep_consistency": 0.8,
        })()
        reps = [
            type("Rep", (), {
                "confidence": 0.8,
                "descent_duration_seconds": 0.8 + index * 0.05,
                "torso_angle_ascent_change": 4.0 + index,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })()
            for index in range(4)
        ]
        observations = generate_observations(analysis, reps)
        self.assertTrue(observations)
        self.assertTrue(all("4 valid repetitions used" in item.evidence for item in observations if item.category != "REPETITION_CONSISTENCY"))
        consistency = next(item for item in observations if item.category == "REPETITION_CONSISTENCY")
        self.assertIn("4 valid repetitions", consistency.evidence)

    def test_observations_exclude_one_low_confidence_rep_consistently(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "RELIABLE",
            "measurement_confidence": 0.8,
            "bilateral_landmark_percentage": 1.0,
            "rep_consistency": 0.8,
        })()
        reps = [
            type("Rep", (), {
                "confidence": 0.8 if index < 3 else 0.4,
                "descent_duration_seconds": 0.8 + index * 0.05,
                "torso_angle_ascent_change": 4.0 + index,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })()
            for index in range(4)
        ]
        observations = generate_observations(analysis, reps)
        self.assertTrue(observations)
        self.assertTrue(all("3 valid repetitions" in item.evidence for item in observations if item.category != "REPETITION_CONSISTENCY"))

    def test_limited_quality_can_generate_only_supported_metric_observations(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "LIMITED",
            "measurement_confidence": 0.51,
            "bilateral_landmark_percentage": 0.85,
            "rep_consistency": 0.8,
        })()
        reps = [
            type("Rep", (), {
                "confidence": 0.8,
                "descent_duration_seconds": 0.8,
                "torso_angle_ascent_change": 8.0,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })(),
            type("Rep", (), {
                "confidence": 0.8,
                "descent_duration_seconds": 0.6,
                "torso_angle_ascent_change": 2.0,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })(),
        ]
        self.assertTrue(generate_observations(analysis, reps))

    def test_bilateral_availability_does_not_claim_asymmetry(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "RELIABLE",
            "measurement_confidence": 0.9,
            "bilateral_landmark_percentage": 0.9,
            "rep_consistency": 0.9,
        })()
        reps = [
            type("Rep", (), {"confidence": 0.9, "left_right_difference": 0.01})(),
            type("Rep", (), {"confidence": 0.9, "left_right_difference": 0.02})(),
        ]
        symmetry = next(
            item for item in generate_observations(analysis, reps)
            if item.category == "SYMMETRY"
        )
        self.assertEqual(symmetry.observation_type, "BILATERAL_MEASUREMENT_AVAILABLE")
        self.assertIn("no asymmetry conclusion", symmetry.message.lower())

    def test_no_bar_path_observation_is_generated(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "RELIABLE",
            "measurement_confidence": 0.9,
            "bilateral_landmark_percentage": 1.0,
            "rep_consistency": 0.9,
        })()
        self.assertNotIn(
            "BAR_PATH",
            {item.category for item in generate_observations(analysis, [])},
        )

    def test_baseline_values_are_attached_without_creating_a_second_baseline(self) -> None:
        analysis = type("Analysis", (), {
            "quality_status": "RELIABLE",
            "measurement_confidence": 0.9,
            "bilateral_landmark_percentage": 1.0,
            "rep_consistency": 0.9,
        })()
        reps = [
            type("Rep", (), {
                "confidence": 0.9,
                "descent_duration_seconds": 0.8,
                "torso_angle_ascent_change": 8.0,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })(),
            type("Rep", (), {
                "confidence": 0.9,
                "descent_duration_seconds": 0.6,
                "torso_angle_ascent_change": 2.0,
                "depth_metric": 0.1,
                "hip_vertical_displacement": -0.1,
                "left_right_difference": None,
            })(),
        ]
        baseline = {
            "metrics": [
                {"key": "torso_angle_ascent_change", "median": 4.0, "mad": 1.0}
            ]
        }
        torso = next(
            item
            for item in generate_observations(analysis, reps, baseline)
            if item.metric == "torso_angle_ascent_change"
        )
        self.assertEqual(torso.baseline_value, 4.0)
        self.assertEqual(torso.deviation, 2.0)
    def test_squat_rep_segmentation(self) -> None:
        result = analyze_squat(synthetic_observations(), 30)
        self.assertEqual(len(result.reps), 2)
        self.assertIsNotNone(result.reps[0].depth_metric)
        self.assertEqual(result.reps[0].start_frame, 8)

    def test_within_video_comparison_reports_depth_and_tempo_differences(self) -> None:
        analysis = SimpleNamespace(
            quality_status="RELIABLE",
            view_type="UNKNOWN",
            bilateral_landmark_percentage=0.95,
        )
        reps = [
            comparison_rep(
                1,
                knee_angle_bottom=45.537,
                hip_knee_vertical_offset=0.012,
                descent_duration_seconds=0.967,
            ),
            comparison_rep(
                2,
                knee_angle_bottom=52.143,
                hip_knee_vertical_offset=0.016,
                descent_duration_seconds=0.567,
            ),
        ]
        comparisons = generate_within_video_comparisons(analysis, reps)
        knee = next(item for item in comparisons if item.metric == "knee_angle_bottom")
        descent = next(item for item in comparisons if item.metric == "descent_duration_seconds")
        self.assertAlmostEqual(knee.difference, 6.606, places=3)
        self.assertEqual(knee.severity, "MEANINGFUL_VARIATION")
        self.assertAlmostEqual(descent.difference, -0.400, places=3)

    def test_within_video_comparison_keeps_stable_measurements_minor(self) -> None:
        analysis = SimpleNamespace(
            quality_status="RELIABLE",
            view_type="SIDE",
            bilateral_landmark_percentage=0.95,
        )
        reps = [
            comparison_rep(1, knee_angle_bottom=45.0, descent_duration_seconds=0.80),
            comparison_rep(2, knee_angle_bottom=46.0, descent_duration_seconds=0.85),
        ]
        comparisons = generate_within_video_comparisons(analysis, reps)
        self.assertEqual(
            next(item for item in comparisons if item.metric == "knee_angle_bottom").severity,
            "MINOR_VARIATION",
        )
        self.assertEqual(
            next(item for item in comparisons if item.metric == "descent_duration_seconds").severity,
            "MINOR_VARIATION",
        )

    def test_within_video_comparison_excludes_low_quality_and_invalid_reps(self) -> None:
        analysis = SimpleNamespace(
            quality_status="INSUFFICIENT",
            view_type="UNKNOWN",
            bilateral_landmark_percentage=0.95,
        )
        reps = [
            comparison_rep(1, confidence=0.95, knee_angle_bottom=45.0),
            comparison_rep(2, confidence=0.40, knee_angle_bottom=60.0),
            comparison_rep(3, confidence=0.95, knee_angle_bottom=46.0),
        ]
        self.assertEqual(generate_within_video_comparisons(analysis, reps), [])

    def test_squat_rep_segmentation_allows_gradual_standing_drift(self) -> None:
        values = (
            [0.30] * 20
            + [0.30, 0.31, 0.32, 0.33, 0.34, 0.35]
            + [0.45, 0.55, 0.60, 0.55, 0.45, 0.34, 0.30]
            + [0.30] * 20
        )
        result = analyze_squat(synthetic_observations(values), 30)
        self.assertEqual(len(result.reps), 1)
        self.assertEqual(
            (result.reps[0].start_frame, result.reps[0].bottom_frame, result.reps[0].end_frame),
            (25, 27, 32),
        )

    def test_missing_landmarks_are_rejected_without_fabricated_metrics(self) -> None:
        result = synthetic_observations()
        missing = [
            FrameObservation(item.frame_index, item.timestamp_seconds, {}, None)
            for item in result
        ]
        with self.assertRaisesRegex(AnalysisError, "pose visibility"):
            analyze_squat(missing, 30)

    def test_corrupt_video_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corrupt.mp4"
            path.write_bytes(b"not a video")
            with self.assertRaisesRegex(AnalysisError, "opened or decoded"):
                open_video(path)

    def test_pose_detector_contract_contains_required_landmarks(self) -> None:
        self.assertEqual(
            set(LANDMARK_NAMES),
            {
                "left_shoulder", "right_shoulder", "left_hip", "right_hip",
                "left_knee", "right_knee", "left_ankle", "right_ankle",
                "left_heel", "right_heel", "left_foot_index", "right_foot_index",
            },
        )

    def test_torso_angle_uses_one_reliable_side(self) -> None:
        observation = FrameObservation(
            0,
            0.0,
            {
                "left_shoulder": Landmark(0.45, 0.2, 0.0, 0.95),
                "left_hip": Landmark(0.45, 0.5, 0.0, 0.95),
                "right_shoulder": Landmark(0.55, 0.2, 0.0, 0.2),
                "right_hip": Landmark(0.55, 0.5, 0.0, 0.2),
            },
            0.5,
        )
        self.assertEqual(torso_angle(observation), 0.0)

    def test_knee_angle_uses_standard_interior_angle(self) -> None:
        straight = _joint_angle(
            Landmark(0.0, 0.0, 0.0, 0.95),
            Landmark(0.0, 1.0, 0.0, 0.95),
            Landmark(0.0, 2.0, 0.0, 0.95),
        )
        right_angle = _joint_angle(
            Landmark(0.0, 0.0, 0.0, 0.95),
            Landmark(0.0, 1.0, 0.0, 0.95),
            Landmark(1.0, 1.0, 0.0, 0.95),
        )
        self.assertAlmostEqual(straight or 0.0, 180.0)
        self.assertAlmostEqual(right_angle or 0.0, 90.0)

    def test_hip_angle_uses_standard_interior_angle(self) -> None:
        standing = _joint_angle(
            Landmark(0.0, 0.0, 0.0, 0.95),
            Landmark(0.0, 1.0, 0.0, 0.95),
            Landmark(0.0, 2.0, 0.0, 0.95),
        )
        self.assertAlmostEqual(standing or 0.0, 180.0)

    def test_torso_inclination_is_zero_vertical_and_positive_when_inclined(self) -> None:
        vertical = FrameObservation(
            0,
            0.0,
            {
                "left_shoulder": Landmark(0.0, 0.0, 0.0, 0.95),
                "right_shoulder": Landmark(0.0, 0.0, 0.0, 0.95),
                "left_hip": Landmark(0.0, 1.0, 0.0, 0.95),
                "right_hip": Landmark(0.0, 1.0, 0.0, 0.95),
            },
            0.95,
        )
        inclined = FrameObservation(
            0,
            0.0,
            {
                "left_shoulder": Landmark(0.5, 0.0, 0.0, 0.95),
                "right_shoulder": Landmark(0.5, 0.0, 0.0, 0.95),
                "left_hip": Landmark(0.0, 1.0, 0.0, 0.95),
                "right_hip": Landmark(0.0, 1.0, 0.0, 0.95),
            },
            0.95,
        )
        self.assertIsNotNone(torso_angle(vertical))
        self.assertAlmostEqual(torso_angle(vertical), 0.0)
        self.assertIsNotNone(torso_angle(inclined))
        self.assertAlmostEqual(torso_angle(inclined), 26.565, places=3)

    def test_joint_angles_return_none_for_missing_or_zero_length_landmarks(self) -> None:
        observation = FrameObservation(
            0,
            0.0,
            {
                "left_shoulder": Landmark(0.0, 0.0, 0.0, 0.95),
                "left_hip": Landmark(0.0, 1.0, 0.0, 0.95),
                "left_knee": Landmark(0.0, 2.0, 0.0, 0.95),
            },
            0.95,
        )
        self.assertIsNone(_average_joint_angle(observation, "hip", "knee", "ankle"))
        self.assertIsNone(
            _joint_angle(
                Landmark(0.0, 0.0, 0.0, 0.95),
                Landmark(0.0, 0.0, 0.0, 0.95),
                Landmark(1.0, 0.0, 0.0, 0.95),
            )
        )

    def test_measurement_confidence_accounts_for_one_sided_visibility(self) -> None:
        observations = synthetic_observations()
        one_sided = [
            FrameObservation(
                item.frame_index,
                item.timestamp_seconds,
                {
                    name: Landmark(point.x, point.y, point.z, 0.2 if name.startswith("right_") else point.visibility)
                    for name, point in item.landmarks.items()
                },
                item.pose_confidence,
            )
            for item in observations
        ]
        result = analyze_squat(one_sided, 30)
        self.assertIsNotNone(result.bilateral_landmark_percentage)
        self.assertLess(result.bilateral_landmark_percentage, 1.0)
        self.assertIsNotNone(result.measurement_confidence)
        self.assertLess(
            result.measurement_confidence,
            analyze_squat(observations, 30).measurement_confidence or 0.0,
        )

    def test_measurement_confidence_uses_all_quality_factors(self) -> None:
        result = analyze_squat(synthetic_observations(), 30)
        expected = 0.95 * 1.0 * 0.95 * 1.0 * 0.9
        self.assertAlmostEqual(result.measurement_confidence or 0.0, expected)
        self.assertEqual(result.quality_status, "RELIABLE")


if __name__ == "__main__":
    unittest.main()
