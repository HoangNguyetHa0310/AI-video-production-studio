"""Unit tests for project-wide Character Bible & cross-scene multi-character consistency."""
from __future__ import annotations

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from PIL import Image

from backend.models import LineBeat, Project, Shot
from backend.services import pipeline, visual_engine
from backend.services.character_bible import (
    build_shot_character_prompt,
    compact_character_hint,
    ensure_project_characters,
)
from backend.services.line_story import script_board
from backend.services.visual_review import review_project


USER_HORROR_SCRIPT = """Đừng mở cửa: 60 giây lúc nửa đêm

Cảnh 1 (0:00 - 0:07)
Hình ảnh: Phòng trọ nhỏ tối om trong đêm mưa. Linh nằm trên giường, màn hình điện thoại bật sáng.
Lời dẫn: Ba giờ sáng, Linh bị đánh thức bởi một tin nhắn thoại. Người gửi là số điện thoại của chính cô.
Chữ trên màn hình: 03:00 SÁNG

Cảnh 2 (0:07 - 0:15)
Hình ảnh: Cận cảnh khuôn mặt Linh tái đi khi áp điện thoại vào tai.
Lời dẫn: Trong máy là giọng của Linh, thì thào và run rẩy: "Lát nữa mẹ sẽ gõ cửa. Đừng mở."
Chữ trên màn hình: "ĐỪNG MỞ CỬA"

Cảnh 3 (0:15 - 0:22)
Hình ảnh: Cánh cửa gỗ cũ cuối phòng. Tay nắm cửa loang ánh đèn đường.
Lời dẫn: Cô còn chưa kịp hiểu chuyện gì thì ba tiếng gõ vang lên, chậm rãi và đều đặn.
Chữ trên màn hình: CỐC. CỐC. CỐC.

Cảnh 4 (0:22 - 0:30)
Hình ảnh: Linh nhìn qua mắt thần. Ngoài hành lang, một người phụ nữ ướt sũng đứng cúi mặt.
Lời dẫn: "Mẹ đây, mở cửa cho mẹ, con ơi." Đúng là giọng mẹ, đúng chiếc áo mưa mẹ vẫn mặc.
Chữ trên màn hình: "MẸ ĐÂY..."

Cảnh 5 (0:30 - 0:38)
Hình ảnh: Điện thoại rung trên tay Linh, màn hình hiện cuộc gọi đến từ "Mẹ".
Lời dẫn: Đúng lúc đó, mẹ gọi đến từ quê, cách đây ba trăm cây số, hỏi sao con chưa ngủ.
Chữ trên màn hình: MẸ ĐANG GỌI...

Cảnh 6 (0:38 - 0:45)
Hình ảnh: Người ngoài cửa từ từ ngẩng lên, mặt bị tóc ướt che kín. Linh lùi lại, bịt chặt miệng.
Lời dẫn: Tiếng gõ biến thành tiếng đập dồn dập. "Mở ra! Nhanh lên! Nó ở trong đó với con!"
Chữ trên màn hình: "NÓ Ở TRONG ĐÓ!"

Cảnh 7 (0:45 - 0:53)
Hình ảnh: Linh quay đầu lại. Cánh tủ quần áo phía sau đang hé mở trong bóng tối.
Lời dẫn: Linh chợt nhận ra tin nhắn kia có tiếng mưa rất nhỏ, như được thu âm từ trong một chiếc tủ kín.
Chữ trên màn hình: AI ĐÃ GỬI TIN NHẮN?

Cảnh 8 (0:53 - 1:00)
Hình ảnh: Màn hình đen dần. Một bàn tay trắng bệch đặt lên vai Linh.
Lời dẫn: Rồi ngay sát tai cô, chính giọng nói của cô khẽ cười: "Đã bảo là đừng mở mà."
Chữ trên màn hình: ĐỪNG QUAY LẠI
"""

