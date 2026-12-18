# Kế Hoạch Triển Khai (v4): Nâng Cấp Lõi Tạo Ảnh Đa Nhà Cung Cấp (Gemini + OpenAI) & Hệ Sinh Thái Đạo Diễn Tự Động

> Chắt lọc các dự án mã nguồn mở hiệu quả nhất (Cinematic Video Master, Motion Design 12 Principles, Remotion Skills, `librosa` Beat-Sync, Openverse CC API, Vision Self-QA) kết hợp nâng cấp triệt để chất lượng hình ảnh bằng **Gemini Native Image + OpenAI `gpt-image-1`**, giữ nguyên lõi gọn nhẹ **Remotion + FFmpeg + FastAPI** (tuân thủ Sai lầm #6 trong `STATE.md`).

---

## 1. Kết quả kiểm tra thực tế các API tạo ảnh hiện có

Trước khi lập thiết kế, hệ thống đã kiểm tra thực tế các khóa API đã lưu cục bộ trong `.env` (không đưa khóa vào Git):

| Nhà cung cấp | Kết quả kiểm tra trực tiếp | Nguyên nhân & Hướng xử lý |
|---|---|---|
| **Nhubcode (Claude)** | `HTTP 200` (`claude-sonnet-5.5-high`) | Chỉ có model văn bản/code → trước đây phải vẽ SVG bằng code nên hình thiếu chiều sâu điện ảnh. |
| **Gemini API (`GEMINI_API_KEY`)** | `models.list` `HTTP 200` (73 models). `gemini-3-flash-preview` **`HTTP 200 OK`**. Các model ảnh mới (`gemini-3.1-flash-image`, `gemini-3-pro-image`, `gemini-nano-banana-3`, `gemini-2.5-flash-image`) trả `HTTP 429` (*Free Tier limit = 0 req/day*). Model cũ `imagen-3.0-generate-002` đã `HTTP 404`. | 1) Thay thế ngay code gọi `imagen-3.0` (404) bằng **Gemini Native Image (`generateContent` + `responseModalities: ["IMAGE"]`)**.<br>2) Dùng ngay **`gemini-3-flash-preview`** (đang chạy Free Tier OK) cho **Vision Self-QA**.<br>3) Khi chủ dự án bật Pay-as-you-go billing trên Google AI Studio, hệ thống tự động sinh ảnh Gemini ngay lập tức không cần sửa code. |
| **OpenAI API (`OPENAI_API_KEY`)** | Nhận diện `gpt-image-1` & `gpt-image-1-mini` (`dall-e-3` đã ngừng hỗ trợ `HTTP 400`), hiện trả `HTTP 429 insufficient_quota` (*tài khoản API chưa có credit*). | Tích hợp hoàn chỉnh nhánh **OpenAI Image API (`gpt-image-1` / `gpt-image-1-mini`)** làm tầng ưu tiên song song/dự phòng. Chỉ cần nạp credit tại `platform.openai.com/settings/organization/billing` là hoạt động ngay. |

### Chính sách tự động chọn nguồn ảnh (Smart Auto-Cascade)
Khi chế độ `visual_provider="auto"`, thứ tự ưu tiên được chọn dựa trên **chất lượng nghệ thuật 2D điện ảnh + tốc độ + chi phí**:
1. **Ưu tiên 1 — Gemini Native Image** (`gemini-3.1-flash-image` → `gemini-3-pro-image` → `gemini-2.5-flash-image`): bám prompt điện ảnh tốt, xuất sắc về ánh sáng/bố cục 16:9 & 9:16, nhanh và tiết kiệm.
2. **Ưu tiên 2 — OpenAI Image** (`gpt-image-1` → `gpt-image-1-mini`, cỡ `1536×1024` cho 16:9 và `1024×1536` cho 9:16): chất lượng tạo hình & chữ/chi tiết rất cao, tự động kích hoạt khi Gemini hết hạn mức hoặc chưa bật billing.
3. **Ưu tiên 3 — fal.ai Flux Schnell** (nếu cấu hình `FAL_KEY`).
4. **Đường cùng offline — Claude 2D Vector SVG** + Chrome Headless Rasterizer (chỉ dùng khi mọi API ảnh raster đều chưa có quota hoặc người dùng cố ý chọn `svg_2d`).

