import unittest

from app.analysis.baseline import (
    BaselineRepSample,
    BaselineVideoSample,
    calculate_baseline,
    current_metrics,
    deviations,
    historical_candidates,
    robust_statistics,
    trend_observations,
)


def sample_video(
    video_id: int,
    knee_angle: float,
    *,
    quality: str = "RELIABLE",
    load_kg: float | None = None,
    week_number: int | None = None,
    chronology_key: tuple[int, str] = (2, ""),
    chronology_source: str = "upload",
    bilateral_visibility: float = 1.0,
    measurement_confidence: float = 0.9,
) -> BaselineVideoSample:
    return BaselineVideoSample(
        video_id=video_id,
        analysis_status="COMPLETED",
        quality_status=quality,
        pose_detection_percentage=1.0,
        bilateral_landmark_percentage=bilateral_visibility,
        measurement_confidence=measurement_confidence,
        view_type="UNKNOWN",
        reps=[
            BaselineRepSample(
                {
                    "knee_angle_bottom": knee_angle,
                    "hip_angle_bottom": knee_angle + 5,
                    "hip_knee_vertical_offset": -0.02,
                    "torso_angle_bottom": 40 + video_id,
                    "torso_angle_mid_ascent": 44 + video_id,
                    "torso_angle_ascent_change": 4,
                    "duration_seconds": 2.0,
                    "descent_duration_seconds": 0.8,
                    "ascent_duration_seconds": 1.2,
                    "hip_vertical_displacement": -0.1,
                    "knee_vertical_displacement": -0.05,
                }
            )
        ],
        rep_consistency=0.95,
        session_id=video_id,
        set_id=video_id,
        exercise="Squat",
        load_kg=load_kg,
        planned_reps=2,
        week_number=week_number,
        phase=3,
        date=f"2026-12-{video_id:02d}",
        chronology_key=chronology_key,
        chronology_source=chronology_source,
    )


