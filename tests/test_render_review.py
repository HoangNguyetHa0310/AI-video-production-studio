import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from backend.models import Project, Shot, VisualBeat, WordTimestamp
from backend.services import pipeline
from backend.services.visual_engine import _save_and_upscale_image, limit_artwork_zoom
from backend.services.voice_engine import export_srt_subtitles


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_render_saves_legacy_beats_and_omits_them_from_templates(self):
        project = Project(id="legacy", title="Review", shots=[
            Shot(shot_id="1.5", duration_sec=28.55, image_url="/media/legacy/assets/a_16x9.png"),
            Shot(shot_id="1.6", scene_template="parallax_city_walk", beats=[VisualBeat(at_sec=3)]),
            Shot(shot_id="1.7", shot_type="motion_graphic"),
        ])
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(pipeline, "PROJECTS_DIR", Path(directory)), \
             patch.object(pipeline, "generate_visual_for_shot", side_effect=AssertionError("export regenerated art")), \
             patch.object(pipeline, "_render_frames"), \
             patch.object(pipeline, "build_master_soundtrack"), \
             patch.object(pipeline.subprocess, "run", return_value=pipeline.subprocess.CompletedProcess([], 0)), \
             patch.object(pipeline, "inspect_render", return_value={"file_ok": True}):
            folder = pipeline.project_dir(project.id)
            (folder / "assets").mkdir(parents=True)
            image = Image.new("RGB", (1280, 720), "navy")
            image.paste("orange", (200, 150, 850, 560))
            image.save(folder / "assets/a_16x9.png")
            pipeline.save_project(project)
            await pipeline.step3_render_video(project.id)
            saved = pipeline.load_project(project.id)
            props = json.loads((folder / "work/remotion_props_16x9.json").read_text())
            still, template, graphic = props["shots"]
            self.assertTrue(still["limit_zoom"])
            self.assertTrue(still["beats"])
            self.assertEqual(still["beats"], [b.model_dump() for b in saved.shots[0].beats])
            self.assertEqual(template["beats"], [])
            self.assertEqual(graphic["beats"], [])
            self.assertEqual(saved.shots[1].beats, project.shots[1].beats)
            await pipeline.step3_render_video(project.id)
            self.assertEqual(pipeline.load_project(project.id).shots[0].beats, saved.shots[0].beats)

    def test_original_dimensions_survive_png_upscaling(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "scene.png"
            Image.new("RGB", (1920, 1080)).save(path)
            self.assertTrue(limit_artwork_zoom(path, "flux_2d_free"))
            self.assertFalse(limit_artwork_zoom(path, "claude_2d_vector"))
            for size in ((1280, 720), (1920, 1080)):
                raw = BytesIO()
                Image.new("RGB", size).save(raw, format="PNG")
                _save_and_upscale_image(raw.getvalue(), path, 1920, 1080)
                self.assertEqual(limit_artwork_zoom(path, "flux_2d_free"), size[0] == 1280)

    def test_srt_restores_punctuation_and_uses_global_time(self):
        shot = Shot(shot_id="1.5", narration_en="Quiet, now. Go!", start_sec=130.11,
                    word_timestamps=[
                        WordTimestamp(word=w, start_ms=250 + i * 300, end_ms=500 + i * 300)
                        for i, w in enumerate(["Quiet", "now", "Go"])
                    ])
        with tempfile.TemporaryDirectory() as directory:
            srt = export_srt_subtitles([shot], Path(directory) / "subtitles.srt").read_text()
            self.assertIn("00:02:10,360 --> 00:02:10,960", srt)
            self.assertIn("Quiet, now.\n\n2\n", srt)
            self.assertIn("Go!", srt)
