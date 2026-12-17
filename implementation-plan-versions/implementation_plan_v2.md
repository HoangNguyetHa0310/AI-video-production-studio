# Kế Hoạch Triển Khai (v2): Nâng Cấp Lõi Render Dữ Liệu Động & Học Từ Video Mẫu

> Kế hoạch v2 tổng hợp bài học từ việc đối chiếu [video-mau1.mp4](../video-template/video-mau1.mp4) với [video_16x9 (1).mp4](../video-result/video_16x9%20(1).mp4) và bài tổng hợp 20 repo mã nguồn mở về dựng video lập trình (`HyperFrames`, `Remotion`, `FFmpeg`, `Three.js`, `Fish Speech`...).

---

## 1. Chẩn đoán cốt lõi: Vì sao cần v2?
- **Vấn đề của v1 / `video_16x9 (1).mp4`:** Vẫn phụ thuộc vào tranh minh họa SVG/2D trừu tượng kéo dài theo thời gian — thiếu dữ liệu thật trên màn hình, thiếu chuyển động vật lý và thiếu điểm nhấn đồng bộ với lời đọc.
- **Bí quyết của `video-mau1.mp4` & bài X:**
  1. **Code-Driven > Flat Image Warping:** Tập trung vào 3 lõi chính **Remotion + HyperFrames + FFmpeg** (kèm `Three.js` cho chiều sâu 3D khi cần), không ôm đồm 20 công cụ cùng lúc.
  2. **Biến video mẫu thành Component tái sử dụng (Reusable Visual Engines):** Thay vì mô tả chuyển động bằng lời văn, đóng gói từng phong cách video mẫu thành một **Data-Driven Component** nhận JSON dữ liệu và render mượt 30/60fps.
  3. **Tự kiểm duyệt bản render (Render Self-QA):** Kiểm tra chuyển động, chữ đọc tối thiểu 2 giây, và độ khớp giữa âm thanh với hiệu ứng hình ảnh sau khi xuất.

---

## 2. Lộ trình triển khai v2 (3 Giai đoạn gọn, hiệu quả cao)

### Giai đoạn 2.1 — Xây dựng Engine `StarTrailRace` (Dựng theo `video-mau1.mp4`)
- **Mở rộng Schema dữ liệu (`backend/models.py` & `renderer/types.ts`):**
  - Thêm kiểu `DataRaceSpec` gồm: `title`, `subtitle`, `entities` (tên, hãng, màu phát sáng), `keyframes` (ngày tháng, thứ hạng/điểm từng thực thể, mô hình `NO.1`, số lần đổi ngôi), và `micro_events` (`shockwave`, `stock_drop_chart`, `red_alert` gắn đúng mốc giây).
- **Tạo Component `renderer/components/StarTrailRace.tsx`:**
  - Nền không gian sâu có trường sao chuyển động parallax.
  - Các vệt sao băng phát sáng đua tốc độ mượt mà theo thời gian thực dựa trên `keyframes`.
  - **HUD trực tiếp góc trên:** Ngày tháng chạy liên tục (`DD.MM.YYYY`), tên mô hình `NO.1` + hãng, bộ đếm `Đổi ngôi X lần`.
  - **Micro-events đồng bộ lời đọc:** Vòng sáng shockwave khi đổi ngôi, mini-chart sụt giảm khi nhắc biến động lớn, ánh sáng cảnh báo khi cao trào.
- **Đạo diễn AI tự động chuyển ý tưởng → `DataRaceSpec` JSON:**
  - Khi người dùng chọn preset kiểu `StarTrailRace` (hoặc đưa chủ đề dạng *cuộc đua / lịch sử cạnh tranh / bảng xếp hạng*), LLM xuất thẳng bảng dữ liệu có cấu trúc thay vì vẽ tranh minh họa rời rạc.

### Giai đoạn 2.2 — Tích hợp kho hiệu ứng Studio & Âm thanh sống động
- **Thư viện Component tái sử dụng trong `renderer/components/`:**
  - Chuẩn hóa 3 Visual Engine chủ lực để người dùng chọn theo video mẫu:
    1. `StarTrailRace` (kiểu `video-mau1.mp4` — cuộc đua dữ liệu / timeline).
    2. `ExplainerCardShot` (kiểu `video-mau.mp4` — hướng dẫn / công nghệ / UI).
    3. `Cinematic2DShot` + `SubShot` (phim tài liệu 2D có nhân vật/bối cảnh).
- **Nâng cấp âm thanh & nhịp dựng:**
  - Bổ sung SFX điểm nhấn theo `micro_events` (tiếng *whoosh/ping* khi đổi ngôi, tiếng *impact* khi sụt giảm).
  - Hỗ trợ ghép nhạc nền năng lượng cao từ `music_library/` (và tùy chọn TTS giàu biểu cảm như `Fish Speech` / `Chatterbox` cục bộ ở bước mở rộng).

### Giai đoạn 2.3 — Vòng lặp Tự Kiểm Duyệt Render (Render Self-QA)
- Sau khi render xong, tự động trích khung hình kiểm tra:
  - Chữ/HUD không bị chồng lấn phụ đề (safe zone chuẩn cho cả `16:9` và `9:16`).
  - Không có khung hình trống hoặc đứng yên quá lâu.
  - Cho phép người dùng xem trước và chỉnh nhanh dữ liệu JSON/nhịp cắt ngay trên Web UI.

---

## 3. Tiêu chí nghiệm thu v2
- Cùng một chủ đề *"4 năm cạnh tranh AI"*, web của bạn tự động render ra video có **HUD ngày tháng, vệt sao băng đua tốc độ, tên mô hình rõ ràng, hiệu ứng đổi ngôi và nhịp dồn dập** tương đương chất lượng trình bày của [video-mau1.mp4](../video-template/video-mau1.mp4).
