from __future__ import annotations

import asyncio
import base64
import io
import shutil
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import AsyncMock, patch

import numpy as np
from PIL import Image

from backend.config import FFMPEG_BIN, ROOT_DIR
from backend.models import Project, Shot, SubShot, VisualBeat
from backend.services.beat_analyzer import align_shot_cuts_to_music, analyze_audio_beats, snap_timestamp_to_beat
from backend.services.llm_director import DIRECTOR_SYSTEM_PROMPT, NARRATOR_PERSONAS
from backend.services.openverse_client import import_openverse_audio_to_library, _normalize_audio_item
from backend.services.visual_engine import (
    _active_cooldown,
    generate_visual_for_shot,
    get_provider_health_snapshot,
    reset_provider_health,
)
from backend.services.visual_review import build_qa_contact_sheet, run_vision_self_qa


def _make_png_bytes(width: int = 320, height: int = 180, color: tuple[int, int, int] = (24, 92, 160)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


class _FakeResp:
    def __init__(self, status_code: int, payload: dict | None = None, content: bytes = b"", text: str = ""):
        self.status_code = status_code
        self._payload = payload or {}
        self.content = content
        self.text = text or str(payload or "")

    def json(self):
        return self._payload


class TestV4MultiProviderVisuals(unittest.TestCase):
    def setUp(self) -> None:
        reset_provider_health()

    def tearDown(self) -> None:
        reset_provider_health()

    def test_auto_uses_gemini_then_falls_back_to_openai_on_quota(self) -> None:
        shot = Shot(shot_id="1.1", art_prompt_en="Naval cruiser under moonlight")
        png_bytes = _make_png_bytes(1536, 1024, (15, 65, 110))
        b64_png = base64.b64encode(png_bytes).decode("ascii")

        fake_settings = type(
            "S",
            (),
            {
                "gemini_api_key": "fake-gemini",
                "openai_api_key": "fake-openai",
                "gemini_image_model": "gemini-3.1-flash-image",
                "openai_image_model": "gpt-image-1",
                "fal_key": "",
                "nhubcode_api_key": "fake-nhub",
                "nhubcode_model": "claude-sonet-5.5-high",
                "gemini_vision_model": "gemini-3-flash-preview",
                "chrome_no_sandbox": False,
            },
        )()

        async def _fake_post(self_client, url, headers=None, json=None):
            if "generativelanguage.googleapis.com" in url:
                return _FakeResp(429, text="limit: 0 requests per day on Free Tier")
            if "api.openai.com/v1/images/generations" in url:
                return _FakeResp(200, payload={"data": [{"b64_json": b64_png}]})
            raise AssertionError(f"Unexpected URL: {url}")

        with tempfile.TemporaryDirectory() as tmp:
            out_png = Path(tmp) / "shot_1_1.png"
            with (
                patch("backend.services.visual_engine.get_settings", return_value=fake_settings),
                patch("httpx.AsyncClient.post", new=_fake_post),
            ):
                path, src, warn = asyncio.run(
                    generate_visual_for_shot(shot, out_png, aspect_ratio="16:9", visual_provider="auto")
                )
                self.assertEqual(src, "openai_gpt_image_1")
                self.assertTrue(path.exists())
                with Image.open(path) as im:
                    self.assertEqual(im.size, (1920, 1080))
                self.assertIn("Gemini", warn)
                # Circuit-breaker must now be active for Gemini
                self.assertIsNotNone(_active_cooldown("gemini"))
                snap = get_provider_health_snapshot()
                self.assertEqual(snap["providers"]["gemini"]["status"], "cooldown:quota")

    def test_gemini_native_image_succeeds_for_vertical_9x16(self) -> None:
        shot = Shot(shot_id="1.2", art_prompt_en="Deep space neon star trails")
        png_bytes = _make_png_bytes(768, 1344, (40, 20, 90))
        b64_png = base64.b64encode(png_bytes).decode("ascii")

        fake_settings = type(
            "S",
            (),
            {
                "gemini_api_key": "fake-gemini",
                "openai_api_key": "",
                "gemini_image_model": "gemini-3.1-flash-image",
                "openai_image_model": "gpt-image-1",
                "fal_key": "",
                "chrome_no_sandbox": False,
            },
        )()

        async def _fake_post(self_client, url, headers=None, json=None):
            self.assertIn("gemini-3.1-flash-image:generateContent", url)
            self.assertEqual(json["generationConfig"]["imageConfig"]["aspectRatio"], "9:16")
            return _FakeResp(
                200,
                payload={"candidates": [{"content": {"parts": [{"inlineData": {"data": b64_png}}]}}]},
            )

        with tempfile.TemporaryDirectory() as tmp:
            out_png = Path(tmp) / "shot_1_2.png"
            with (
                patch("backend.services.visual_engine.get_settings", return_value=fake_settings),
                patch("httpx.AsyncClient.post", new=_fake_post),
            ):
                path, src, warn = asyncio.run(
                    generate_visual_for_shot(shot, out_png, aspect_ratio="9:16", visual_provider="gemini")
                )
                self.assertEqual(src, "gemini_gemini_3_1_flash_image")
                self.assertEqual(warn, "")
                with Image.open(path) as im:
                    self.assertEqual(im.size, (1080, 1920))


class TestV4BeatSyncAndOpenverse(unittest.TestCase):
    def test_beat_analyzer_detects_120_bpm_and_snaps_cuts(self) -> None:
        sr = 22050
        dur = 6.0
        n = int(sr * dur)
        samples = np.zeros(n, dtype=np.float32)
        # Synthesize crisp kick impulses every 0.50s (= 120 BPM)
        for beat_i in range(12):
            idx = int(beat_i * 0.5 * sr)
            plen = min(n - idx, int(0.08 * sr))
            t = np.linspace(0.0, plen / sr, plen, endpoint=False)
            samples[idx : idx + plen] += np.sin(2 * np.pi * 110.0 * t) * np.exp(-32.0 * t) * 0.9

        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "pulse_120bpm.wav"
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

            info = analyze_audio_beats(wav_path)
            self.assertGreaterEqual(len(info["beats_sec"]), 6)
            self.assertTrue(95.0 <= info["bpm"] <= 145.0, f"Unexpected BPM: {info['bpm']}")

        self.assertEqual(snap_timestamp_to_beat(2.08, [0.5, 1.0, 1.5, 2.0, 2.5], tolerance_sec=0.18), 2.0)
        self.assertEqual(snap_timestamp_to_beat(2.30, [0.5, 1.0, 1.5, 2.0, 2.5], tolerance_sec=0.10), 2.3)

        shot = Shot(
            shot_id="1.1",
            start_sec=0.0,
            duration_sec=10.0,
            beats=[VisualBeat(at_sec=3.09, framing="close")],
            sub_shots=[
                SubShot(sub_shot_id="1.1a", start_sec=0.0, end_sec=5.07),
                SubShot(sub_shot_id="1.1b", start_sec=5.07, end_sec=10.0),
            ],
        )
        snapped = align_shot_cuts_to_music([shot], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0], tolerance_sec=0.18)
        self.assertEqual(snapped, 2)
        self.assertEqual(shot.beats[0].at_sec, 3.0)
        self.assertEqual(shot.sub_shots[0].end_sec, 5.0)
        self.assertEqual(shot.sub_shots[1].start_sec, 5.0)

    def test_openverse_normalize_and_import_with_credits(self) -> None:
        item = _normalize_audio_item(
            {
                "id": "abc",
                "title": "Deep Horizon Ambient",
                "creator": "Jane Composer",
                "license": "by",
                "license_version": "4.0",
                "duration": 92000,
                "url": "https://example.org/track.mp3",
                "foreign_landing_url": "https://example.org/item/abc",
                "filetype": "mp3",
            }
        )
        self.assertEqual(item["license"], "CC-BY 4.0")
        self.assertEqual(item["duration_sec"], 92.0)

        fake_mp3 = b"ID3" + b"\x00" * 4096
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("backend.services.openverse_client.MUSIC_LIBRARY_DIR", Path(tmp)),
                patch("httpx.AsyncClient.get", new=AsyncMock(return_value=_FakeResp(200, content=fake_mp3))),
            ):
                res = asyncio.run(
                    import_openverse_audio_to_library(
                        url=item["url"],
                        title=item["title"],
                        mood="dark_documentary",
                        attribution=item["attribution"],
                        filetype="mp3",
                    )
                )
                saved = Path(res["path"])
                self.assertTrue(saved.exists())
                credits_txt = (Path(tmp) / "dark_documentary" / "credits.txt").read_text(encoding="utf-8")
                self.assertIn("Jane Composer", credits_txt)


