import json
import re
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from tempfile import TemporaryDirectory

from backend.models import Shot, VisualBeat
from backend.services.llm_director import build_storyboard_from_input
from backend.services.pipeline import _fit_beats_to_duration, _parse_beats
from backend.services import visual_engine


SAMPLE = Path(__file__).resolve().parents[1] / "docs/sample-storyboard-uss-indianapolis.md"


class StoryboardTests(unittest.IsolatedAsyncioTestCase):
    async def test_script_request_and_json_round_trip(self):
        source = SAMPLE.read_text(encoding="utf-8")
        ids = re.findall(r"\*\*(1\.\d+)\*\*", source)
        self.assertEqual(ids, [f"1.{i}" for i in range(1, 9)])
        shots = [{"shot_id": shot_id, "timing_hint": "0:00 – 0:16",
                  "narration_vi": "Lời bình", "narration_en": "Narration",
                  "visual_description_vi": "Hình ảnh", "camera_description_vi": "Góc máy",
                  "sfx_description_vi": "Âm thanh"} for shot_id in ids]
        shots[2].update(shot_type="motion_graphic", motion_graphic={"template": "naval_radar_map", "bg_color": "#081B29"})
        shots[6].update(shot_type="motion_graphic", motion_graphic={"template": "vintage_journal_quote", "bg_color": "#F2EAD3", "accent_color": "#C93B2B"})
        with patch("backend.services.llm_director.get_settings") as settings, \
             patch("backend.services.llm_director.call_llm", new_callable=AsyncMock, return_value=json.dumps({"shots": shots})) as call:
            settings.return_value.llm_provider = "nhubcode"
            result = await build_storyboard_from_input(source)
        self.assertEqual([s["shot_id"] for s in result["shots"]], ids)
        parsed = [Shot.model_validate(s) for s in result["shots"]]
        self.assertEqual(parsed[2].motion_graphic.bg_color, "#081B29")
        self.assertEqual(parsed[6].motion_graphic.accent_color, "#C93B2B")
        self.assertIn(source, call.await_args.kwargs["user_prompt"])
        self.assertIn("Preserve any supplied hex colors", call.await_args.kwargs["user_prompt"])

    async def test_explicit_sketch_keeps_full_prompt_and_uses_only_vector(self):
        shot = Shot(shot_id="1.1", art_prompt_en="subject " * 30 + "distinctive amber palette")
        with TemporaryDirectory() as folder, patch.object(visual_engine, "get_settings") as settings, \
             patch.object(visual_engine, "_is_mflux_available", return_value=False), \
             patch.object(visual_engine, "_rasterize_svg_to_png"), \
             patch.object(visual_engine.httpx, "AsyncClient") as client, \
             patch.object(visual_engine, "generate_svg_illustration_for_shot", return_value=("<svg/>", False)) as draw:
            settings.return_value.gemini_api_key = settings.return_value.fal_key = ""
            for ratio, size in [("16:9", (1920, 1080)), ("9:16", (1080, 1920))]:
                _, tag, _ = await visual_engine.generate_visual_for_shot(shot, Path(folder) / "scene.png", ratio, visual_provider="svg_2d")
                self.assertEqual(tag, "ollama_2d_vector")
                args = draw.await_args.kwargs
                self.assertEqual((args["width"], args["height"]), size)
                self.assertTrue(args["shot"].art_prompt_en.endswith("distinctive amber palette"))
            client.assert_not_called()


class BeatTests(unittest.TestCase):
    def test_parse_beats_drops_invalid_entries_and_sorts(self):
        beats = _parse_beats([
            {"at_sec": 12, "framing": "close", "focus_x": 4, "focus_y": -2},
            {"at_sec": "bad", "framing": "wide"},
            {"at_sec": "NaN"},
            {"at_sec": "inf"},
            {"at_sec": 4, "framing": "unknown", "cut": "false"},
            "not-a-dict",
        ])
        self.assertEqual([beat.at_sec for beat in beats], [4.0, 12.0])
        self.assertEqual(beats[0].framing, "wide")
        self.assertFalse(beats[0].cut)
        self.assertEqual(beats[1].framing, "close")
        self.assertEqual(beats[1].focus_x, 0.88)
        self.assertEqual(beats[1].focus_y, 0.12)

    def test_fit_beats_rescales_short_plans_to_real_duration(self):
        shot = Shot(shot_id="1.1", duration_sec=30.0, beats=[VisualBeat(at_sec=4), VisualBeat(at_sec=8)])
        _fit_beats_to_duration(shot)
        self.assertEqual(len(shot.beats), 2)
        self.assertAlmostEqual(shot.beats[-1].at_sec, 29.0, delta=0.1)

    def test_shorter_voice_keeps_final_reframing_and_is_stable_on_render(self):
        shot = Shot(shot_id="1.2", duration_sec=9, beats=[
            VisualBeat(at_sec=6), VisualBeat(at_sec=12, framing="close"),
        ])
        _fit_beats_to_duration(shot)
        self.assertEqual([beat.at_sec for beat in shot.beats], [4, 8])
        self.assertEqual(shot.beats[-1].framing, "close")
        _fit_beats_to_duration(shot)
        self.assertEqual([beat.at_sec for beat in shot.beats], [4, 8])

    def test_fit_beats_falls_back_to_auto_plan_for_long_shots(self):
        shot = Shot(shot_id="1.3", duration_sec=32.5)
        _fit_beats_to_duration(shot)
        self.assertGreaterEqual(len(shot.beats), 4)
        self.assertTrue(all(0.08 < beat.at_sec < 32.5 for beat in shot.beats))

    def test_templated_and_graphic_shots_have_no_beats(self):
        templated = Shot(shot_id="1.5", duration_sec=20.0, scene_template="parallax_city_walk",
                         beats=[VisualBeat(at_sec=5)])
        graphic = Shot(shot_id="1.6", duration_sec=20.0, shot_type="motion_graphic",
                       beats=[VisualBeat(at_sec=5)])
        _fit_beats_to_duration(templated)
        _fit_beats_to_duration(graphic)
        self.assertEqual(templated.beats, [])
        self.assertEqual(graphic.beats, [])


if __name__ == "__main__":
    unittest.main()
