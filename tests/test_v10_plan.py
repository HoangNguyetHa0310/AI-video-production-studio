import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from PIL import Image

from backend import main
from backend.models import Project, Shot, SubShot, WordTimestamp
from backend.services import art_library as art, pipeline, visual_engine
from backend.services.llm_director import schedule_sub_shots
from backend.services.speech_timing import event_times, match_transcript, phrase_words
from backend.services.storyboard_table import _assemble


def picture(blank=False):
    image = Image.new("RGB", (800, 480), "navy")
    if not blank:
        image.paste("orange", (50, 25, 450, 430))
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


class StudioArtTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(art, "LIBRARY", root / "library"))
        art.LIBRARY.mkdir()
        for module in (pipeline, main):
            self.enterContext(patch.object(module, "PROJECTS_DIR", root))
        self.shot = Shot(shot_id="Z9", duration_sec=5, image_queries=["red panda"])
        self.project = Project(id="fixture", title="Test", visual_provider="library", shots=[self.shot])
        self.assets = root / self.project.id / "assets"
        self.assets.mkdir(parents=True)

    async def test_offline_lookup_no_image_model_or_network(self):
        (art.LIBRARY / "Red_panda-branch.jpg").write_bytes(picture())
        with patch.object(pipeline, "generate_visual_for_shot", side_effect=AssertionError), \
             patch.object(art, "search_openverse_images", side_effect=AssertionError):
            await pipeline._artwork(self.project, self.shot, "16:9")
            self.assertEqual(self.shot.visual_source, "library")
            self.assertEqual(pipeline.check_artwork(self.project), ["Z9"])
            self.shot.review_status = "approved"
            self.assertFalse(pipeline.check_artwork(self.project))
            self.shot.image_queries = ["greenhouse"]
            await pipeline._artwork(self.project, self.shot, "16:9")
            self.assertIsNone(self.shot.image_url)
            self.assertIn("greenhouse", self.shot.visual_warning)
            self.assertTrue(await pipeline._pause_for_art(self.project))

    async def test_archive_domain_license_attribution_and_reuse(self):
        row = dict(url="https://upload.wikimedia.org/demo.jpg", title="Solar panel",
                   license="CC0", width=1600, height=900, attribution="Author · CC0")
        with patch.object(art, "search_openverse_images", return_value=[
                dict(row, license="BY-NC"), dict(row, url="https://example.org/wrong"),
                dict(row, title="Wind farm"), row]) as search, \
             patch.object(art, "_download", return_value=picture()) as fetch:
            for online, ratio in [(True, "16:9"), (False, "9:16")]:
                tag, credit = await art.select_art("Solar panels wide view", self.assets / "x.png", ratio, online, set())
                self.assertEqual((tag, credit), ("openverse", "Author · CC0"))
            fetch.assert_awaited_once_with(row["url"])
            search.assert_awaited_once()
            with Image.open(self.assets / "x.png") as img:
                self.assertEqual(img.size, (1080, 1920))

    async def test_replace_one_picture_without_touching_neighbors_or_locked_shot(self):
        self.shot.sub_shots = [SubShot(sub_shot_id=str(i), image_url="old.png") for i in range(2)]
        self.shot.voice_url = "/media/fixture/assets/voice.mp3"
        self.shot.sfx_url = "sfx.wav"
        pipeline.save_project(self.project)
        async def send(blank=False):
            file = UploadFile(file=io.BytesIO(picture(blank)), filename="../test.png")
            return await main.api_replace_art(self.project.id, "Z9", 1, file, "", False)
        with self.assertRaises(HTTPException):
            await send(True)
        result = await send()
        saved = pipeline.load_project(self.project.id)
        a, b = saved.shots[0].sub_shots
        self.assertEqual(a.image_url, "old.png")
        self.assertEqual(b.image_url, result["image"])
        self.assertEqual(saved.shots[0].voice_url, self.shot.voice_url)
        saved.shots[0].review_status = "locked"
        pipeline.save_project(saved)
        with self.assertRaises(HTTPException) as err:
            await send()
        self.assertEqual(err.exception.status_code, 409)

    async def test_same_prompt_new_model_new_art(self):
        self.project.visual_provider = "gemini"
        async def generate(out_png, **kwargs):
            out_png.write_bytes(picture())
            return out_png, "test", ""
        with patch.object(pipeline, "get_settings") as settings, \
             patch.object(pipeline, "generate_visual_for_shot", side_effect=generate) as generate_mock:
            for model in ["alpha", "alpha", "beta"]:
                settings.return_value.gemini_image_model = model
                await pipeline._artwork(self.project, self.shot, "16:9")
            self.assertEqual(generate_mock.await_count, 2)

    def test_bad_sub_image_blocks_approved_and_sketch(self):
        for idx in (0, 1):
            (self.assets / f"{idx}.png").write_bytes(picture(blank=idx == 1))
        self.shot.sub_shots = [SubShot(sub_shot_id=str(i), image_url=f"{i}.png") for i in (0, 1)]
        self.shot.review_status = "approved"
        self.assertEqual(pipeline.check_artwork(self.project), ["Z9"])
        self.shot.sub_shots.pop()
        self.shot.sub_shots[0].visual_source = "ollama_2d_vector"
        self.assertEqual(pipeline.check_artwork(self.project), ["Z9"])

    def test_empty_portrait_crop_rejected_even_if_landscape_has_color(self):
        image = Image.new("RGB", (800, 480), "navy")
        image.paste("orange", (50, 25, 200, 430))
        buf = io.BytesIO()
        image.save(buf, "PNG")
        with self.assertRaisesRegex(ValueError, "một màu"):
            art.import_image(buf.getvalue(), self.assets / "crop.png", "9:16")
        self.assertFalse((self.assets / "crop.png").exists())

    def test_explicit_provider_isolated(self):
        for name in ("gemini", "openai", "mflux"):
            self.assertEqual(visual_engine._resolve_provider_order(name), [name])


