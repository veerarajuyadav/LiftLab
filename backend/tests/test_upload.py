import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.routers.api import VIDEO_UPLOAD_DIR
from app.services.import_history import parse_prescriptions


class VideoUploadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        self.created_video_id: int | None = None

    def tearDown(self) -> None:
        if self.created_video_id is not None:
            response = self.client.delete(f"/api/videos/{self.created_video_id}")
            self.assertIn(response.status_code, (204, 404))

    def create_video_fixture(self) -> Path:
        directory = Path(tempfile.mkdtemp())
        path = directory / "upload-fixture.mp4"
        writer = cv2.VideoWriter(
            str(path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            12,
            (32, 32),
        )
        self.assertTrue(writer.isOpened())
        for _ in range(3):
            writer.write(np.zeros((32, 32, 3), dtype="uint8"))
        writer.release()
        self.assertGreater(path.stat().st_size, 0)
        return path

    def test_upload_persists_file_and_video_record(self) -> None:
        fixture = self.create_video_fixture()
        with fixture.open("rb") as video_file:
            response = self.client.post(
                "/api/videos",
                files={"file": ("upload-fixture.mp4", video_file, "video/mp4")},
                data={"lift_type": "squat"},
            )

        self.assertEqual(response.status_code, 201)
        payload = response.json()
        self.created_video_id = payload["id"]
        stored_path = VIDEO_UPLOAD_DIR / payload["stored_filename"]
        self.assertTrue(stored_path.is_file())
        self.assertEqual(self.client.get("/api/videos").status_code, 200)
        self.assertTrue(
            any(video["id"] == self.created_video_id for video in self.client.get("/api/videos").json())
        )

    def test_invalid_file_type_is_rejected(self) -> None:
        response = self.client.post(
            "/api/videos",
            files={"file": ("notes.txt", b"not a video", "text/plain")},
            data={"lift_type": "squat"},
        )

        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["detail"], "Only MP4 and MOV video files are supported.")

    def test_import_prescription_uses_sets_then_reps(self) -> None:
        cases = {
            "100 × 2 × 3": [(100.0, 3, 1)] * 2,
            "100 × 3 × 5": [(100.0, 5, 1)] * 3,
            "110 × 2 × 3": [(110.0, 3, 1)] * 2,
            "100 × 5 × 2": [(100.0, 2, 1)] * 5,
            "100 × 5": [(100.0, 5, 1)],
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                prescriptions = parse_prescriptions(source)
                self.assertEqual(
                    [(item.weight_kg, item.reps, item.sets) for item in prescriptions],
                    expected,
                )
                self.assertEqual({item.source for item in prescriptions}, {source})

    def test_upload_and_update_training_context(self) -> None:
        fixture = self.create_video_fixture()
        with fixture.open("rb") as video_file:
            response = self.client.post(
                "/api/videos",
                files={"file": ("upload-fixture.mp4", video_file, "video/mp4")},
                data={
                    "lift_type": "squat",
                    "training_session_id": "2",
                    "set_id": "6",
                },
            )

        self.assertEqual(response.status_code, 201)
        self.created_video_id = response.json()["id"]
        self.assertEqual(response.json()["training_session_id"], 2)
        self.assertEqual(response.json()["set_id"], 6)

        cleared = self.client.patch(
            f"/api/videos/{self.created_video_id}/training-context",
            json={"session_id": None, "set_id": None},
        )
        self.assertEqual(cleared.status_code, 200)
        self.assertIsNone(cleared.json()["training_session_id"])
        self.assertIsNone(cleared.json()["set_id"])

    def test_video_context_preserves_specific_set_association(self) -> None:
        video = self.client.get("/api/videos/5").json()
        self.assertEqual(video["training_session_id"], 29)
        self.assertEqual(video["set_id"], 108)
        session = self.client.get("/api/sessions/29").json()
        selected = next(item for item in session["sets"] if item["id"] == video["set_id"])
        self.assertEqual(selected["set_number"], 3)
        self.assertEqual(selected["actual_weight_kg"], 100)
        self.assertEqual(selected["actual_reps"], 5)

    def test_video_query_filters_by_exact_training_context(self) -> None:
        response = self.client.get("/api/videos?training_session_id=6&set_id=27")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()], [8])
        self.assertEqual(response.json()[0]["training_session_id"], 6)
        self.assertEqual(response.json()[0]["set_id"], 27)

    def test_within_video_comparison_endpoint_is_idempotent_for_real_video(self) -> None:
        first = self.client.get("/api/videos/9/within-video")
        second = self.client.get("/api/videos/9/within-video")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            [item["id"] for item in first.json()["comparisons"]],
            [item["id"] for item in second.json()["comparisons"]],
        )
        self.assertEqual(first.json()["video_id"], 9)

    def test_coaching_endpoint_is_idempotent_for_real_video(self) -> None:
        first = self.client.get("/api/videos/9/coaching")
        second = self.client.get("/api/videos/9/coaching")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            [item["id"] for item in first.json()["recommendations"]],
            [item["id"] for item in second.json()["recommendations"]],
        )

    def test_source_prescription_is_persisted_on_a_set(self) -> None:
        session = self.client.get("/api/sessions/2").json()
        exercise_id = next(item["exercise_id"] for item in session["sets"] if item["exercise"]["lift_type"] == "squat")
        response = self.client.post(
            "/api/sessions/2/sets",
            json={
                "exercise_id": exercise_id,
                "set_number": 99,
                "source_prescription": "100 × 3 × 5",
                "planned_weight_kg": 100,
                "planned_reps": 5,
                "status": "planned",
            },
        )
        self.assertEqual(response.status_code, 201)
        created_id = response.json()["id"]
        self.assertEqual(response.json()["source_prescription"], "100 × 3 × 5")
        self.assertEqual(response.json()["planned_reps"], 5)
        self.assertEqual(self.client.delete(f"/api/sets/{created_id}").status_code, 204)

    def test_training_context_rejects_set_from_another_session(self) -> None:
        fixture = self.create_video_fixture()
        with fixture.open("rb") as video_file:
            response = self.client.post(
                "/api/videos",
                files={"file": ("upload-fixture.mp4", video_file, "video/mp4")},
                data={"lift_type": "squat"},
            )

        self.assertEqual(response.status_code, 201)
        self.created_video_id = response.json()["id"]
        response = self.client.patch(
            f"/api/videos/{self.created_video_id}/training-context",
            json={"session_id": 2, "set_id": 95},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json()["detail"],
            "Set does not belong to the selected session.",
        )


if __name__ == "__main__":
    unittest.main()