MULTI_GENDER_SCRIPT = """Cuộc gặp lúc nửa đêm

Cảnh 1
Hình ảnh: Quán cà phê tối đèn. Lan ngồi cạnh cửa sổ, mái tóc dài buộc đuôi ngựa, mặc áo đỏ.
Lời dẫn: Lan chờ đợi suốt hai tiếng đồng hồ mà vẫn chưa thấy bóng dáng ai.

Cảnh 2
Hình ảnh: Cửa quán mở ra. Nam bước vào, áo khoác đen ướt mưa.
Lời dẫn: Anh vội vã rũ nước mưa rồi tiến thẳng về phía bàn góc.

Cảnh 3
Hình ảnh: Lan và Nam ngồi đối diện nhau, căng thẳng trò chuyện.
Lời dẫn: Cô đẩy tập hồ sơ sang trước mặt anh và nói nhỏ rằng mọi chuyện đã bại lộ.

Cảnh 4
Hình ảnh: Bác sĩ Hùng đeo kính bước vào phòng xét nghiệm cùng Minh.
Lời dẫn: Trong khi đó, Bác sĩ Hùng kiểm tra mẫu vật còn Minh đứng canh ngoài cửa.

Cảnh 5
Hình ảnh: Cận cảnh khuôn mặt lo lắng giữa hành lang tối.
Lời dẫn: Cô nhận ra mình không còn đường lui nữa.

Cảnh 6
Hình ảnh: Bóng dáng đứng dưới ánh đèn đường lạnh lẽo.
Lời dẫn: Anh lập tức gọi điện báo tin cho mọi người.
"""


def _make_project_from_prose(raw: str, pid: str = "test-char") -> Project:
    board = script_board(raw, "vi")
    assert board is not None
    shots = []
    for s in board["shots"]:
        shots.append(
            Shot(
                shot_id=s["shot_id"],
                narration_vi=s["narration_vi"],
                narration_en=s["narration_en"],
                visual_description_vi=s["visual_description_vi"],
                art_prompt_en=s["art_prompt_en"],
                scene_template="bouzuu_comic",
                line_beats=[LineBeat(word_index=0, world="room", action="wonder", subject="person")],
            )
        )
    return Project(id=pid, title=board["title"], raw_input=raw, language="vi", visual_provider="bouzuu_comic", shots=shots)


