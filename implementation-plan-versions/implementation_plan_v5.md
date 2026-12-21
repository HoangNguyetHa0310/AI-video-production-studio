# Implementation Plan v5 — Tích hợp Tạo Ảnh Cục Bộ (`mflux`), Giọng Đọc (`Kokoro-82M`) & Nâng Cấp Animation

> **Mục tiêu v5:** Loại bỏ hoàn toàn tình trạng ảnh xấu/đơn điệu (phải rơi về SVG dự phòng khi thiếu quota API) bằng cách bổ sung **tạo ảnh 0 USD ngay trên Apple Silicon (`mflux`)**, **giọng đọc Documentary tự nhiên 0 USD (`Kokoro-82M`)**, và **nâng cấp chuyển động Code-Driven trong Remotion** (sửa lỗi chồng chữ trên `StarTrailRace.tsx`, tăng chiều sâu 2.5D Parallax, đồng bộ SFX theo `micro_events`).

---

## 1. Kiến trúc tổng quan v5

| Tầng | Nâng cấp chính | File tác động | Chế độ dự phòng |
|---|---|---|---|
| **Ảnh 2D (0 USD Local)** | Thêm provider `mflux` (FLUX.1-schnell 4-bit qua Apple MLX) | `backend/config.py`, `backend/services/visual_engine.py` | Nếu chưa cài `mflux` hoặc không có Apple Silicon → tự rơi về Gemini/OpenAI → SVG |
| **Giọng đọc (0 USD Local)** | Thêm provider `kokoro` (Kokoro-82M, Apache-2.0) | `backend/config.py`, `backend/services/voice_engine.py` | Nếu chưa cài `kokoro` → tự rơi về `edge-tts` → macOS `say` |
| **Animation & Visual** | Sửa chồng chữ `StarTrailRace.tsx` (theo Vision QA v4), tăng chiều sâu 2.5D Parallax & hiệu ứng ánh sáng/hạt | `renderer/components/StarTrailRace.tsx`, `renderer/components/Cinematic2DShot.tsx`, `renderer/camera.ts` | Giữ nguyên tương thích ngược với `types.ts` |
| **Âm thanh & UI** | Đồng bộ SFX cho `micro_events` của `StarTrailRace`; thêm khung tìm/nhập nhạc Openverse ở cột trái Web UI | `backend/services/sfx_engine.py`, `frontend/` | An toàn khi offline |

---

## 2. Chi tiết từng giai đoạn triển khai

### Giai đoạn 1 — Tích hợp `mflux` (Tạo ảnh FLUX 4-bit miễn phí trên Mac 16GB)
- **Mục tiêu:** Chạy `FLUX.1-schnell` lượng tử hóa 4-bit bằng Apple MLX, sinh ảnh raster 2D điện ảnh trực tiếp trong `visual_engine.py` không tốn phí API.
- **Công việc:**
  1. Bổ sung biến cấu hình trong `backend/config.py`:
     - `MFLUX_MODEL` (mặc định: `schnell`)
     - `MFLUX_QUANTIZE` (mặc định: `4`)
     - `MFLUX_STEPS` (mặc định: `4`)
     - `MFLUX_WIDTH` / `MFLUX_HEIGHT` (mặc định: `1280` × `720` cho 16:9, `720` × `1280` cho 9:16 — nhẹ RAM, sau đó upscale/scale mượt trong Remotion).
     - Cho phép `IMAGE_PROVIDER=mflux` hoặc `auto` (ưu tiên `gemini`/`openai` nếu có quota hợp lệ, hoặc `mflux` nếu đã cài trên máy Mac).
  2. Thêm hàm `generate_mflux_image(...)` trong `backend/services/visual_engine.py`:
     - Kiểm tra `shutil.which("mflux-generate")` (hoặc module Python `mflux`) trước khi gọi.
     - Chạy subprocess với timeout rõ ràng, lưu output trực tiếp vào đường dẫn ảnh của `Shot` / `SubShot`.
     - Giải phóng bộ nhớ sau mỗi ảnh (chạy theo từng subprocess rời để macOS tự thu hồi Unified Memory ngay trên máy 16GB RAM).
  3. Hiển thị trạng thái khả dụng của `mflux` trên Web UI để chủ dự án biết máy đã sẵn sàng sinh ảnh local hay chưa.
  4. **Lưu ý an toàn:** Không tự ý cài gói nặng vào `.venv` nếu chưa được người dùng xác nhận; cung cấp lệnh cài rõ ràng:
     ```bash
     .venv/bin/pip install mflux
     ```

