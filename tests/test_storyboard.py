import json
import re
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from urllib.parse import unquote, urlsplit

from backend.models import Shot
from backend.services.llm_director import build_storyboard_from_input
from backend.services.visual_engine import _try_free_pollinations_flux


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
        with patch("backend.services.llm_director.call_claude_llm", new_callable=AsyncMock, return_value=json.dumps({"shots": shots})) as call:
            result = await build_storyboard_from_input(source)
        self.assertEqual([s["shot_id"] for s in result["shots"]], ids)
        parsed = [Shot.model_validate(s) for s in result["shots"]]
        self.assertEqual(parsed[2].motion_graphic.bg_color, "#081B29")
        self.assertEqual(parsed[6].motion_graphic.accent_color, "#C93B2B")
        self.assertIn(source, call.await_args.kwargs["user_prompt"])
        self.assertIn("Preserve any supplied hex colors", call.await_args.kwargs["user_prompt"])

    async def test_image_request_keeps_end_of_prompt(self):
        prompt = "subject " * 30 + "distinctive amber palette"
        response = unittest.mock.Mock(status_code=200, headers={"content-type": "image/png"}, content=b"x" * 9000)
        client = unittest.mock.MagicMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        client.get = AsyncMock(return_value=response)
        with patch("backend.services.visual_engine.httpx.AsyncClient", return_value=client):
            self.assertIsNotNone(await _try_free_pollinations_flux(prompt, 1920, 1080, 1))
        path = unquote(urlsplit(client.get.await_args.args[0]).path)
        self.assertIn("distinctive amber palette", path)


if __name__ == "__main__":
    unittest.main()
