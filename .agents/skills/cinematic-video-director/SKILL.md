---
name: cinematic-video-director
description: Apply cinematography, shot sizing, camera movement, lighting, and visual continuity rules when directing storyboards or writing 2D documentary art prompts in Video AI Studio.
---

# Đạo diễn hình ảnh & Ngôn ngữ điện ảnh (Cinematic Video Master)

Áp dụng khi biên tập storyboard (`backend/services/llm_director.py`), rà soát kịch bản phân cảnh, hoặc viết `art_prompt_en` cho cảnh `2d_cinematic`.

## 1. Quy tắc Cỡ cảnh & Nhịp đổi góc nhìn (Shot Sizing)
- Không đặt 2 cảnh liên tiếp cùng một cỡ cảnh nếu cùng chủ thể. Xoay vòng theo nhịp kể chuyện:
  - **ELS / WS (Establishing Wide Shot):** Mở bối cảnh địa lý, quy mô lực lượng, không gian thời đại (mở đầu chương hoặc chuyển địa điểm).
  - **MS (Medium Shot):** Nhân vật tương tác với môi trường/vật thể — cỡ cảnh xương sống của câu chuyện.
  - **CU / ECU (Close-up / Extreme Close-up):** Cao trào cảm xúc, ánh mắt, bàn tay, chi tiết tài liệu/đồng hồ/vũ khí (dùng cho điểm nhấn lời bình hoặc `VisualBeat` `close`/`extreme_close`).
  - **Top-Down / Bird's-Eye:** Quan sát chiến thuật, bản đồ, mặt biển từ trên cao.

## 2. Chuyển động máy quay có mục đích (Motivated Camera Motion)
Mỗi `camera_motion` trong `video-ai` phải phục vụ cảm xúc câu thoại:
- `establishing_pan_right`: Giới thiệu bối cảnh rộng, cảm giác hành trình.
- `slow_zoom_in`: Tăng dần sự tập trung, bí ẩn, hoặc sức nặng tâm lý.
- `shake_push_in`: Va chạm, nổ, biến cố đột ngột.
- `split_pan_down_up`: Phơi bày quy mô theo chiều dọc (ví dụ trên mặt biển → đáy đại dương).
- `topdown_zoom_out`: Kéo rộng từ chi tiết ra toàn cảnh chiến lược / sự cô độc.
- `closeup_pan` / `macro_tilt`: Đọc chi tiết, nhân chứng, vật chứng lịch sử.
- `orbital_dissolve`: Chuyển dòng thời gian hoặc sự kiện xoay trục.

## 3. Công thức viết `art_prompt_en` (5 lớp bắt buộc)
Mỗi prompt ảnh 2D điện ảnh phải đủ 5 yếu tố, không chứa chữ/watermark:
1. **Subject & Action:** Chủ thể rõ ràng đang ở khoảnh khắc hành động cụ thể.
2. **Framing & Lens:** Cỡ cảnh + góc máy (`low-angle wide shot`, `over-the-shoulder medium shot`, `macro close-up`, `35mm cinematic framing`).
3. **Depth Layering (3 lớp):** Tiền cảnh (`foreground silhouette/frame`), trung cảnh (`main subject`), hậu cảnh (`atmospheric horizon/backdrop`) để hiệu ứng Parallax/Zoom có chiều sâu.
4. **Lighting & Color Palette:** Nguồn sáng định hướng (`rim light`, `chiaroscuro spotlight`, `moonlit silver rim`, `volumetric fog`) + bảng màu khóa theo `StylePreset`.
5. **Visual Continuity:** Giữ nguyên ngoại hình nhân vật chính, trang phục, phương tiện và chất liệu nét vẽ xuyên suốt toàn bộ video.
