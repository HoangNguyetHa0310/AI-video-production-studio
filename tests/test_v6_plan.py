"""Integration tests for the saved storyboard, offline assets and review cycle."""
import io
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException, UploadFile
from PIL import Image

from backend import main
from backend.config import FFMPEG_BIN
from backend.models import (MotionGraphicSpec, Project, ReviewShotRequest, Shot,
                            UpdateShotRequest, WordTimestamp)
from backend.services import pipeline as p, visual_engine, visual_review
from backend.services.llm_director import schedule_sub_shots, shorten_narration
from backend.services.reference_features import classify_reference
from backend.services.voice_engine import _fallback_proportional_words


def race():
    return MotionGraphicSpec(template="star_trail_race", data_race={
        "entities": [{"id": "a", "name": "Alpha"}, {"id": "b", "name": "Beta"}],
        "keyframes": [
            {"at_sec": 50, "leader_id": "b", "scores": {"a": 30, "b": 20}},
            {"at_sec": 60, "scores": {"a": 30, "b": 45}},
        ]})


class StudioTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for module in (p, main):
            self.enterContext(patch.object(module, "PROJECTS_DIR", self.folder))
        self.enterContext(patch.object(main, "VIDEO_TEMPLATE_DIR", self.folder))
        self.enterContext(patch.object(main, "list_template_videos", return_value=[]))
        self.enterContext(patch.object(p, "get_settings", return_value=SimpleNamespace(asset_concurrency=1, llm_model="test")))
        self.enterContext(patch.object(visual_review, "get_settings", return_value=SimpleNamespace(gemini_api_key="")))
        self.spoken, self.images = [], []

        async def record(text, voice_id, out_audio_path):
            self.spoken.append(text)
            out_audio_path.write_bytes(b"voice")
            duration = 14.3 if text.endswith("long") else 3.3
            return duration, _fallback_proportional_words(text, duration)

        async def art(*, out_png, prompt_override, **kwargs):
            self.images.append(prompt_override)
            image = Image.new("RGB", (1920, 1080), "navy")
            image.paste("white", (0, 0, 300 + len(self.images) * 50, 1080))
            image.save(out_png)
            return out_png, "test_raster", ""

        self.enterContext(patch.object(p, "synthesize_voiceover_for_shot", record))
        self.enterContext(patch.object(p, "generate_visual_for_shot", art))

    async def test_storyboard_to_wav_srt_props_both_languages_and_checkpoint(self):
        for lang in ("en", "vi"):
            self.spoken.clear()
            self.images.clear()
            project = p.create_project_record("script", language=lang, visual_provider="auto")
            first = "Tàu chìm long" if lang == "vi" else "Sinking long"
            subs = [dict(sub_shot_id="1.1" + name, art_prompt_en=name, visual_focus="move " + name,
                         camera_motion="closeup_pan") for name in ("A", "B")]
            shots = [
                dict(shot_id="1.1", narration_en="Sinking long", narration_vi="Tàu chìm long",
                     shot_type="2d_cinematic", visual_description_vi="Tàu chìm", art_prompt_en="parent",
                     sub_shots=subs, sfx_tags=["night_waves"]),
                dict(shot_id="1.2", narration_en="Alpha Beta", narration_vi="Một Beta",
                     shot_type="motion_graphic", visual_description_vi="Đua", motion_graphic=race().model_dump()),
            ]
            with patch.object(p, "build_storyboard_from_input", return_value={"shots": shots}):
                await p.step1_parse_storyboard(project.id)
            project = await p.step2_generate_assets(project.id)
            self.assertEqual(project.status, "assets_ready", project.progress_message)
            self.assertEqual(self.spoken[0], first)
            self.assertEqual(self.images, ["A", "B"])
            a, b = project.shots
            self.assertEqual([s.sub_shot_id for s in a.sub_shots], ["1.1A", "1.1B"])
            self.assertEqual(a.sub_shots[-1].visual_focus, "move B")
            self.assertEqual(a.sub_shots[-1].camera_motion, "closeup_pan")
            self.assertTrue(all(s.end_sec - s.start_sec <= 8 for s in a.sub_shots))
            props = p.composition_props(project)
            shot = props["shots"][0]
            self.assertEqual(shot, p.composition_props(project, a)["shots"][0])
            self.assertEqual(shot["narration_en"], first)
            self.assertEqual(len({s["asset_rel_path"] for s in shot["sub_shots"]}), 2)
            self.assertIn(first, p._local_asset(project, project.outputs["srt"]).read_text())
            for item in project.shots:
                with wave.open(str(p._local_asset(project, item.sfx_url))) as wav:
                    self.assertAlmostEqual(wav.getnframes()/wav.getframerate(), item.duration_sec, places=4)
                    if item is b:
                        # The first audible event uses the exact local time sent to the renderer.
                        timing = props["shots"][1]["motion_graphic"]["data_race"]["keyframes"][1]["at_sec"]
                        self.assertEqual(timing, b.word_timestamps[-1].start_ms / 1000)
                        self.assertFalse(any(wav.readframes(int(timing * wav.getframerate()))))
                        self.assertTrue(any(wav.readframes(wav.getframerate() // 30)))
            await main.api_review_shot(project.id, "1.1", ReviewShotRequest(locked=True))
            again = await p.step2_generate_assets(project.id)
            self.assertEqual(again.shots[0].voice_url, a.voice_url)
            self.assertEqual(len(self.spoken), 2)
            for req in (UpdateShotRequest(narration_en="edited"), UpdateShotRequest(sfx_tags=[]),
                        UpdateShotRequest(camera_motion="closeup_pan")):
                with self.assertRaises(HTTPException) as err:
                    await main.api_update_shot(project.id, "1.1", req)
                self.assertEqual(err.exception.status_code, 409)
            await main.api_review_shot(project.id, "1.1", ReviewShotRequest(locked=False))
            await main.api_update_shot(project.id, "1.1", UpdateShotRequest(**{"narration_" + lang: "Edited long"}))
            edited = p.load_project(project.id)
            self.assertFalse(edited.outputs)
            self.assertFalse(edited.shots[0].word_timestamps)
            self.assertIsNone(edited.shots[0].voice_url)
            self.assertIsNone(edited.shots[0].sfx_url)
            self.assertEqual(edited.shots[0].image_url, a.image_url)
            new = await p.regenerate_shot_asset(project.id, "1.1", "audio")
            self.assertEqual(self.spoken[-1], "Edited long")
            self.assertEqual(new.shots[1].voice_url, b.voice_url)
            self.assertEqual(self.images, ["A", "B"])
            new = await p.regenerate_shot_asset(project.id, "1.2", "audio")
            self.assertTrue(p._exists(new, new.shots[1].sfx_url))
            self.assertIn("Edited long", p._local_asset(new, new.outputs["srt"]).read_text())

    async def test_all_artwork_and_ratio_cache(self):
        project = p.create_project_record("script", visual_provider="auto")
        (p.project_dir(project.id) / "assets").mkdir()
        shot = Shot(shot_id="1.1", sub_shots=[
            {"sub_shot_id": str(i), "art_prompt_en": str(i)} for i in range(6)])
        for ratio in ("16:9", "9:16", "16:9"):
            await p._artwork(project, shot, ratio)
            self.assertIn(ratio.replace(":", "x"), shot.image_url)
        self.assertEqual(len(self.images), 12)
        self.assertEqual(len({s.image_url for s in shot.sub_shots}), 6)
        await p._artwork(project, shot, "16:9", regenerate=True)
        self.assertEqual(len(self.images), 18)

    async def test_late_black_frames_and_no_vision(self):
        clip = self.folder / "tail.mp4"
        subprocess.run([FFMPEG_BIN, "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=10:d=16",
                        "-f", "lavfi", "-i", "color=black:s=160x90:r=10:d=8",
                        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
                        "-c:v", "libx264", "-preset", "ultrafast", str(clip)], check=True)
        report = await visual_review.run_vision_self_qa(clip, self.folder / "qa.jpg")
        self.assertFalse(report["qa_ok"])
        self.assertEqual(report["sampled_frames"], 240)
        self.assertEqual(report["vision_verdict"], "skipped")
        self.assertIsNone(report["vision_score"])
        project = Project(id="test", title="test", shots=[
            Shot(shot_id="1.1", end_sec=16), Shot(shot_id="1.2", start_sec=16, end_sec=24)])
        visual_review.apply_qa(project, report)
        self.assertFalse(project.quality_checks["vision_qa_score"])
        self.assertIn({"shot_id": "1.2", "at_sec": 16, "label": "Khung đen"}, project.qa_events)
        self.assertFalse(visual_review.render_self_qa(self.folder / "missing.mp4")["qa_ok"])
        first, second = [await main.api_upload_template_video(UploadFile(filename="same.mp4",
                         file=io.BytesIO(clip.read_bytes()))) for _ in range(2)]
        self.assertNotEqual(first["filename"], second["filename"])
        with self.assertRaises(HTTPException):
            await main.api_upload_template_video(UploadFile(filename="bad.mp4", file=io.BytesIO(b"bad")))
        self.assertFalse(list(self.folder.glob("*.part")))

    async def test_locked_preset_and_local_only(self):
        project = p.create_project_record("idea", style_preset_id="star_trail_race")
        self.assertEqual(p.load_project(project.id).style_snapshot.visual_mode, "data_race")
        parsed = {"shots": [dict(shot_id="1", narration_en="Hello", visual_description_vi="City",
                                  shot_type="2d_cinematic", art_prompt_en="A city")]}
        with patch.object(p, "build_storyboard_from_input", return_value=parsed):
            with self.assertRaisesRegex(ValueError, "không khớp"):
                await p.step1_parse_storyboard(project.id)
        with patch.object(visual_engine, "_is_mflux_available", return_value=False),              patch.object(visual_engine, "generate_svg_illustration_for_shot", new_callable=AsyncMock) as svg:
            with self.assertRaisesRegex(RuntimeError, "MFLUX"):
                await visual_engine.generate_visual_for_shot(Shot(shot_id="1"), self.folder / "x.png",
                                                             visual_provider="mflux")
            svg.assert_not_awaited()

    async def test_shortening_preserves_numbers_and_translation(self):
        shot = Shot(shot_id="a", narration_en="We counted about 23 ships in the harbor.")
        with patch("backend.services.llm_director.call_llm",
                   return_value='{"a":{"text":"23 ships.","vi":"23 tàu."}}'):
            self.assertEqual(await shorten_narration([shot], "en", .6), {"a": ("23 ships.", "23 tàu.")})
            shot.narration_en = "We counted about 24 ships."
            self.assertFalse(await shorten_narration([shot], "en", .6))

    def test_timing_idempotency_ties_and_bounds(self):
        shot = Shot(shot_id="a", shot_type="motion_graphic", duration_sec=4, motion_graphic=race(),
                    word_timestamps=[WordTimestamp(word="Beta", start_ms=2200, end_ms=2800),
                                     WordTimestamp(word="Beta", start_ms=1200, end_ms=1800)])
        p._normalize_data_race_continuity([shot], "vi")
        keys = shot.motion_graphic.data_race.keyframes
        self.assertEqual([(k.leader_id, k.at_sec, k.lead_changes) for k in keys], [("a", 0, 0), ("b", 2.2, 1)])
        original = shot.model_dump()
        p._normalize_data_race_continuity([shot], "vi")
        self.assertEqual(shot.model_dump(), original)
        keys[1].scores["a"] = 45
        keys[1].date_label = "03"
        shot.word_timestamps = [WordTimestamp(word="3", start_ms=1720, end_ms=1850)]
        p._normalize_data_race_continuity([shot], "vi")
        self.assertEqual((keys[1].leader_id, keys[1].lead_changes, keys[1].at_sec), ("a", 0, 1.72))
        shot.word_timestamps = []
        shot.duration_sec = 15
        p._normalize_data_race_continuity([shot], "vi")
        self.assertAlmostEqual(keys[1].at_sec, 13.2)
        shot.word_timestamps = [WordTimestamp(word="early", start_ms=1000, end_ms=3000)]
        self.assertTrue(all(s["end_sec"] - s["start_sec"] <= 8 for s in schedule_sub_shots(shot)))

    def test_multiple_reference_signals(self):
        metrics = dict(samples=120, movement=.8, multiple=.91, hud=.88, light=0, top=.02, middle=.03)
        self.assertEqual(classify_reference(metrics), ("data_race", True))
        self.assertEqual(classify_reference(dict(metrics, hud=.17)), ("hybrid", False))
        self.assertEqual(classify_reference(dict(metrics, light=.96, multiple=0)), ("motion_graphic_ui", True))

    async def test_idea_adjusts_only_once_and_script_is_unchanged(self):
        for mode in ("idea", "script"):
            project = p.create_project_record("text", input_mode=mode, target_duration_sec=30)
            project.shots = [Shot(shot_id=str(i), shot_type="motion_graphic", narration_en="text",
                                  motion_graphic=MotionGraphicSpec(template="explainer_card", headline="text"))
                             for i in range(6)]
            p.save_project(project)
            first = await p.step2_generate_assets(project.id)
            second = await p.step2_generate_assets(project.id)
            self.assertEqual(first.total_duration_sec, second.total_duration_sec)
            self.assertEqual(first.duration_adjusted, mode == "idea")
            self.assertEqual(first.total_duration_sec, 25.92 if mode == "idea" else 24)
            self.assertTrue(first.quality_checks["duration_warning"])

    def test_authoritative_scores_are_used_and_missing_dates_rejected(self):
        from backend.services.race_table import apply_scores, read_scores
        raw = ("date,entity,score,unit,source\n01,Alpha,51,points,report A\n01,Beta,37,points,report A\n"
               "02,Alpha,54,points,report B\n02,Beta,82,points,report B")
        data = read_scores(raw)
        spec = race().data_race
        with self.assertRaises(ValueError):
            apply_scores([spec], data)
        for key, date in zip(spec.keyframes, ["01", "02"]):
            key.date_label = date
        apply_scores([spec], data)
        self.assertEqual(spec.keyframes[1].scores, {"a": 54, "b": 82})
        self.assertEqual(spec.keyframes[1].sources["b"], "report B")
        with self.assertRaises(ValueError):
            read_scores(raw.replace("82", "nan"))
        with self.assertRaises(ValueError):
            read_scores(raw.replace("82,points", "82,percent"))

    def test_unfinished_mflux_download_never_runs_or_falls_back_to_cloud(self):
        self.assertEqual(visual_engine._resolve_provider_order("mflux"), ["mflux"])
        with patch.object(visual_engine, "_is_mflux_available", return_value=True),              patch.object(visual_engine, "_mflux_health", return_value={"weights_detected": False}):
            self.assertFalse(visual_engine.illustration_available(SimpleNamespace()))
            self.assertTrue(visual_engine.illustration_available(SimpleNamespace(openai_api_key="test")))

    def test_technical_result_is_independent_of_vision(self):
        project = Project(id="test", title="QA")
        visual_review.apply_qa(project, dict(technical_ok=True, qa_ok=False, vision_checked=True,
                                           vision_verdict="needs_fix", vision_score=67, retry_shot_ids=["1.2"]))
        self.assertTrue(project.quality_checks["self_qa_ok"])
        self.assertFalse(project.quality_checks["vision_ok"])
        visual_review.apply_qa(project, dict(qa_ok=True, vision_checked=False, vision_verdict="skipped"))
        self.assertEqual(project.quality_checks["vision_retry_shots"], "")
        self.assertNotIn("vision_ok", project.quality_checks)

    def test_six_column_examples_keep_original_lines_quotes_and_colors(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        city = (docs / "sample-storyboard-six-minutes-ahead.md").read_text()
        parsed = {"shots": [{"shot_id": "1.7", "narration_en": "paraphrase"}]}
        p._preserve_script_rows(parsed, city, "en")
        self.assertEqual(parsed["shots"][0]["narration_en"],
                         "I grabbed the emergency lantern and ran upstairs. The roof was empty.")
        sea = (docs / "sample-storyboard-uss-indianapolis.md").read_text()
        parsed = {"shots": [{"shot_id": "1.7", "shot_type": "motion_graphic",
                             "motion_graphic": {"template": "vintage_journal_quote",
                                                "bg_color": "#F2EAD3", "accent_color": "#C93B2B"}}]}
        p._preserve_script_rows(parsed, sea, "en")
        graphic = parsed["shots"][0]["motion_graphic"]
        self.assertEqual(graphic["quote_text"], "Đây là loài nguy hiểm nhất trong tất cả các loài cá mập.")
        self.assertEqual((graphic["bg_color"], graphic["accent_color"]), ("#F2EAD3", "#C93B2B"))
