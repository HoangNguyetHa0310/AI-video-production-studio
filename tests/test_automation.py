import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from backend import main
from backend.models import Project, SceneContent, Shot, UpdateShotRequest
from backend.services.pipeline import inspect_render, step1_parse_storyboard, validate_storyboard
from backend.services.llm_director import generate_svg_illustration_for_shot
from backend.services.reference_analyzer import _build_structural_brief, _validate_source_url


def valid_shot(shot_id="1.1"):
    return {"shot_id": shot_id, "narration_en": "A story", "visual_description_vi": "Cảnh biển",
            "shot_type": "2d_cinematic", "art_prompt_en": "A ship at sea"}


class ValidationTests(unittest.TestCase):
    def test_reference_analysis_is_structural_and_url_is_restricted(self):
        self.assertEqual(_validate_source_url("https://youtu.be/abc"), "https://youtu.be/abc")
        self.assertEqual(_validate_source_url("https://vm.tiktok.com/abc"), "https://vm.tiktok.com/abc")
        with self.assertRaises(ValueError):
            _validate_source_url("https://example.com/video")
        brief = _build_structural_brief(
            {"duration_sec": 60, "width": 1920, "height": 1080, "fps": "30/1"},
            [(0, 4), (4, 11), (11, 21)],
        )
        self.assertIn("STRUCTURAL REFERENCE ONLY", brief)
        self.assertIn("do not copy", brief)

    def test_rejects_missing_and_duplicate_shots(self):
        for data in ({"shots": []}, {"shots": [valid_shot(), valid_shot()]},
                     {"shots": [{**valid_shot(), "narration_en": ""}]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate_storyboard(data)

    def test_rejects_missing_source_shot_and_invalid_graphic(self):
        source = "| **1.1** | a |\n| **1.2** | b |"
        with self.assertRaises(ValueError):
            validate_storyboard({"shots": [valid_shot()]}, source)
        graphic = {**valid_shot(), "shot_type": "motion_graphic", "motion_graphic": {"template": "naval_radar_map", "headline": "Position", "telemetry_label": "Signal", "bg_color": "red"}}
        with self.assertRaises(ValueError):
            validate_storyboard({"shots": [graphic]})
        graphic["motion_graphic"]["bg_color"] = "#081B29"
        with self.assertRaises(ValueError):
            validate_storyboard({"shots": [graphic]}, "| **1.1** | `#F2EAD3` |")

    def test_render_probe_checks_streams_and_dimensions(self):
        with tempfile.TemporaryDirectory() as directory:
            video = Path(directory) / "test.mp4"
            srt = Path(directory) / "test.srt"
            video.write_bytes(b"video")
            srt.write_text("subtitle")
            probe = unittest.mock.Mock(stdout=json.dumps({"format": {"duration": "10"}, "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080}, {"codec_type": "audio"}]}))
            with patch("backend.services.pipeline.subprocess.run", return_value=probe):
                checks = inspect_render(video, "16:9", 10, srt, True)
            self.assertTrue(all(v for k, v in checks.items() if k.endswith("_ok")))
            with patch("backend.services.pipeline.subprocess.run", side_effect=FileNotFoundError("ffprobe")):
                checks = inspect_render(video, "16:9", 10, srt, True)
            self.assertFalse(checks["video_ok"])
            self.assertIn("ffprobe_error", checks)


class RecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_storyboard_ignores_unused_count_and_preserves_animation(self):
        project = Project(id="test", title="City")
        board = {"shots": [
            {**valid_shot("1.2"), "scene_template": "parallax_city_walk",
             "scene_content": {"count": 0, "lighting": "night", "action": "closing", "speed": 0.8}},
            {**valid_shot("1.3"), "scene_template": "orbital_system", "scene_content": {"count": 1}},
            {**valid_shot("1.4"), "scene_template": "signal_network",
             "scene_content": {"count": 0, "labels": ["Power", "Traffic"]}},
        ]}
        with patch("backend.services.pipeline.load_project", return_value=project), \
             patch("backend.services.pipeline.save_project", return_value=project), \
             patch("backend.services.pipeline.build_storyboard_from_input", return_value=board):
            result = await step1_parse_storyboard("test")
        self.assertEqual(result.status, "ready_to_generate")
        city, orbit, network = result.shots
        self.assertEqual(city.scene_content, SceneContent(lighting="night", action="closing", speed=0.8))
        self.assertEqual(orbit.scene_content.count, 1)
        self.assertEqual(network.scene_content.labels, ["Power", "Traffic"])

    async def test_storyboard_rejects_invalid_count_when_used(self):
        for template, count in (("control_room", 0), ("orbital_system", 7)):
            board = {"shots": [{**valid_shot("1.5"), "scene_template": template,
                                "scene_content": {"count": count}}]}
            with self.subTest(template=template), \
                 patch("backend.services.pipeline.load_project", return_value=Project(id="test", title="City")), \
                 patch("backend.services.pipeline.save_project"), \
                 patch("backend.services.pipeline.build_storyboard_from_input", return_value=board), \
                 self.assertRaisesRegex(ValueError, r"Cảnh 1\.5 .*tham số hoạt hình"):
                await step1_parse_storyboard("test")

    async def test_scene_template_survives_storyboard_parsing(self):
        project = Project(id="test", title="City", raw_input="A commute", input_mode="idea")
        board = {"title": "City", "shots": [
            {**valid_shot("1.1"), "scene_template": "parallax_city_walk",
             "beats": [{"at_sec": 6, "framing": "close"}]},
            {**valid_shot("1.2"), "scene_template": "parallax_city_walk", "shot_type": "motion_graphic",
             "motion_graphic": {"template": "data_stat_card", "headline": "Count", "stat_value": "42"}},
            {**valid_shot("1.3"), "scene_template": "not_a_template",
             "beats": [{"at_sec": 4, "framing": "medium"}]},
        ]}
        with patch("backend.services.pipeline.load_project", return_value=project), \
             patch("backend.services.pipeline.save_project", return_value=project), \
             patch("backend.services.pipeline.build_storyboard_from_input", new_callable=AsyncMock, return_value=board):
            result = await step1_parse_storyboard("test")
        first, graphic, unknown = result.shots
        self.assertEqual(first.scene_template, "parallax_city_walk")
        self.assertEqual(first.beats, [])
        self.assertEqual(graphic.scene_template, "none")
        self.assertEqual(unknown.scene_template, "none")
        self.assertEqual(unknown.beats[0].framing, "medium")

    async def test_city_template_skips_image_generation(self):
        shot = Shot(shot_id="1.1", scene_template="parallax_city_walk")
        project = Project(id="test", title="City", shots=[shot])
        with tempfile.TemporaryDirectory() as directory, \
             patch("backend.services.pipeline.PROJECTS_DIR", Path(directory)), \
             patch("backend.services.pipeline.load_project", return_value=project), \
             patch("backend.services.pipeline.synthesize_voiceover_for_shot", return_value=(12, [])), \
             patch("backend.services.pipeline.synthesize_sfx_for_shot"), \
             patch("backend.services.pipeline.generate_visual_for_shot") as generate:
            await main.step2_generate_assets("test")
            await main.regenerate_shot_asset("test", "1.1", "all")
            generate.assert_not_awaited()
            self.assertEqual(shot.visual_source, "remotion_parallax_city_walk")
            self.assertEqual(shot.beats, [])
            self.assertEqual(shot.status, "ready")

    async def test_3d_template_is_reversible_and_respects_review_lock(self):
        shot = Shot(shot_id="1.4", image_url="/media/test/assets/coast.png", review_status="approved")
        project = Project(id="test", title="Dinosaurs", shots=[shot])
        enable = UpdateShotRequest(scene_template="cretaceous_coast")
        with patch.object(main, "load_project", return_value=project), patch.object(main, "save_project"):
            await main.api_update_shot("test", "1.4", enable)
            self.assertEqual(shot.scene_template, "cretaceous_coast")
            self.assertEqual(shot.review_status, "review")
            self.assertTrue(shot.image_url.endswith("/coast.png"))
            await main.api_update_shot("test", "1.4", UpdateShotRequest(scene_template="none"))
            self.assertEqual(shot.scene_template, "none")
            shot.review_status = "locked"
            with self.assertRaises(HTTPException) as locked:
                await main.api_update_shot("test", "1.4", enable)
            self.assertEqual(locked.exception.status_code, 409)
            shot.review_status = "review"
            shot.shot_type = "motion_graphic"
            with self.assertRaises(HTTPException) as graphic:
                await main.api_update_shot("test", "1.4", enable)
            self.assertEqual(graphic.exception.status_code, 400)

    async def test_svg_fallback_is_identified(self):
        with patch("backend.services.llm_director.call_claude_llm", new_callable=AsyncMock, side_effect=RuntimeError("offline")):
            svg, fallback = await generate_svg_illustration_for_shot(Shot(shot_id="1.1"))
        self.assertTrue(fallback)
        self.assertIn("<svg", svg)

    async def test_interrupted_projects_are_recoverable(self):
        project = Project(id="test", title="Test", status="rendering")
        with patch.object(main, "list_all_projects", return_value=[project]), patch.object(main, "save_project") as save:
            await main.mark_interrupted_projects()
        self.assertEqual(project.status, "error")
        self.assertIn("Tiếp tục", project.progress_message)
        save.assert_called_once_with(project)

    async def test_duplicate_jobs_blocked_and_reservation_released(self):
        main.reserve_project("test")
        try:
            with self.assertRaises(HTTPException) as raised:
                main.reserve_project("test")
            self.assertEqual(raised.exception.status_code, 409)
            await main.run_reserved("test", AsyncMock())
            self.assertNotIn("test", main._active_projects)
        finally:
            main._active_projects.discard("test")
