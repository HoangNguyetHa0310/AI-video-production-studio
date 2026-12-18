# Project State & Evolution Log (`STATE.md`)

> **Tài liệu bàn giao & lưu vết cho mọi Agent trên mọi máy.**  
> Mọi agent mới khi vào dự án phải đọc tệp này đầu tiên để hiểu **Kim chỉ nam**, **Trạng thái hiện tại**, và **Những sai lầm quá khứ không được lặp lại**, sau đó cập nhật lại tệp này sau mỗi phiên bản triển khai mới.

---

## 1. Kim chỉ nam của dự án (North Star)
> **Đưa vào 1 kịch bản (hoặc ý tưởng) + 1 phong cách video mẫu (`video-template/`) → hệ thống tự động tạo ra 1 video AI hoàn chỉnh đúng phong cách mẫu đó, đủ hấp dẫn để đăng YouTube/Shorts.**

Tiêu chí chất lượng bắt buộc:
- **Tắt tiếng vẫn hiểu câu chuyện:** Hình ảnh/dữ liệu chuyển biến liên tục theo từng ý trong lời bình (không kéo dài 1 hình tĩnh quá 8 giây).
- **Đồng bộ 100% theo Style Preset đã khóa:** Màu sắc, font chữ, bố cục, loại engine dựng hình và nhịp cắt khớp video mẫu từ video #1 đến video #100.
- **Sửa nhanh dưới 20 phút:** Xem trước được trên Web Studio, bấm tạo lại lẻ từng cảnh, xuất kèm Thumbnail `1280×720`, `.srt` và SEO YouTube.

---

## 2. Lịch sử phiên bản & Trạng thái triển khai

| Phiên bản | Kế hoạch | Trạng thái | Commit | Nội dung đã hoàn thành |
|---|---|---|---|---|
| **v1** | [implementation_plan_v1.md](./implementation_plan_v1.md) | **Đã triển khai** | `e3e5930` | Bỏ giới hạn cố định 8 cảnh; thêm `SubShot` căn theo `word_timestamps`; tạo `style_extractor.py` (giải phẫu video trong `video-template/` thành `StylePreset`); thêm `ExplainerCardShot.tsx`; nâng chuẩn âm thanh lên `-14 LUFS` + hỗ trợ `music_library/`; tạo `thumbnail_engine.py` (`1280×720`); thêm cổng kiểm duyệt nhịp & lặp cảnh trong `visual_review.py`. |
| **v2** | [implementation_plan_v2.md](./implementation_plan_v2.md) | **Đã triển khai & đã render demo** | `9ea4c7c` | Xây dựng engine dữ liệu động `StarTrailRace.tsx` (dựng theo phong cách `video-mau1.mp4`: nền sao parallax, vệt sao băng đua tốc độ, HUD ngày tháng + `NO.1` + số lần đổi ngôi, shockwave vượt ngôi, mini-chart `NVIDIA -17%`, cảnh báo đỏ); thêm `DataRaceSpec` & preset `star_trail_race`; thêm `render_self_qa()` tự trích khung hình kiểm tra khung đen/đứng hình. Đã render thực tế 1080p (`output/star_trail_race_demo_16x9.mp4`, Self-QA đạt). |
| **v3** | [implementation_plan_v3.md](./implementation_plan_v3.md) | **Đã triển khai (chờ nghiệm thu UI live)** | `11ab380` | Đại tu toàn bộ `frontend/` sang giao diện **Dark Studio 3 khung** (cảm hứng OpenCut/Linear): cột trái hiện `video-template/` có nút 1-click *Giải phẫu Style*, thẻ chọn `Style Preset`, chọn thời lượng `1p/2p/3p/5p/10p`, thanh tiến trình 5 chặng, **Timeline trực quan** nhảy nhanh tới từng cảnh, tab *Xuất bản YouTube* (Thumbnail + SEO) và tab *Kiểm duyệt & QA*. Đấu nối `style_preset_id` & `target_duration_sec` từ UI xuống `llm_director.py`. |

---

## 3. Sổ Sai Lầm Quá Khứ & Bài Học Cốt Lõi (KHÔNG ĐƯỢC LẶP LẠI)

1. **Sai lầm #1 — Cố định 8 cảnh / 90–130s cho mọi video:**
   - *Hậu quả:* Video 4–5 phút bị kéo giãn trung bình >32 giây/cảnh, lời bình chuyển qua 4–5 sự kiện nhưng hình vẫn đứng yên.
   - *Quy tắc mới:* Luôn tính số cảnh động theo `target_duration_sec` (`infer_target_duration_sec` + `recommended_shot_count`) và chia `SubShot` tối đa 2–8 giây/hình.
2. **Sai lầm #2 — Dùng tranh minh họa SVG/2D trừu tượng cho chủ đề dữ liệu/cạnh tranh:**
   - *Hậu quả:* Kết quả `video_16x9 (1).mp4` chiếu các chấm tròn và cột màu vô danh trong khi lời bình nói về *GPT-2, GPT-3, cuộc đua AI* — cực kỳ đơn điệu so với `video-mau1.mp4`.
   - *Quy tắc mới:* **Code-Driven Reusable Components > Flat Image Warping.** Biến mỗi phong cách video mẫu thành một Visual Engine dữ liệu tái sử dụng (`StarTrailRace`, `ExplainerCardShot`, `Cinematic2DShot`), không ép mọi chủ đề vào 1 kiểu tranh tĩnh.