> **Circuit-Breaker thông minh:** Nếu một provider trả về `429 insufficient_quota / Free Tier limit 0` ở cảnh đầu tiên, hệ thống ghi nhận trạng thái và **tự bỏ qua provider đó cho các cảnh còn lại trong cùng phiên chạy** (tránh chờ lỗi lặp lại ở từng cảnh), đồng thời báo rõ lý do (*thiếu billing/credit*) trên giao diện.

---

## 2. Kiến trúc nâng cấp 5 hạng mục trong v4

```mermaid
flowchart TD
    S["1. Skills & Đạo diễn\n(.agents/skills + llm_director.py)\nCinematic Master + 12 Principles + Persona"]
    I["2. Multi-Provider Visual Engine\nGemini Native Image -> OpenAI gpt-image-1 -> fal -> SVG\n+ Sinh ảnh riêng cho từng SubShot"]
    A["3. Âm thanh & Nhịp dựng\nOpenverse API (nhạc CC0/CC-BY + credits.txt)\n+ Beat Analyzer (librosa / onset) snap nhịp cắt"]
    R["4. Remotion 1080p Renderer\n(16:9 & 9:16) + Still Preview 1 frame"]
    Q["5. Vision Self-QA & Tự sửa\nTrích Contact Sheet -> gemini-3-flash-preview\nChấm lỗi đè chữ/bố cục -> Tự render lại cảnh lỗi"]
    S --> I --> R
    A --> R
    R --> Q
    Q -. "Cảnh không đạt QA" .-> I
```

---

## 3. Lộ trình chi tiết từng hạng mục

### Hạng mục 4.1 — Lõi Tạo Ảnh Đa Nhà Cung Cấp (`Gemini` + `OpenAI`) & Đấu Nối `SubShot`
- **Cấu hình (`backend/config.py`, `.env.example`, `backend/main.py`):**
  - Thêm `OPENAI_API_KEY`, `GEMINI_IMAGE_MODEL` (mặc định `gemini-3.1-flash-image`), `OPENAI_IMAGE_MODEL` (mặc định `gpt-image-1`), `GEMINI_VISION_MODEL` (mặc định `gemini-3-flash-preview`).
  - Mở rộng `visual_provider` trong `backend/models.py`: `"auto" | "gemini" | "openai" | "ai_image" | "svg_2d"`.
  - Thêm endpoint `GET /api/providers/status` báo rõ trạng thái cấu hình và khả dụng của từng nguồn ảnh (không lộ khóa API).
- **Engine sinh ảnh (`backend/services/visual_engine.py`):**
  - Viết `_try_gemini_native_image()` gọi `POST /v1beta/models/{model}:generateContent` với `responseModalities: ["IMAGE"]` và `imageConfig.aspectRatio` (`"16:9"` / `"9:16"`), thử tuần tự `gemini-3.1-flash-image` → `gemini-3-pro-image` → `gemini-2.5-flash-image`.
  - Viết `_try_openai_image()` gọi `POST /v1/images/generations` với `gpt-image-1` → `gpt-image-1-mini` (`size: "1536x1024"` cho 16:9, `"1024x1536"` cho 9:16, `quality: "medium"`).
  - Thêm cơ chế **Session Circuit-Breaker** theo lượt chạy để chuyển tức thì sang provider còn lại nếu gặp `429 quota/billing`.
  - Hỗ trợ sinh ảnh riêng cho từng `SubShot` (trong `pipeline.py` và `renderer/components/Cinematic2DShot.tsx`) để cảnh dài > 10s thực sự đổi tranh theo từng ý lời bình thay vì giữ mãi 1 ảnh tĩnh.