class CharacterConsistencyTests(unittest.TestCase):
    def test_female_protagonist_locked_across_all_horror_scenes(self):
        project = _make_project_from_prose(USER_HORROR_SCRIPT, "horror-linh")
        chars = ensure_project_characters(project)
        by_id = {c.id: c for c in chars}

        self.assertIn("linh", by_id)
        linh = by_id["linh"]
        self.assertEqual(linh.gender, "female")
        self.assertEqual(linh.role, "protagonist")
        self.assertIn(linh.hair_style, {"long_straight", "long_wavy", "ponytail", "bob", "bun"})

        # Mother / woman outside is a distinct female character with raincoat
        self.assertIn("me", by_id)
        self.assertEqual(by_id["me"].gender, "female")
        self.assertEqual(by_id["me"].accessory, "raincoat")
        self.assertNotEqual(linh.shirt_color, by_id["me"].shirt_color)

        # Across ALL 8 shots (including Shot 3 pronoun-only, Shot 5 phone caller "Mẹ", Shot 6 no "Linh" in narration),
        # Linh stays locked in shot.character_ids and never switches gender!
        for shot in project.shots:
            self.assertIn("linh", shot.character_ids, f"Shot {shot.shot_id} lost Linh: {shot.character_ids}")
            for beat in shot.line_beats:
                self.assertTrue(beat.character_ids, f"Shot {shot.shot_id} beat missing character_ids")

        # Shot 5 has "Điện thoại rung trên tay Linh, màn hình hiện cuộc gọi đến từ 'Mẹ'" -> lead on screen MUST be Linh
        shot5 = next(s for s in project.shots if s.shot_id == "1.5")
        self.assertEqual(shot5.character_ids[0], "linh")

        # Visual review must NOT emit false "Lặp mẫu cảnh 'bouzuu_comic'" warnings
        with tempfile.TemporaryDirectory() as tmp:
            qc = review_project(project, Path(tmp), "9:16")
        self.assertTrue(qc["editorial_ok"], f"Unexpected review notes: {[s.review_notes for s in project.shots]}")

    def test_mixed_male_female_multi_character_cast_stays_distinct_and_consistent(self):
        project = _make_project_from_prose(MULTI_GENDER_SCRIPT, "mixed-cast")
        chars = ensure_project_characters(project)
        by_id = {c.id: c for c in chars}

        # Every named male & female character must be detected with accurate gender
        self.assertIn("lan", by_id)
        self.assertIn("nam", by_id)
        self.assertIn("hung", by_id)
        self.assertIn("minh", by_id)

        self.assertEqual(by_id["lan"].gender, "female")
        self.assertEqual(by_id["lan"].hair_style, "ponytail")
        self.assertEqual(by_id["lan"].shirt_color, "#8a3636")  # Honored "áo đỏ"

        self.assertEqual(by_id["nam"].gender, "male")
        self.assertEqual(by_id["nam"].shirt_color, "#282e33")  # Honored "áo khoác đen"

        self.assertEqual(by_id["hung"].gender, "male")
        self.assertEqual(by_id["hung"].accessory, "glasses")  # Honored "đeo kính"

        self.assertEqual(by_id["minh"].gender, "male")

        # Every character keeps distinct outfit colors so viewers can tell them apart immediately
        shirt_colors = [by_id[k].shirt_color for k in ("lan", "nam", "hung", "minh")]
        self.assertEqual(len(set(shirt_colors)), 4, f"Duplicate outfit colors: {shirt_colors}")

        # Verify shot-level character resolution & cross-scene pronoun coreference
        shots = {s.shot_id: s for s in project.shots}
        self.assertEqual(shots["1.1"].character_ids, ["lan"])
        self.assertEqual(shots["1.2"].character_ids, ["nam"])
        self.assertEqual(shots["1.3"].character_ids[:2], ["lan", "nam"])
        self.assertEqual(shots["1.4"].character_ids[:2], ["hung", "minh"])
        # Shot 5: pronoun "Cô" -> resolves back to active female Lan (NOT Nam/Hùng/Minh!)
        self.assertEqual(shots["1.5"].character_ids[0], "lan")
        # Shot 6: pronoun "Anh" -> resolves to active male (Minh/Hùng/Nam, definitely male)
        self.assertEqual(by_id[shots["1.6"].character_ids[0]].gender, "male")

    def test_english_multi_character_extraction(self):
        shots = [
            Shot(
                shot_id="1.1",
                narration_en="Sarah opened the rusted locker in the dark basement. She froze in silence.",
                visual_description_vi="Sarah stands beside a metal locker in a dim room.",
            ),
            Shot(
                shot_id="1.2",
                narration_en="John stepped down the stairs holding a flashlight. He called out to Sarah.",
                visual_description_vi="John shines a flashlight toward Sarah in the basement.",
            ),
            Shot(
                shot_id="1.3",
                narration_en="She whispered a warning before the lights went out.",
                visual_description_vi="Close-up of a terrified face in shadow.",
            ),
        ]
        proj = Project(id="en-cast", title="Basement", language="en", shots=shots)
        chars = ensure_project_characters(proj)
        by_id = {c.id: c for c in chars}
        self.assertEqual(by_id["sarah"].gender, "female")
        self.assertEqual(by_id["john"].gender, "male")
        self.assertEqual(proj.shots[0].character_ids, ["sarah"])
        self.assertEqual(proj.shots[1].character_ids[:2], ["john", "sarah"])
        self.assertEqual(proj.shots[2].character_ids[0], "sarah")

    def test_shot_character_prompt_locks_only_active_characters(self):
        project = _make_project_from_prose(MULTI_GENDER_SCRIPT, "prompt-lock")
        ensure_project_characters(project)

        solo_female_prompt = build_shot_character_prompt(project, project.shots[0], "Sitting in a dimly lit cafe.")
        self.assertIn("CHARACTER LOCK", solo_female_prompt)
        self.assertIn("Lan", solo_female_prompt)
        self.assertIn("Solo female character", solo_female_prompt)
        self.assertNotIn("Minh", solo_female_prompt)

        pair_prompt = build_shot_character_prompt(project, project.shots[2], "Two people talking across a wooden table.")
        self.assertIn("MULTI-CHARACTER LOCK", pair_prompt)
        self.assertIn("Lan", pair_prompt)
        self.assertIn("Nam", pair_prompt)
        self.assertIn("NEVER merge or swap", pair_prompt)

        compact = compact_character_hint(project, project.shots[0])
        self.assertIn("Lan", compact)
        self.assertIn("woman", compact)

    def test_gemini_reference_image_is_sent_and_locked_across_shots(self):
        async def _run():
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                with patch.object(pipeline, "PROJECTS_DIR", tmp_path):
                    project = _make_project_from_prose(USER_HORROR_SCRIPT[:550], "gem-ref")
                    project.visual_provider = "gemini"
                    for s in project.shots:
                        s.scene_template = "none"
                    ensure_project_characters(project)
                    (tmp_path / project.id / "assets").mkdir(parents=True, exist_ok=True)
                    pipeline.save_project(project)

                    seen_refs: list[list[tuple[str, bytes]] | None] = []

                    async def fake_gen(*, out_png, reference_images=None, **kwargs):
                        seen_refs.append(reference_images)
                        img = Image.new("RGB", (64, 64), (40, 60, 90))
                        img.save(out_png)
                        return out_png, "gemini_3_1_flash_image", ""

                    with patch.object(pipeline, "generate_visual_for_shot", side_effect=fake_gen):
                        await pipeline._artwork(project, project.shots[0], "16:9")
                        await pipeline._artwork(project, project.shots[1], "16:9")

                    # Shot 1 establishes Linh's reference_image_url; Shot 2 receives it!
                    linh = next(c for c in project.characters if c.id == "linh")
                    self.assertTrue(linh.reference_image_url)
                    self.assertIsNone(seen_refs[0])
                    self.assertIsNotNone(seen_refs[1])
                    self.assertEqual(seen_refs[1][0][0], "Linh")
                    self.assertGreater(len(seen_refs[1][0][1]), 50)

        asyncio.run(_run())

    def test_gemini_http_payload_includes_inline_reference_images(self):
        async def _run():
            captured_bodies: list[dict] = []

            class FakeResp:
                status_code = 200
                text = ""

                def json(self):
                    import base64
                    buf = Image.new("RGB", (16, 16), "red")
                    from io import BytesIO
                    bio = BytesIO()
                    buf.save(bio, format="PNG")
                    return {
                        "candidates": [
                            {"content": {"parts": [{"inlineData": {"data": base64.b64encode(bio.getvalue()).decode()}}]}}
                        ]
                    }

            class FakeClient:
                async def __aenter__(self):
                    return self

                async def __aexit__(self, *a):
                    return False

                async def post(self, url, headers=None, json=None):
                    captured_bodies.append(json)
                    return FakeResp()

            with patch.object(visual_engine.httpx, "AsyncClient", return_value=FakeClient()):
                img, tag, note = await visual_engine._try_gemini_native_image(
                    "Scene with Linh",
                    1920,
                    1080,
                    "test-key",
                    reference_images=[("Linh", b"\x89PNG\r\n\x1a\nfake")],
                )
            self.assertIsNotNone(img)
            self.assertEqual(note, "")
            parts = captured_bodies[0]["contents"][0]["parts"]
            self.assertTrue(any("inlineData" in p for p in parts))
            self.assertTrue(any("CHARACTER IDENTITY REFERENCE" in p.get("text", "") for p in parts))

        asyncio.run(_run())

    def test_composition_props_backfills_characters_for_legacy_projects(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(pipeline, "PROJECTS_DIR", Path(tmp)):
                project = _make_project_from_prose(USER_HORROR_SCRIPT, "legacy-proj")
                project.characters = []
                for s in project.shots:
                    s.character_ids = []
                props = pipeline.composition_props(project)
                self.assertTrue(props["characters"])
                linh = next(c for c in props["characters"] if c["id"] == "linh")
                self.assertEqual(linh["gender"], "female")
                self.assertTrue(all("linh" in s["character_ids"] for s in props["shots"]))


if __name__ == "__main__":
    unittest.main()
