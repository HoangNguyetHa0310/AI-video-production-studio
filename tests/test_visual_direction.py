import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from PIL import Image

from backend import main
from backend.models import HeroVideoRequest, MotionGraphicSpec, Project, Shot
from backend.services import hero_video, llm_director, pipeline
from backend.services.visual_review import render_graphic, review_project


def scene(sid="1.1", **kwargs):
    return Shot(shot_id=sid, narration_en="Power and traffic depend on a network.",
                visual_description_vi="Hệ thống điều hành", art_prompt_en="Control room", **kwargs)


class DirectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_idea_and_svg_do_not_inject_old_subject(self):
        with patch.object(llm_director, "call_claude_llm", return_value='{"shots": []}') as call:
            await llm_director.build_storyboard_from_input("How hospitals work", "idea")
            call.return_value = "invalid svg"
            svg, procedural = await llm_director.generate_svg_illustration_for_shot(scene())
        for request in call.await_args_list:
            prompt = request.kwargs["system_prompt"] + request.kwargs["user_prompt"]
            self.assertNotRegex(prompt.lower(), r"naval|calypso|shark|sailor|seaplane|torpedo|philippine sea")
        self.assertTrue(procedural)
        self.assertTrue(ET.fromstring(svg).tag.endswith("svg"))
        self.assertNotEqual(svg, llm_director._procedural_fallback_svg(scene(atmosphere_vfx="dawn_glare"), 1920, 1080))

    async def test_director_parameters_and_no_key_notice(self):
        project = Project(id="demo", title="Network", input_mode="idea")
        board = {"shots": [scene(scene_template="signal_network", scene_content={
            "speed": 1.4, "labels": ["Power", "traffic"]}).model_dump()]}
        with patch.object(pipeline, "load_project", return_value=project), \
             patch.object(pipeline, "save_project", return_value=project), \
             patch("backend.services.visual_engine._is_mflux_available", return_value=False), \
             patch.object(pipeline, "get_settings") as settings, \
             patch.object(pipeline, "build_storyboard_from_input", return_value=board):
            settings.return_value.gemini_api_key = settings.return_value.fal_key = ""
            await pipeline.step1_parse_storyboard("demo")
        self.assertEqual(project.visual_provider, "auto")  # Preserve preference across retries.
        self.assertIn("vector", project.visual_notice)
        self.assertEqual(project.shots[0].scene_content.speed, 1.4)
        self.assertEqual(project.shots[0].scene_template, "signal_network")
        self.assertTrue(review_project(project, Path("."), "16:9")["editorial_ok"])

    def test_require_graphic_content(self):
        for kind, fields in {
            "quote_card": {"quote_text": "Power"},
            "vintage_journal_quote": {"quote_text": "Power"},
            "data_stat_card": {"stat_value": "42"},
            "map_focus": {"latitude": 0, "longitude": 0},
            "timeline": {"events": [{"date": "A", "label": "First"}, {"date": "B", "label": "Last"}]},
            "network": {"labels": ["Power", "traffic"]},
            "naval_radar_map": {"telemetry_label": "Signal"},
        }.items():
            graphic = scene(shot_type="motion_graphic").model_dump()
            graphic["motion_graphic"] = {"template": kind, "headline": "Power"}
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "1.1"):
                pipeline.validate_storyboard({"shots": [graphic]})
            graphic["motion_graphic"].update(fields)
            pipeline.validate_storyboard({"shots": [graphic]})

    def test_review_sources_resolution_and_per_shot_evidence(self):
        radar = MotionGraphicSpec(template="naval_radar_map", headline="Power", telemetry_label="Signal")
        project = Project(id="demo", title="Network", input_mode="script",
                          raw_input="| **1.1** | 13 billion |\n| **1.2** | radar |", shots=[
            scene(shot_type="motion_graphic", motion_graphic=radar),
            scene("1.2", shot_type="motion_graphic", motion_graphic=radar),
            scene("1.3", image_url="small.png", visual_source="flux_2d_free"),
            scene("1.4", image_url="large.png", visual_source="claude_2d_vector"),
        ])
        a, b, small, large = project.shots
        self.assertEqual(render_graphic(project, a).template, "network")
        self.assertEqual(render_graphic(project, b).template, "naval_radar_map")
        self.assertEqual(a.motion_graphic.template, "naval_radar_map")
        a.motion_graphic = MotionGraphicSpec(template="data_stat_card", headline="Power", stat_value="3 billion")
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (1280, 720)).save(Path(tmp) / "small.png")
            Image.new("RGB", (1920, 1080)).save(Path(tmp) / "large.png")
            checks = review_project(project, Path(tmp), "16:9")
        self.assertFalse(checks["editorial_ok"])
        self.assertEqual(checks["visual_source_count"], "2")
        self.assertIn("3 billion", str(a.review_notes))
        self.assertIn("1280×720", str(small.review_notes))
        self.assertIn("trộn 2 nguồn", str(large.review_notes))
        self.assertIn("1.4", checks["review_shots"])

    async def test_paid_video_requires_confirmation_and_caps_active_clips(self):
        project = Project(id="demo", title="Demo", shots=[
            scene(image_url="source.png"), scene("1.2"), scene("1.3")])
        with tempfile.TemporaryDirectory() as tmp, patch.object(main, "PROJECTS_DIR", Path(tmp)), \
             patch.object(main, "load_project", return_value=project), patch.object(main, "get_settings") as cfg, \
             patch.object(main, "generate_hero_video") as generate:
            cfg.return_value.fal_key = "test"
            folder = Path(tmp) / "demo/assets"
            folder.mkdir(parents=True)
            (folder / "source.png").touch()
            (folder / "source.hero.mp4").touch()  # Stale clip from a previous image.
            with self.assertRaises(HTTPException) as err:
                await main.api_hero_video("demo", "1.1", HeroVideoRequest(enabled=True))
            self.assertEqual(err.exception.status_code, 400)
            project.shots[1].hero_enabled = project.shots[2].hero_enabled = True
            with self.assertRaises(HTTPException) as err:
                await main.api_hero_video("demo", "1.1", HeroVideoRequest(enabled=True, confirm_cost=True))
            self.assertEqual(err.exception.status_code, 409)
            generate.assert_not_awaited()

    async def test_video_request_does_not_forward_credentials_to_download(self):
        def handle(request):
            if request.method == "POST":
                self.assertEqual(json.loads(request.content)["duration"], 5)
                self.assertEqual(request.headers["authorization"], "Key test")
                return httpx.Response(200, json={"video": {"url": "https://v3.fal.media/clip.mp4"}})
            self.assertNotIn("authorization", request.headers)
            return httpx.Response(200, content=b"test-clip")

        client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
        with tempfile.TemporaryDirectory() as tmp, patch.object(hero_video.httpx, "AsyncClient", return_value=client), \
             patch.object(hero_video, "_verify_clip") as verify:
            source, output = Path(tmp) / "source.png", Path(tmp) / "out.mp4"
            source.write_bytes(b"fixture")
            await hero_video.generate_hero_video(source, output, "Move", "test")
            verify.assert_called_once()
            self.assertEqual(output.read_bytes(), b"test-clip")