3. **Sai lầm #3 — Dùng nhạc nền tổng hợp bằng numpy cho bản xuất bản:**
   - *Hậu quả:* Nghe đều đều như tiếng drone, tạo cảm giác nghiệp dư.
   - *Quy tắc mới:* Ưu tiên nhạc có giấy phép sạch đặt trong `music_library/<mood>/` (YouTube Audio Library), trộn Audio Ducking chuẩn `-14 LUFS`; chỉ dùng nhạc tổng hợp làm phương án dự phòng offline.
4. **Sai lầm #4 — Tin vào JSON mà không kiểm tra khung hình render thực tế:**
   - *Hậu quả:* Ở lần render đầu `StarTrailRace`, nhãn `Claude 3.5 Sonnet` bị đè vào tia sáng `Gemini` và thẻ `NVIDIA -17%` đè lên `Llama 3`.
   - *Quy tắc mới:* Luôn chạy **Render Self-QA** (xuất still/trích frame + kiểm tra trực quan và `render_self_qa()`) để phát hiện chồng chữ, khung đen hoặc đứng hình trước khi chốt.
5. **Sai lầm #5 — Quăng link TikTok/YouTube cho Agent tự tải về phân tích:**
   - *Hậu quả:* Bị nền tảng chặn bot (`403`), gây lỗi và đốt token vô ích.
   - *Quy tắc mới:* Chủ dự án bỏ sẵn file `.mp4` mẫu vào `video-template/`, hệ thống giải phẫu cục bộ bằng FFmpeg/Pillow.
6. **Sai lầm #6 — Ôm đồm cài 20 repo cùng lúc hoặc xây game engine lắp ghép nhân vật:**
   - *Quy tắc mới:* Tập trung vào 3 lõi chính **Remotion + FFmpeg + FastAPI** (mở rộng có chọn lọc với `Three.js` / `HyperFrames` / `Fish Speech` khi cần), ưu tiên tạo ra video đạt chuẩn đăng YouTube nhanh nhất.

---

## 4. Lưu ý kỹ thuật & Kiểm tra khi chuyển sang máy mới

### Kiểm tra nhanh sau khi `git clone` / `git pull`
- **Unit tests (offline):** `.venv/bin/python -m unittest discover -s tests` (mốc hiện tại: **34/34 passed**).
- **TypeScript:** `npx tsc --noEmit` (mốc hiện tại: **0 lỗi**).
- **JavaScript UI:** `node --check frontend/app.js` (0 lỗi).
- **Render Remotion trên macOS:** Nếu Chrome headless mặc định của Remotion gặp lỗi `spawn -88`, truyền `--browser-executable="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`.

### Các tệp/thư mục cục bộ KHÔNG đẩy lên Git (nhớ chép tay khi đổi máy)
- `.env` (chứa API keys `NHUBCODE_*`, `GEMINI_API_KEY`, `FAL_KEY`...).
- `video-template/` (chứa các video mẫu như `video-mau.mp4`, `video-mau1.mp4`).
- `music_library/` (chứa nhạc nền sạch phân theo thư mục con `tech_explainer/`, `dark_documentary/`, `dramatic/`, `upbeat/`).
- `style_presets/` (các Style Preset JSON do người dùng tự giải phẫu & lưu thêm).
- `projects/` và `output/` (dữ liệu dự án và file `.mp4` đã render).

---

## 5. Việc chưa kiểm chứng online & Đề xuất cho v4 tiếp theo
- **Cần người dùng nghiệm thu trên máy:**
  1. Chạy `./start.sh`, mở giao diện Dark Studio v3, bấm **Giải phẫu Style** thử với `video-mau1.mp4` và chạy 1 dự án đầy đủ từ đầu đến cuối với LLM + TTS + Remotion thật.
  2. Bổ sung 3–5 bản nhạc sạch (YouTube Audio Library) vào `music_library/`.
- **Hướng tối ưu cho `implementation_plan_v4.md` (khi có phản hồi từ bản nghiệm thu):**
  - Đấu nối bước render thực tế cho từng `SubShot` (hiện `SubShot` đã có schema, bộ chia theo `word_timestamps`, kiểm duyệt và hiển thị trên UI; cần nối thêm cơ chế sinh ảnh/chuyển hình riêng cho từng `SubShot` trong `pipeline.py` & `Cinematic2DShot.tsx`).
  - Bổ sung SFX tự động đồng bộ đúng mốc `micro_events` của `StarTrailRace` (tiếng ping/whoosh khi đổi ngôi, tiếng impact khi sụt giảm).
  - Thêm nút **Xem trước nhanh 1 frame (`remotion still`)** ngay trên từng thẻ cảnh ở Web UI.