class BaselineTests(unittest.TestCase):
    def test_baseline_states_follow_video_sample_count(self) -> None:
        self.assertEqual(calculate_baseline([])["state"], "INSUFFICIENT_DATA")
        self.assertEqual(calculate_baseline([sample_video(1, 40)])["state"], "INSUFFICIENT_DATA")
        self.assertEqual(
            calculate_baseline([sample_video(1, 40), sample_video(2, 42)])["state"],
            "PRELIMINARY",
        )
        established = calculate_baseline(
            [sample_video(index, 38 + index) for index in (1, 2, 3)]
        )
        self.assertEqual(established["state"], "ESTABLISHED")
        stronger = calculate_baseline(
            [sample_video(index, 38 + index) for index in (1, 2, 3, 4, 5)]
        )
        self.assertEqual(stronger["strength"], "STRONGER")

    def test_robust_statistics_use_median_and_mad(self) -> None:
        center, mad, count, lower, upper = robust_statistics([1.0, 2.0, 100.0])
        self.assertEqual((center, mad, count), (2.0, 1.0, 3))
        self.assertEqual((lower, upper), (0.0, 4.0))
        self.assertEqual(robust_statistics([None, 4.0, None])[:3], (4.0, 0.0, 1))

    def test_quality_filter_excludes_invalid_analysis(self) -> None:
        baseline = calculate_baseline(
            [
                sample_video(1, 40),
                sample_video(2, 42, quality="INSUFFICIENT"),
                sample_video(3, 44),
            ]
        )
        self.assertEqual(baseline["videos_included"], 2)
        self.assertEqual(baseline["valid_reps_included"], 2)

    def test_deviations_report_equal_above_and_below_values(self) -> None:
        baseline = calculate_baseline([sample_video(1, 40), sample_video(2, 40)])
        current = current_metrics(sample_video(3, 40))
        equal = deviations(current, baseline)[0]
        self.assertEqual(equal["difference"], 0)

        above = current_metrics(sample_video(3, 30))
        self.assertLess(deviations(above, baseline)[0]["difference"], 0)
        below = current_metrics(sample_video(3, 50))
        self.assertGreater(deviations(below, baseline)[0]["difference"], 0)

    def test_history_preserves_load_and_training_context(self) -> None:
        baseline = calculate_baseline(
            [
                sample_video(1, 40, load_kg=100, week_number=9),
                sample_video(2, 42, load_kg=120, week_number=10),
            ]
        )
        contexts = baseline["included_videos"]
        self.assertEqual([item["load_kg"] for item in contexts], [100, 120])
        self.assertEqual([item["exercise"] for item in contexts], ["Squat", "Squat"])
        self.assertEqual([item["planned_reps"] for item in contexts], [2, 2])
        self.assertEqual([item["week_number"] for item in contexts], [9, 10])

    def test_trends_are_observations_only(self) -> None:
        trends = trend_observations(
            [sample_video(1, 40), sample_video(2, 42), sample_video(3, 44)]
        )
        knee_trend = next(item for item in trends if item["key"] == "knee_angle_bottom")
        self.assertEqual(knee_trend["direction"], "INCREASING")
        self.assertEqual(knee_trend["sample_count"], 3)

    def test_current_video_is_excluded_from_historical_candidates(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(1, 40, chronology_key=(1, "week-1")),
                sample_video(2, 42, chronology_key=(2, "dec-2")),
            ],
            2,
        )
        self.assertEqual([video.video_id for video in candidates], [1])
        self.assertEqual(excluded, [])

    def test_future_video_is_excluded_for_week_one(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(1, 40, chronology_key=(1, "week-1")),
                sample_video(2, 42, chronology_key=(2, "dec-2")),
            ],
            1,
        )
        self.assertEqual(candidates, [])
        self.assertEqual(excluded, [{"video_id": 2, "reason": "FUTURE_VIDEO"}])

    def test_poor_quality_historical_video_is_excluded(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(
                    1,
                    40,
                    quality="INSUFFICIENT",
                    chronology_key=(1, "week-1"),
                    bilateral_visibility=0.333,
                    measurement_confidence=0.11,
                ),
                sample_video(2, 42, chronology_key=(2, "dec-2")),
            ],
            2,
        )
        self.assertEqual(candidates, [])
        self.assertEqual(
            excluded,
            [{"video_id": 1, "reason": "QUALITY_NOT_RELIABLE"}],
        )

    def test_valid_historical_video_is_included(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(1, 40, chronology_key=(1, "week-1")),
                sample_video(2, 42, chronology_key=(2, "dec-2")),
            ],
            2,
        )
        self.assertEqual([video.video_id for video in candidates], [1])
        self.assertEqual(excluded, [])

    def test_chronological_and_quality_filtering_are_composed(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(
                    1,
                    40,
                    quality="INSUFFICIENT",
                    chronology_key=(1, "week-1"),
                    bilateral_visibility=0.333,
                    measurement_confidence=0.11,
                ),
                sample_video(2, 42, chronology_key=(1, "week-2")),
                sample_video(3, 44, chronology_key=(1, "week-3")),
                sample_video(4, 46, chronology_key=(2, "dec-2")),
            ],
            4,
        )
        self.assertEqual([video.video_id for video in candidates], [2, 3])
        self.assertEqual(
            excluded,
            [{"video_id": 1, "reason": "QUALITY_NOT_RELIABLE"}],
        )

    def test_no_future_leakage_for_week_one_even_when_future_is_reliable(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(1, 40, chronology_key=(1, "week-1")),
                sample_video(2, 42, chronology_key=(1, "week-2")),
                sample_video(3, 44, chronology_key=(2, "dec-2")),
            ],
            1,
        )
        self.assertEqual(candidates, [])
        self.assertEqual(
            excluded,
            [
                {"video_id": 2, "reason": "FUTURE_VIDEO"},
                {"video_id": 3, "reason": "FUTURE_VIDEO"},
            ],
        )

    def test_incomparable_chronology_is_excluded_without_guessing(self) -> None:
        candidates, excluded = historical_candidates(
            [
                sample_video(
                    1,
                    40,
                    chronology_key=(1, "week-7"),
                    week_number=7,
                    chronology_source="training_week",
                ),
                sample_video(
                    2,
                    42,
                    chronology_key=(2, "upload"),
                    chronology_source="upload",
                ),
            ],
            1,
        )
        self.assertEqual(candidates, [])
        self.assertEqual(
            excluded,
            [{"video_id": 2, "reason": "NO_CHRONOLOGICAL_CONTEXT"}],
        )


if __name__ == "__main__":
    unittest.main()