### Giai đoạn 2 — Tích hợp `Kokoro-82M` (Giọng đọc Tiếng Anh Documentary 0 USD)
- **Mục tiêu:** Tạo giọng đọc trầm ấm, tự nhiên hơn Edge-TTS cho thị trường quốc tế (US/UK/Global), giấy phép Apache-2.0.
- **Công việc:**
  1. Bổ sung cấu hình trong `backend/config.py`:
     - `TTS_PROVIDER` (thêm tùy chọn `kokoro`, `edge`, `macos`, `auto`).
     - `KOKORO_VOICE` (mặc định: `am_michael` hoặc `bm_george` cho giọng nam tài liệu Mỹ/Anh).
     - `KOKORO_SPEED` (mặc định: `0.95` cho nhịp kể chuyện chậm rãi, điện ảnh).
  2. Cập nhật `backend/services/voice_engine.py`:
     - Thêm hàm `synthesize_with_kokoro(text, output_path, voice, speed)`.
     - Nếu `kokoro` chưa được cài hoặc lỗi runtime → tự động fallback về `edge-tts` → macOS `say`.
     - Căn từ (`word_timestamps`): dùng `mlx-whisper` (nếu có) hoặc ước lượng theo độ dài từ tương tự cơ chế hiện tại.
  3. **Lệnh cài tùy chọn (người dùng tự chạy khi sẵn sàng):**
     ```bash
     .venv/bin/pip install kokoro soundfile
     ```

### Giai đoạn 3 — Nâng cấp Animation & Chống chồng chữ trong Remotion
- **Mục tiêu:** Giúp video trông sống động như motion graphics chuyên nghiệp thay vì ảnh tĩnh pan/zoom đơn điệu.
- **Công việc:**
  1. **`renderer/components/StarTrailRace.tsx`:**
     - Sửa phát hiện từ Live Vision Self-QA v4 (`gemini-3-flash-preview`): tăng cỡ chữ nhãn mô hình, tăng khoảng cách tối thiểu theo trục Y (collision avoidance) để không đè nhau khi hai đường đua vượt ngôi, và đẩy mini-chart tránh vùng nhãn.
  2. **`renderer/components/Cinematic2DShot.tsx`:**
     - Cải thiện chuyển động 2.5D cho từng `SubShot`: kết hợp Ken Burns có đường cong easing mượt (`Easing.bezier`), lớp ánh sáng quét nhẹ (light leak / volumetric sheen), hạt bụi/mưa/tuyết/tàn lửa theo `mood`, và hiệu ứng chuyển cảnh chéo (cross-fade + micro-blur) giữa các `SubShot`.
  3. **`backend/services/sfx_engine.py`:**
     - Bổ sung chèn SFX tự động đúng mốc `micro_events` của `StarTrailRace` (tiếng ping/whoosh khi đổi ngôi, tiếng impact nhẹ khi sụt giảm).

### Giai đoạn 4 — Giao diện Tìm & Nhập Nhạc Openverse (từ backlog v4)
- **Mục tiêu:** Chủ dự án có thể duyệt và tải nhạc CC0/CC-BY ngay trong Web Studio mà không cần gọi API thủ công.
- **Công việc:**
  1. Thêm khu vực *Thư viện nhạc Openverse* gọn nhẹ trong cột trái của `frontend/` gọi tới `/api/openverse/audio` và `/api/openverse/import-audio`.
  2. Tự động lưu nguồn ghi công vào `music_library/<mood>/credits.txt`.

---

## 3. Tiêu chí nghiệm thu & Kiểm tra

### Kiểm tra tự động (offline — chạy được ngay không cần mạng/GPU)
- `.venv/bin/python -m unittest discover -s tests` (thêm unit test mock cho `mflux` fallback, `kokoro` fallback, và collision avoidance logic).
- `npx tsc --noEmit` (0 lỗi TypeScript).
- `node --check frontend/app.js` (0 lỗi cú pháp JS).
- `npm run test:renderer` (tất cả tests Remotion pass).

### Kiểm tra thực tế trên máy Mac (sau khi cài `mflux` / `kokoro`)
- Thử sinh 1 ảnh `mflux` `1280×720` (`4-bit`, `4 steps`) và đo thời gian + RAM thực tế.
- Thử sinh 1 đoạn giọng đọc `kokoro` ~15 giây và kiểm tra độ tự nhiên.
- Render thử 1 `SubShot` và 1 frame `StarTrailRace` bằng `remotion still` để xác nhận không còn chồng chữ.

---

## 4. Rủi ro & Giảm thiểu
- **Rủi ro RAM 16GB khi chạy `mflux` + Remotion đồng thời:** Chạy tách pha (sinh xong toàn bộ ảnh qua subprocess rời → giải phóng RAM → mới chạy Remotion render).
- **Rủi ro tải model lần đầu chậm:** `FLUX.1-schnell` 4-bit và `Kokoro-82M` chỉ tải 1 lần về cache Hugging Face cục bộ; hiển thị thông báo rõ cho người dùng trong lần chạy đầu tiên.