- **Giao diện (`frontend/index.html`, `frontend/app.js`):**
  - Cập nhật bộ chọn nhà cung cấp ảnh: *Tự động (Gemini → OpenAI → SVG)*, *Ưu tiên Gemini*, *Ưu tiên OpenAI (gpt-image-1)*, *Vector 2D SVG*.
  - Thêm ô nhập `OPENAI_API_KEY` (khi `ALLOW_RUNTIME_SETTINGS=true`) và hiển thị badge trạng thái Gemini / OpenAI / Claude ngay trên thanh cấu hình.

### Hạng mục 4.2 — Tích Hợp 3 Bộ Skill Đạo Diễn & Chuyển Động (#1, #2, #8) + Channel Persona (#3)
- Tạo 3 skill tái sử dụng trong `.agents/skills/` (giúp mọi phiên làm việc sau tự động tuân chuẩn khi mở rộng component Remotion hoặc duyệt kịch bản):
  1. `.agents/skills/cinematic-video-director/SKILL.md` — Ngôn ngữ điện ảnh (cỡ cảnh ECU/CU/MS/WS, góc máy, chuyển động dolly/pan/tilt/orbit, ánh sáng chiaroscuro/rim/volumetric, quy tắc continuity giữa các shot).
  2. `.agents/skills/motion-design-principles/SKILL.md` — 12 nguyên tắc hoạt hình Disney chuyển hóa cho motion graphic (easing curves, anticipation, follow-through & overshoot, staging, stagger 1/3 rule, weight classes theo cảm xúc).
  3. `.agents/skills/remotion-best-practices/SKILL.md` — Quy chuẩn Remotion (mọi chuyển động bám `useCurrentFrame()` / `spring()` / `interpolate()`, không dùng CSS animation/transition, cỡ chữ Video-First cho 1080p/9:16, `<Series>`/`<Sequence>`, flags render macOS).
