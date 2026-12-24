import asyncio
import json
import unittest
from pathlib import Path

from backend.models import Shot
from backend.services.line_story import direct_lines, script_board


NAPOLEON_SAMPLE = """Kịch bản video: Napoleon tiến đánh nước Nga 1812
23 thg 12, 2026 · @Phan Văn Hoàng
Napoleon và canh bạc nước Nga
Thời lượng khoảng 5 phút, giọng dẫn kiểu phim tài liệu, gồm 7 cảnh.
Cảnh 1: Mở đầu (0:00 – 0:30)
Hình ảnh: Màn hình đen, tiếng gió rít. Hiện dần một đoàn quân lê bước trong tuyết.
Lời dẫn: “Mùa hè năm 1812, khoảng sáu trăm nghìn người tiến vào nước Nga. Họ tin chiến tranh sẽ kết thúc trong vài tuần. Sáu tháng sau, chỉ một phần nhỏ trở về. Chuyện gì đã xảy ra với đội quân hùng mạnh nhất châu Âu?”
Chữ trên màn hình: NAPOLEON – CANH BẠC NƯỚC NGA, 1812
Cảnh 2: Đỉnh cao quyền lực (0:30 – 1:15)
Hình ảnh: Bản đồ châu Âu, vùng ảnh hưởng của Pháp loang rộng.
Lời dẫn: “Khi ấy, Napoleon Bonaparte làm chủ phần lớn lục địa. Nhưng nước Nga chịu thiệt hại nặng và dần phá lệnh.”
Cảnh 3: Vượt sông Niemen (1:15 – 2:00)
Hình ảnh: Cầu phao trên sông Niemen, bộ binh, kỵ binh và đại bác nối nhau qua sông.
Lời dẫn: “Trong hàng ngũ có người Pháp, Ba Lan, Đức, Ý và nhiều dân tộc khác.”
"""


class ProseStoryboardTests(unittest.TestCase):
    def test_prose_script_strips_metadata_and_keeps_only_narration(self):
        board = script_board(NAPOLEON_SAMPLE, "vi")
        self.assertIsNotNone(board)
        self.assertEqual(board["title"], "Napoleon tiến đánh nước Nga 1812")
        shots = board["shots"]
        self.assertEqual(len(shots), 3)
        for s in shots:
            narr = s["narration_vi"]
            self.assertNotIn("Thời lượng", narr)
            self.assertNotIn("Cảnh 1", narr)
            self.assertNotIn("Hình ảnh:", narr)
            self.assertNotIn("Lời dẫn:", narr)
            self.assertNotIn("0:00", narr)
        self.assertTrue(shots[0]["narration_vi"].startswith("Mùa hè năm 1812"))
        self.assertEqual(shots[0]["timing_hint"], "0:00 – 0:30")
        self.assertEqual(shots[0]["motion_graphic"]["headline"], "NAPOLEON – CANH BẠC NƯỚC NGA, 1812")
        self.assertIn("tuyết", shots[0]["visual_description_vi"])

    def test_direct_lines_assigns_story_layouts_and_avoids_city_fallback(self):
        board = script_board(NAPOLEON_SAMPLE, "vi")
        shots = [Shot(**s) for s in board["shots"]]
        asyncio.run(direct_lines(shots, "vi", lambda _msg: None))
        all_beats = [b for s in shots for b in s.line_beats]
        self.assertGreaterEqual(len(all_beats), 5)
        # First beat should use title_card with on-screen text and snow world from visual description.
        self.assertEqual(shots[0].line_beats[0].layout, "title_card")
        self.assertEqual(shots[0].line_beats[0].headline, "NAPOLEON – CANH BẠC NƯỚC NGA, 1812")
        self.assertEqual(shots[0].line_beats[0].world, "snow")
        # No beat should fall back to modern city/room for Napoleon 1812.
        for b in all_beats:
            self.assertNotIn(b.world, ("city", "room"))
        layouts = {b.layout for b in all_beats}
        self.assertIn("dialogue", layouts)
        self.assertIn("comparison", layouts)
        self.assertIn("icon_strip", layouts)

    def test_date_milestones_use_timeline_and_never_misparse_as_duration(self):
        from backend.services.line_story import _resolve
        b1 = _resolve("Tháng 12 năm 1812. Giữa cánh đồng tuyết trắng xóa.", 0, {"subject": "sun"}, "minimal", 0)
        self.assertEqual(b1.layout, "timeline")
        self.assertEqual(b1.stat_value, "Tháng 12/1812")
        self.assertNotEqual(b1.subject, "sun")

        b2 = _resolve("Ngày 24 tháng 6 năm 1812, Đại quân vượt sông Niemen.", 0, {"subject": "sun"}, "minimal", 1)
        self.assertEqual(b2.layout, "timeline")
        self.assertEqual(b2.stat_value, "24/6/1812")

        b3 = _resolve("Họ bước vào nước Nga với khoảng sáu trăm nghìn người.", 0, {}, "snow", 2)
        self.assertEqual(b3.layout, "stat_callout")
        self.assertEqual(b3.stat_value, "600,000")

    def test_real_napoleon_project_raw_input_parses_cleanly(self):
        proj_path = Path("projects/20261223-100351-0dd63c/project.json")
        if not proj_path.exists():
            self.skipTest("Local Napoleon project fixture not present")
        raw = json.loads(proj_path.read_text(encoding="utf-8")).get("raw_input", "")
        board = script_board(raw, "vi")
        self.assertIsNotNone(board)
        self.assertEqual(len(board["shots"]), 7)
        for s in board["shots"]:
            self.assertNotIn("Hình ảnh:", s["narration_vi"])
            self.assertNotIn("Lời dẫn:", s["narration_vi"])
            self.assertNotIn("Cảnh ", s["narration_vi"])


if __name__ == "__main__":
    unittest.main()