class TestV4VisionQAAndSkills(unittest.TestCase):
    def test_skills_and_cinematic_director_rules_exist(self) -> None:
        for skill in ("cinematic-video-director", "motion-design-principles", "remotion-best-practices"):
            skill_md = ROOT_DIR / ".agents" / "skills" / skill / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing skill file: {skill_md}")
        self.assertIn("5 cinematic layers", DIRECTOR_SYSTEM_PROMPT)
        self.assertIn("dark_documentary", NARRATOR_PERSONAS)
        self.assertIn("data_race", NARRATOR_PERSONAS)

    def test_contact_sheet_and_vision_self_qa_mocked(self) -> None:
        if not shutil.which(FFMPEG_BIN):
            self.skipTest("ffmpeg is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            video_path = tmp_dir / "sample.mp4"
            sheet_path = tmp_dir / "sheet.jpg"
            # Generate a tiny 2-second animated test pattern MP4 locally via FFmpeg.
            subprocess.run(
                [
                    FFMPEG_BIN, "-y",
                    "-f", "lavfi", "-i", "testsrc=duration=2:size=320x180:rate=10",
                    "-pix_fmt", "yuv420p", str(video_path),
                ],
                check=True,
                capture_output=True,
                timeout=20,
            )
            out_sheet, stamps = build_qa_contact_sheet(video_path, sheet_path, sample_count=6)
            self.assertTrue(out_sheet.exists())
            self.assertEqual(len(stamps), 6)

            fake_settings = type(
                "S", (), {"gemini_api_key": "fake-gemini", "gemini_vision_model": "gemini-3-flash-preview"}
            )()
            vision_reply = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": '{"score": 92, "verdict": "pass", "summary_vi": "Khung hình rõ nét, không chồng chữ.", "issues": [], "retry_shot_ids": []}'
                                }
                            ]
                        }
                    }
                ]
            }
            proj = Project(id="p1", title="Demo", shots=[Shot(shot_id="1.1", start_sec=0.0, end_sec=2.0)])
            with (
                patch("backend.services.visual_review.get_settings", return_value=fake_settings),
                patch("httpx.AsyncClient.post", new=AsyncMock(return_value=_FakeResp(200, payload=vision_reply))),
            ):
                qa = asyncio.run(run_vision_self_qa(video_path, sheet_path, project=proj))
                self.assertTrue(qa["vision_checked"])
                self.assertEqual(qa["vision_score"], 92)
                self.assertEqual(qa["vision_verdict"], "pass")


if __name__ == "__main__":
    unittest.main()