- Nâng cấp `backend/services/llm_director.py`:
  - Chắt lọc bảng quy tắc điện ảnh & nhịp dựng vào `DIRECTOR_SYSTEM_PROMPT` để `art_prompt_en` mô tả rõ *chủ thể + cỡ cảnh + ống kính/góc máy + nguồn sáng + bảng màu + chiều sâu 3 lớp (foreground/midground/background)*.
  - Bổ sung khái niệm **Narrator Persona** (lấy cảm hứng từ Nuwa #3): chọn giọng văn kể chuyện (*Fern Investigative*, *Lemmino Mystery*, *Kurzgesagt Explainer*, *Data Race Hype*) ăn khớp với `StylePreset`.

### Hạng mục 4.3 — Đồng Bộ Nhịp Nhạc Beat-Sync (#9 `librosa`)
- Tạo `backend/services/beat_analyzer.py`:
  - Phân tích BPM và danh sách mốc beat/downbeat + điểm nhấn năng lượng (peaks) của file nhạc nền.
  - Ưu tiên dùng `librosa` khi đã cài trong `.venv`; có bộ dò onset dự phòng bằng `numpy` + `scipy` (đã cài sẵn trong `pyproject.toml`) để chạy 100% offline không phụ thuộc nặng.
- Đấu nối vào `backend/services/pipeline.py` & `backend/services/sfx_engine.py`:
  - Thêm hàm `snap_cuts_to_beats(timestamps, beat_grid, tolerance_sec=0.18)` để nắn nhẹ thời điểm đổi `VisualBeat` / `SubShot` rơi đúng phách nhạc nền (không làm lệch câu chữ lời bình).
  - Lưu metadata `bpm` và `music_track` vào `project.quality_checks` để hiển thị trên UI.

### Hạng mục 4.4 — Kho Nhạc & Tài Nguyên Bản Quyền Mở Openverse (#10)
- Tạo `backend/services/openverse_client.py`:
  - Gọi trực tiếp **Openverse Public REST API** (`https://api.openverse.org/v1/audio/` và `/v1/images/`) qua `httpx`, mặc định lọc giấy phép thương mại an toàn (`cc0`, `pdm`, `by`, `by-sa`).
  - Cho phép tải nhạc nền trực tiếp vào `music_library/<mood>/` và tự động ghi dòng trích dẫn bản quyền vào `music_library/<mood>/credits.txt`.
- Thêm API backend & UI:
  - `GET /api/openverse/audio?q=...&mood=...` — Tìm nhạc/SFX mở ngay trên Web Studio.
  - `POST /api/openverse/import-audio` — 1-click tải bản nhạc sạch vào `music_library/` để dùng ngay cho video.

### Hạng mục 4.5 — Vision Self-QA Tự Động Chấm Khung Hình & Xem Trước Nhanh 1 Frame (#12)
- Nâng cấp `backend/services/visual_review.py`:
  - Ngoài kiểm tra pixel hiện có (`render_self_qa()`), thêm hàm `build_qa_contact_sheet(video_path)` trích 6 khung hình đại diện ghép thành 1 ảnh lưới `3×2` (kèm nhãn giây & mã cảnh).
  - Thêm `run_vision_self_qa(contact_sheet_path, project)` gọi **`gemini-3-flash-preview`** (miễn phí trên key Gemini hiện tại!) để kiểm tra 4 tiêu chí: *(1) Chồng chữ / mất chữ ở mép khung hình, (2) Sai tỷ lệ / khung đen, (3) Hình minh họa lạc tông với Style Preset, (4) Độ rõ khi xem trên màn hình nhỏ* → trả về JSON điểm số `0–100`, danh sách lỗi cụ thể và `retry_shot_ids`.
- Thêm endpoint `POST /api/projects/{id}/shots/{shot_id}/preview-still` (dùng `remotion still`) để xem trước nhanh 1 khung hình thật của bất kỳ cảnh nào chỉ trong vài giây trên Web UI, và nút **Chạy Vision Self-QA** trong tab *Kiểm duyệt & QA*.

---

## 4. Hạng mục chủ động loại bỏ (theo `STATE.md`)
- **Không tích hợp `Concat` (#11):** Trùng trực tiếp lõi `Remotion + FFmpeg`.
- **Không tích hợp `Scrapling` (#6) / `Social Media Research` (#5):** Rủi ro bị chặn bot `403` (Sai lầm #5) và cần giữ sạch theo nguyên tắc an toàn nền tảng trong `AGENTS.md`.

---

## 5. Tiêu chí nghiệm thu v4
1. **Visual Engine:** Gọi đúng API mới của Gemini Native Image (`gemini-3.1-flash-image` / `gemini-3-pro-image`) và OpenAI (`gpt-image-1` / `gpt-image-1-mini`), có circuit-breaker khi `429 quota`, thông báo rõ tình trạng billing/credit trên UI, và test unit mock đầy đủ cả 2 nhánh + fallback.
2. **SubShot Rendering:** Cảnh dài > 10s có thể hiển thị hình riêng cho từng `SubShot` trong `Cinematic2DShot.tsx`.
3. **3 Skills + Director:** 3 file `SKILL.md` tồn tại trong `.agents/skills/` và prompt của `llm_director.py` áp dụng ngôn ngữ điện ảnh + Persona.
4. **Beat-Sync + Openverse:** `beat_analyzer.py` tính BPM & snap mốc cắt thành công (có unit test offline); `openverse_client.py` tìm & tải nhạc sạch kèm `credits.txt` (có unit test mock + kiểm tra thật nếu có mạng).
5. **Vision Self-QA:** Ghép contact sheet từ video render thực tế (ví dụ `output/star_trail_race_demo_16x9.mp4`) và chấm điểm thành công qua `gemini-3-flash-preview`.
6. **Kiểm tra toàn diện:** `.venv/bin/python -m unittest discover -s tests`, `npx tsc --noEmit`, `node --check frontend/app.js` đều đạt 0 lỗi; cập nhật `STATE.md` và commit/push sạch (tuyệt đối không lộ `.env` hay API key).
