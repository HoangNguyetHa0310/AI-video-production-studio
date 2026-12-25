"""Automated tests for v17: Deep StyleDNA Extractor, 2.5D Multi-Genre Stage, and Pre-Render Auto-Heal QA."""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from backend.config import VIDEO_TEMPLATE_DIR
from backend.models import LineBeat, Project, Shot, StylePreset
from backend.services import pipeline, prerender_qa, style_extractor
from backend.services.character_bible import ensure_project_characters


class V17ArchitectureTests(unittest.TestCase):
    def test_infer_style_dna_across_all_four_visual_families(self):
        # 1. Data Race
        dna_race = style_extractor.infer_style_dna(
            metrics={"light": 0.02, "multiple": 0.84, "hud": 0.72, "brightness": 18.0},
            visual_mode="data_race",
            bg_color="#030712",
            text_color="#F8FAFC",
            accent_color="#38BDF8",
        )
        self.assertEqual(dna_race.engine_family, "data_motion")
        self.assertEqual(dna_race.caption_style, "dark_glass")

        # 2. Pure dark minimalist stickman explainer (video-mau2 aesthetic)
        dna_min_dark = style_extractor.infer_style_dna(
            metrics={"light": 0.0, "pure_dark_bg": 0.88, "white_sub_box": 0.02, "brightness": 12.0},
            visual_mode="hybrid",
            bg_color="#05070A",
            text_color="#F8FAFC",
            accent_color="#FF5038",
        )
        self.assertEqual(dna_min_dark.engine_family, "minimal_explainer")
        self.assertEqual(dna_min_dark.recommended_provider, "line_art")

        # 3. 2D Comic Storytime (Bouzuu aesthetic: flat cel fills + ink outlines + white bottom subtitle box)
        dna_comic = style_extractor.infer_style_dna(
            metrics={
                "light": 0.01,
                "flat_cartoon": 0.68,
                "ink_outline": 0.032,
                "white_sub_box": 0.42,
                "brightness": 78.0,
                "multiple": 0.16,
            },
            visual_mode="hybrid",
            bg_color="#4E585C",
            text_color="#F8FAFC",
            accent_color="#36AC3A",
        )
        self.assertEqual(dna_comic.engine_family, "comic_rig_2d")
        self.assertEqual(dna_comic.recommended_provider, "bouzuu_comic")
        self.assertEqual(dna_comic.caption_style, "white_box")
        self.assertGreaterEqual(dna_comic.stroke_width, 8.0)

        # 4. Rich painterly cinematic 2D documentary (high texture, low flat_cartoon, deep chiaroscuro)
        dna_cinema = style_extractor.infer_style_dna(
            metrics={
                "light": 0.0,
                "flat_cartoon": 0.24,
                "ink_outline": 0.005,
                "pure_dark_bg": 0.42,
                "white_sub_box": 0.0,
                "brightness": 31.0,
                "multiple": 0.52,
            },
            visual_mode="2d_documentary",
            bg_color="#081B29",
            text_color="#F1F5F9",
            accent_color="#C93B2B",
        )
        self.assertEqual(dna_cinema.engine_family, "cinematic_2d")
        self.assertEqual(dna_cinema.recommended_provider, "auto")

    def test_legacy_saved_preset_gains_backfilled_style_dna(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            legacy_json = {
                "id": "legacy_bouzuu_test",
                "name": "Style Bouzuu Cũ",
                "visual_mode": "hybrid",
                "aspect_ratio": "16:9",
                "bg_color": "#5C5D5B",
                "text_color": "#F8FAFC",
                "accent_color": "#36AC3A",
                "source_video": "Phim-kinh-di-BOUZUU-Gau-Review.mp4",
                "locked": False,
                "measurements": {"brightness": 79.0, "multiple": 0.18, "light": 0.01},
            }
            (tmp_dir / "legacy_bouzuu_test.json").write_text(json.dumps(legacy_json), encoding="utf-8")
            with patch.object(style_extractor, "STYLE_PRESETS_DIR", tmp_dir):
                loaded = style_extractor.get_style_preset("legacy_bouzuu_test")
                self.assertIsNotNone(loaded)
                assert loaded is not None
                self.assertEqual(loaded.style_dna.engine_family, "comic_rig_2d")
                self.assertEqual(loaded.style_dna.recommended_provider, "bouzuu_comic")
                self.assertEqual(loaded.style_dna.caption_style, "white_box")

    def test_real_template_videos_classify_into_distinct_families_when_present(self):
        bouzuu_files = list(VIDEO_TEMPLATE_DIR.glob("*BOUZUU*.mp4")) if VIDEO_TEMPLATE_DIR.is_dir() else []
        race_file = VIDEO_TEMPLATE_DIR / "video-mau1.mp4"
        if not bouzuu_files and not race_file.is_file():
            self.skipTest("No local video-template files present on this machine")

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(style_extractor, "STYLE_PRESETS_DIR", Path(tmp)):
                if race_file.is_file():
                    p_race = style_extractor.extract_style_preset_from_video(race_file, "Test Race")
                    self.assertEqual(p_race.style_dna.engine_family, "data_motion")
                    self.assertTrue(p_race.style_dna.reference_frames)
                if bouzuu_files:
                    p_bz = style_extractor.extract_style_preset_from_video(bouzuu_files[0], "Test Bouzuu")
                    self.assertEqual(p_bz.style_dna.engine_family, "comic_rig_2d")
                    self.assertEqual(p_bz.style_dna.caption_style, "white_box")
                    self.assertTrue(p_bz.style_dna.reference_frames)

    def test_prerender_qa_trims_overflow_headlines_and_heals_blank_frames(self):
        async def _run():
            with tempfile.TemporaryDirectory() as tmp:
                tmp_projects = Path(tmp)
                proj = Project(
                    id="preqa-test",
                    title="Kiểm thử Pre-QA",
                    aspect_ratio="16:9",
                    language="vi",
                    visual_provider="bouzuu_comic",
                    shots=[
                        Shot(
                            shot_id="1.1",
                            narration_vi="Lan ngồi trong quán cà phê chờ Nam.",
                            narration_en="Lan ngồi trong quán cà phê chờ Nam.",
                            visual_description_vi="Lan ngồi trong quán cà phê tối đèn.",
                            scene_template="bouzuu_comic",
                            duration_sec=5.0,
                            line_beats=[
                                LineBeat(
                                    word_index=0,
                                    world="room",
                                    action="sit",
                                    subject="person",
                                    headline="Một dòng tiêu đề quá dài vượt quá sáu mươi tư ký tự sẽ bị tràn ra ngoài hộp thẻ trắng trên màn hình dọc",
                                )
                            ],
                        )
                    ],
                )
                ensure_project_characters(proj)
                assets_dir = tmp_projects / proj.id / "assets"
                assets_dir.mkdir(parents=True, exist_ok=True)
                # Pre-seed a pitch-black defective preview frame to verify pixel audit + safe_stage auto-heal
                bad_jpg = assets_dir / "pre_1_1.jpg"
                Image.new("RGB", (480, 270), (1, 1, 1)).save(bad_jpg, format="JPEG")

                with patch.object(prerender_qa, "PROJECTS_DIR", tmp_projects), \
                     patch.object(pipeline, "PROJECTS_DIR", tmp_projects), \
                     patch.dict(os.environ, {"CINEBOARD_SKIP_PRERENDER_STILLS": "1", "CINEBOARD_SKIP_VISION_PRERENDER": "1"}):
                    report = await prerender_qa.run_prerender_qa_and_heal(proj, pipeline.composition_props)

                # Headline was auto-trimmed to clean length
                self.assertLessEqual(len(proj.shots[0].line_beats[0].headline), 64)
                # Defective black frame triggered safe_stage auto-heal on shot 1.1
                self.assertIn("1.1", report["healed_shots"])
                self.assertIn("safe_stage", proj.shots[0].scene_content.labels)
                self.assertTrue(proj.quality_checks.get("prerender_qa_ok"))
                self.assertTrue(proj.outputs.get("prerender_storyboard_sheet"))

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
