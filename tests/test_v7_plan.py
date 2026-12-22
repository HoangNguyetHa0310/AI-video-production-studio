import json
import os
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import httpx

from backend import config
from backend.models import Project, Shot
from backend.services import graphic_ideas, llm_client, llm_director, pipeline, storyboard_table


class LocalClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.dict(os.environ, {"NHUBCODE_API_KEY": "dummy"}, clear=True), \
                patch.object(config, "ENV_PATH", Path("missing.env")):
            self.settings = config.get_settings()
        self.enterContext(patch.object(llm_client, "get_settings", return_value=self.settings))
        client = httpx.AsyncClient
        self.requests = []

        def handle(request):
            self.requests.append(request)
            return self.handler(request)

        self.enterContext(patch.object(llm_client.httpx, "AsyncClient", side_effect=lambda **options:
                                       client(transport=httpx.MockTransport(handle), **options)))

    async def test_default_local_even_with_remote_key(self):
        self.handler = lambda _: httpx.Response(200, text='\n'.join([
            '{"message":{"thinking":"unused","content":"xin "}}',
            '{"message":{"content":"chào"},"done":true,"done_reason":"stop"}']))
        reply = await llm_client.call_llm("system", "user", schema={"type": "object"})
        self.assertEqual(reply, "xin chào")
        req, = self.requests
        self.assertEqual(str(req.url), "http://127.0.0.1:11434/api/chat")
        self.assertNotIn("authorization", req.headers)
        body = json.loads(req.content)
        self.assertFalse(body["think"])
        self.assertEqual(body["model"], "qwen3:4b")
        self.assertEqual(body["format"], {"type": "object"})

    async def test_health_requires_installed_model(self):
        for name, expected in [("other:latest", False), ("qwen3:4b", True)]:
            self.handler = lambda _: httpx.Response(200, json={"models": [{"name": name}]})
            info = await llm_client.check_llm_status()
            self.assertEqual(info["online"], expected)
            self.assertFalse(info["quota_check_url"])
            self.assertEqual(self.requests[-1].url.path, "/api/tags")

    async def test_no_cloud_retry_on_failure_or_partial_stream(self):
        for response in (httpx.Response(404), httpx.Response(500), httpx.Response(200, text="broken"),
                         httpx.Response(200, json={"message": {"content": "partial"}}),
                         httpx.Response(200, json={"done": True, "done_reason": "length"}),
                         httpx.ConnectError("offline"), httpx.ReadTimeout("slow")):
            def handle(_):
                if isinstance(response, Exception):
                    raise response
                return response
            self.handler = handle
            self.requests.clear()
            with self.assertRaisesRegex(RuntimeError, "Ollama"):
                await llm_client.call_llm("", "")
            self.assertEqual([r.url.path for r in self.requests], ["/api/chat"])

    async def test_remote_opt_in(self):
        self.settings.llm_provider = "nhubcode"
        self.handler = lambda _: httpx.Response(200, text='data: {"choices":[{"delta":{"content":"ok"}}]}\n')
        self.assertEqual(await llm_client.call_llm("", ""), "ok")
        self.assertTrue(self.requests[0].url.path.endswith("/chat/completions"))
        self.assertEqual(self.requests[0].headers["authorization"], "Bearer dummy")


class LocalDirectorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        settings = replace(config.get_settings(), llm_provider="ollama")
        self.enterContext(patch.object(llm_director, "get_settings", return_value=settings))

    def test_tables_preserve_empty_last_column_and_reject_duplicate(self):
        for row in ("| **1.2** | 0 | A | B | C | |", "1.2\t0\tA\tB\tC\t"):
            self.assertEqual(storyboard_table.read_table(row)[1], [["1.2", "0", "A", "B", "C", ""]])
            with self.assertRaisesRegex(ValueError, "trùng"):
                storyboard_table.read_table(row + "\n" + row)

    async def test_batches_keep_original_text_colors_and_quote(self):
        src = "| ID | T | Tiếng Việt | V | C | S |\n"
        src += "".join(f"| 1.{i} | 0 | Văn bản {i} | Mây | Tilt | Gió |\n" for i in range(4))
        src += "| 1.4 | 1 | An nói ‘Giữ nguyên’ | Motion graphic nhật ký #F2EAD3 #C93B2B | Tilt | |"
        meta = dict(title="Đêm", continuity="cloud", seo={})
        art = dict(art_prompts_en=["sky"], atmosphere_vfx="none", camera_motion="macro_tilt", sfx_tags=[])
        quote = dict(quote_text="wrong", attribution="An, 1966", camera_motion="macro_tilt", sfx_tags=[])
        replies = [json.dumps({**meta, **{f"1.{i}": art for i in range(4)}}), json.dumps({"1.4": quote})]
        messages = []
        with patch.object(storyboard_table, "call_llm", side_effect=replies) as call:
            board = await llm_director.build_storyboard_from_input(src, language="vi", progress=messages.append)
        pipeline._preserve_script_rows(board, src, "vi")
        pipeline.validate_storyboard(board, src)
        self.assertEqual(messages, ["Cảnh 1–4/5", "Cảnh 5–5/5"])
        self.assertNotIn("narration_vi", str(call.await_args.kwargs["schema"]))
        self.assertEqual(board["shots"][0]["narration_vi"], "Văn bản 0")
        spec = board["shots"][-1]["motion_graphic"]
        self.assertEqual((spec["quote_text"], spec["attribution"]), ("Giữ nguyên", "An"))
        self.assertEqual((spec["bg_color"], spec["accent_color"]), ("#F2EAD3", "#C93B2B"))

    async def test_csv_results_come_from_input(self):
        raw = ("date,entity,score,unit,source\nA,Alpha,52,points,S\nA,Beta,50,points,S\n"
               "B,Alpha,62,points,S\nB,Beta,80,points,S")
        result = {"shots": [{"headline": "Kết quả", "narration": "Trong 24 giờ?"}]}
        with patch.object(graphic_ideas, "call_llm", return_value=json.dumps(result)):
            board = await llm_director.build_storyboard_from_input(
                raw, "idea", style_preset={"visual_mode": "data_race"}, language="vi")
        pipeline.validate_storyboard(board, raw, "idea")
        shot = board["shots"][0]
        self.assertNotIn("24", shot["narration_vi"])
        self.assertIn("Beta đạt 80 điểm", shot["narration_vi"])
        race = shot["motion_graphic"]["data_race"]
        self.assertEqual([k["date_label"] for k in race["keyframes"]], ["A", "B"])
        self.assertEqual(race["keyframes"][1]["scores"], {"e0": 62, "e1": 80})

    async def test_unsourced_race_label_and_reversed_dates(self):
        scores = [dict(name="A", score=80), dict(name="B", score=59)]
        frames = [dict(date=date, standings=scores) for date in ("2026-12", "2026-11")]
        item = dict(headline="X", narration="Đua", frames=frames)
        with patch.object(graphic_ideas, "call_llm", return_value=json.dumps({"shots": [item, item]})):
            board = await llm_director.build_storyboard_from_input(
                "Đua thử", "idea", style_preset={"visual_mode": "data_race"}, language="vi",
                target_duration_sec=30)
        shot = Shot.model_validate(board["shots"][0])
        project = Project(id="trial", title="Trial", shots=[shot])
        pipeline.review_project(project, Path("."), "16:9")
        self.assertIn("MINH HỌA", shot.motion_graphic.data_race.metric_label)
        self.assertTrue(any("ngược thời gian" in note for note in shot.review_notes))

    async def test_local_svg_rejects_repeated_paths_and_bad_xml(self):
        layers = [dict(fill="#000000", d="M0 0L12 12Z") for _ in range(10)]
        for invalid in (False, True):
            if invalid:
                for i, layer in enumerate(layers):
                    layer["d"] = f'M0 0L{i} 12Z" onclick="x'
            data = dict(top="#123456", bottom="#000000", layers=layers)
            with patch.object(llm_director, "call_llm", return_value=json.dumps(data)) as call:
                svg, fallback = await llm_director.generate_svg_illustration_for_shot(Shot(shot_id="1"))
            self.assertTrue(fallback)
            self.assertNotIn("onclick", svg)
            call.assert_awaited_once()
