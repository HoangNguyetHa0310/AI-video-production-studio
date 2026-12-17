"""Offline unit tests for implementation_plan_v1.md capabilities."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from backend.models import (
    DataRaceEntity,
    DataRaceKeyframe,
    DataRaceSpec,
    MotionGraphicSpec,
    Project,
    Shot,
    StylePreset,
    WordTimestamp,
)
from backend.services.llm_director import (
    infer_target_duration_sec,
    recommended_shot_count,
    schedule_sub_shots,
)
from backend.services.style_extractor import (
    delete_style_preset,
    get_style_preset,
    list_style_presets,
    save_style_preset,
)
from backend.services.thumbnail_engine import generate_youtube_thumbnail
from backend.services.visual_review import graphic_error, render_self_qa, review_project


class V1PlanTests(unittest.TestCase):
    def test_dynamic_duration_and_shot_count(self) -> None:
        self.assertEqual(infer_target_duration_sec("Làm video 5 phút về lịch sử AI"), 300)
        self.assertEqual(infer_target_duration_sec("Create a 3 minute documentary"), 180)
        self.assertEqual(infer_target_duration_sec("Short 60 seconds explainer"), 60)
        self.assertEqual(recommended_shot_count(60), (4, 6))
        self.assertEqual(recommended_shot_count(180), (8, 12))
        self.assertEqual(recommended_shot_count(300), (10, 16))
        self.assertEqual(recommended_shot_count(600), (18, 30))

    def test_schedule_sub_shots_aligns_to_word_timestamps(self) -> None:
        words = [
            WordTimestamp(word=f"w{i}", start_ms=i * 1000, end_ms=(i + 1) * 1000)
            for i in range(24)
        ]
        shot = Shot(
            shot_id="1.5",
            duration_sec=24.0,
            visual_description_vi="AI kiểm soát đường phố",
            art_prompt_en="City street under AI control",
            word_timestamps=words,
        )
        sub_shots = schedule_sub_shots(shot, min_cut_sec=2.0, max_cut_sec=7.0)
        self.assertGreaterEqual(len(sub_shots), 4)
        self.assertEqual(sub_shots[0]["start_sec"], 0.0)
        self.assertEqual(sub_shots[-1]["end_sec"], 24.0)
        for sub in sub_shots:
            dur = sub["end_sec"] - sub["start_sec"]
            self.assertGreaterEqual(dur, 2.0)
            self.assertLessEqual(dur, 7.5)

    def test_visual_review_flags_long_shot_and_adjacent_template(self) -> None:
        project = Project(
            id="test_v1",
            title="Test V1",
            target_duration_sec=300,
            total_duration_sec=40.0,
            shots=[
                Shot(shot_id="1.1", duration_sec=20.0, scene_template="control_room"),
                Shot(shot_id="1.2", duration_sec=20.0, scene_template="control_room"),
            ],
        )
        with tempfile.TemporaryDirectory() as tmp:
            report = review_project(project, Path(tmp), "16:9")
        self.assertFalse(report["editorial_ok"])
        self.assertTrue(any("SubShot" in n for n in project.shots[0].review_notes))
        self.assertTrue(any("Lặp mẫu cảnh" in n for n in project.shots[1].review_notes))
        self.assertTrue(bool(report["duration_warning"]))

    def test_style_preset_crud(self) -> None:
        presets = list_style_presets()
        ids = {p.id for p in presets}
        self.assertIn("clean_explainer_ui", ids)
        self.assertIn("star_trail_race", ids)
        self.assertIn("dark_documentary_2d", ids)

        custom = StylePreset(id="unit_test_preset_v1", name="Unit Test Preset", visual_mode="motion_graphic_ui")
        save_style_preset(custom)
        try:
            loaded = get_style_preset("unit_test_preset_v1")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded.visual_mode, "motion_graphic_ui")
        finally:
            self.assertTrue(delete_style_preset("unit_test_preset_v1"))

    def test_generate_youtube_thumbnail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "thumb.jpg"
            generate_youtube_thumbnail("AI Video Studio", out)
            self.assertTrue(out.exists())
            with Image.open(out) as img:
                self.assertEqual(img.size, (1280, 720))

    def test_star_trail_race_validation_and_self_qa(self) -> None:
        empty_mg = MotionGraphicSpec(template="star_trail_race")
        self.assertTrue(bool(graphic_error(empty_mg)))

        valid_mg = MotionGraphicSpec(
            template="star_trail_race",
            data_race=DataRaceSpec(
                title="AI Race",
                subtitle="16 lead changes",
                entities=[
                    DataRaceEntity(id="openai", name="GPT-4o", org="OpenAI", color="#10B981"),
                    DataRaceEntity(id="google", name="Gemini", org="Google", color="#3B82F6"),
                ],
                keyframes=[
                    DataRaceKeyframe(at_sec=0, date_label="01.01.2024", scores={"openai": 80, "google": 60}, leader_id="openai"),
                    DataRaceKeyframe(at_sec=4, date_label="01.01.2025", scores={"openai": 82, "google": 92}, leader_id="google", lead_changes=1, event_type="overtake"),
                ],
            ),
        )
        self.assertEqual(graphic_error(valid_mg), "")
        missing_qa = render_self_qa(Path("/tmp/does_not_exist_v2_test.mp4"))
        self.assertFalse(missing_qa["qa_ok"])


if __name__ == "__main__":
    unittest.main()