class SpeechTests(unittest.TestCase):
    def test_trigger_from_unrelated_script(self):
        shot = Shot(shot_id="B12", duration_sec=10, sfx_tags=["ship_horn"],
                    cut_phrases=["The train"], cue_phrases={"ship_horn": "train departs"},
                    image_queries=["station", "train"])
        shot.word_timestamps = phrase_words("All aboard. The train departs.",
                                             [(330, 1930), (3700, 6700)], "en")
        self.assertEqual(event_times(shot)["cut_1"], 3.7)
        self.assertEqual(schedule_sub_shots(shot)[1]["start_sec"], 3.7)
        self.assertEqual(event_times(shot)["ship_horn"], shot.word_timestamps[3].start_ms/1000)
        shot.cue_phrases["ship_horn"] = "missing phrase"
        self.assertNotIn("ship_horn", event_times(shot))

    def test_quote_not_percentage_and_no_doubled_lead(self):
        shot = Shot(shot_id="X", duration_sec=7, motion_graphic={
            "template": "vintage_journal_quote", "quote_text": "Bình minh."})
        shot.word_timestamps = phrase_words("Năm 1956. ‘Bình minh.’", [(250, 2300), (5000, 6200)], "vi")
        self.assertEqual(event_times(shot), {"quote": 5., "underline": 6.2})
        self.assertEqual(shot.word_timestamps[0].start_ms, 250)
        self.assertEqual(shot.word_timestamps[1].word, "1956.")
        self.assertFalse(match_transcript("Earth", [WordTimestamp(word="Mars", start_ms=250, end_ms=320)], 1))

    def test_six_columns_keep_action_when_director_omits_art(self):
        row = ["V2", "", "Night falls.", "Lights go out", "Pan", ""]
        result = _assemble(row, dict(camera_motion="closeup_pan", sfx_tags=[], art_prompts_en=[],
                                     atmosphere_vfx="none", image_queries=["city"]), "en", "en")
        self.assertEqual(result["art_prompt_en"], row[3])
        self.assertEqual(result["image_queries"], ["city"])
