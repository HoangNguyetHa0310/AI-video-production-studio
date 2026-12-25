# 🎬 CineBoard AI Studio — Xưởng Sản Xuất Video Hoạt Hình 2D & Đồ Họa Tự Động

**CineBoard AI Studio** là ứng dụng Web chạy cục bộ (Local Web App) giúp biến **1 kịch bản (hoặc ý tưởng ngắn)** + **1 phong cách video mẫu** thành video `.mp4` Full HD hoàn chỉnh (`16:9` YouTube hoặc `9:16` Shorts/TikTok/Reels), kèm giọng đọc, phụ đề chuẩn nhịp, hiệu ứng âm thanh, ảnh bìa `1280×720` và bộ nội dung SEO — thiết kế cho nhà sáng tạo nội dung không cần kỹ năng dựng phim thủ công.

> **Chạy ngay 0 USD (Không bắt buộc API Key trả phí):** Mặc định Studio dựng hoạt hình 2D bằng code Remotion + giọng đọc miễn phí + hòa âm FFmpeg ngay trên máy của bạn. Khi muốn nâng cấp sang tranh minh họa AI hoặc chấm điểm bằng Vision AI, chỉ cần điền thêm khóa API vào `.env`.

---

## ✨ Tính năng nổi bật (Cập nhật v17)

1. **Học Phong Cách từ Video Mẫu (`Deep StyleDNA`):**
   - Tải bất kỳ video `.mp4` mẫu nào vào **Kho Style & Video mẫu** (hoặc thư mục `video-template/`), Studio tự giải phẫu bằng OpenCV (+ Gemini Vision tùy chọn) để nhận diện **4 họ phong cách**:
     - **2D Comic Nhân vật (`comic_rig_2d`):** Nhân vật đầu tròn viền mực đen dày, bối cảnh 2D trầm, phụ đề hộp trắng chữ đen (kiểu *Bouzuu / Storytime*).
     - **2D Nét vẽ Giải thích (`minimal_explainer`):** Nhân vật Stickman, tiêu đề nhấn, so sánh, timeline & biểu đồ tối giản.
     - **Đua dữ liệu Động (`data_motion`):** Vệt sao băng đua thứ hạng theo mốc thời gian kèm HUD `NO.1` & hiệu ứng vượt ngôi.
     - **2D Tài liệu Điện ảnh (`cinematic_2d`):** Tranh minh họa 2D ánh sáng sâu (*Fern / Lemmino / Kurzgesagt* style) với chuyển động camera 2.5D.
2. **Đồng nhất Đa Nhân Vật Nam & Nữ (`Character Bible`):**
   - Tự động trích xuất toàn bộ nhân vật (nam, nữ, vai phụ) trong kịch bản và **khóa cứng ngoại hình** (giới tính, 9 kiểu tóc, màu áo riêng không trùng lặp, phụ kiện kính/áo mưa/mũ/cà vạt...) xuyên suốt mọi khung cảnh.
   - Ở chế độ tạo ảnh AI, tự động tiêm `CHARACTER LOCK` theo đúng nhân vật có mặt trong từng cảnh và truyền ảnh gốc làm ảnh tham chiếu (`inlineData`) cho Gemini Native Image.
3. **Sân Khấu 2.5D Đa Chủ Đề & Parametric Character Rig:**
   - Hỗ trợ **17 bối cảnh sân khấu 2D tham số hóa** (phòng đêm mưa, bệnh viện ECG, phòng thí nghiệm, đồn cảnh sát bảng manh mối, quán cà phê, văn phòng, lớp học, hành lang, phố đêm, đại dương, núi tuyết, rừng sương, bản đồ...) kết hợp **12 tư thế nhân vật** (nằm giường cầm điện thoại, ngồi bàn đối thoại, cầm hồ sơ, chỉ tay giải thích, nghe điện thoại, chạy/đi bộ...).
4. **Cổng Kiểm Duyệt Trước Khi Xuất (`Pre-Render QA & Auto-Heal`):**
   - Chụp nhanh khung hình thật của toàn bộ các cảnh chỉ trong vài giây (nhờ cached bundle Remotion), hiển thị **Lưới Storyboard Xem Nhanh** trên giao diện và tự động chỉnh lỗi tràn chữ / che khuất nhân vật **trước khi** tốn thời gian render MP4.
5. **Âm thanh & Xuất bản trọn gói:**
   - Hỗ trợ **Tiếng Việt** và **Tiếng Anh**, tự động đo thời lượng cảnh khớp từng mili-giây theo file giọng đọc, trộn hiệu ứng âm thanh + nhạc nền có **Audio Ducking** chuẩn `-14 LUFS`, xuất `.mp4`, `.srt` và Thumbnail YouTube `1280×720`.

---

## 🛠️ Yêu cầu hệ thống

- **Hệ điều hành:** macOS (tối ưu tốt nhất cho Apple Silicon M1–M6) hoặc Linux.
- **Công cụ cần cài sẵn:**
  - **Python 3.11+** và trình quản lý gói **[uv](https://docs.astral.sh/uv/)**
  - **Node.js 22.6+** & `npm`
  - **FFmpeg** (bao gồm `ffmpeg` và `ffprobe`)
  - **Google Chrome** hoặc **Chromium** (để Remotion kết xuất khung hình)
  - *(Khuyên dùng cho chế độ AI miễn phí trên máy)* **[Ollama](https://ollama.com/)** với model `qwen3:4b`

Trên **macOS (có Homebrew)**, bạn có thể cài nhanh các công cụ nền bằng:

```bash
brew install uv node ffmpeg
brew install --cask google-chrome ollama
```

---

## 🚀 Hướng dẫn cài đặt từ A–Z (Cho người mới Clone về)

### Bước 1: Clone dự án về máy

```bash
git clone https://github.com/HoangNguyetHa0310/AI-video-production-studio.git
cd AI-video-production-studio
```

### Bước 2: Cài đặt thư viện Python & Node.js

```bash
# Tạo môi trường ảo .venv và cài đúng phiên bản thư viện Python
uv sync --locked

# Cài thư viện giao diện & Remotion Renderer, sau đó build gói xem trước
npm ci
npm run build:preview
```

### Bước 3: Khởi tạo tệp cấu hình `.env`

```bash
cp .env.example .env
```

> Mặc định `.env` được thiết lập chạy local miễn phí (`LLM_PROVIDER=ollama`, không bật khóa đăng nhập localhost và tự động tìm Google Chrome trên máy).
> - Nếu dùng **Ollama local**, hãy mở ứng dụng Ollama và tải model một lần:
>   ```bash
>   ollama pull qwen3:4b
>   ```
>   *(Ngay cả khi chưa mở Ollama, bạn vẫn dán kịch bản có sẵn và xuất video hoạt hình 2D bình thường nhờ bộ đạo diễn quy tắc offline).*
> - Nếu muốn dùng **Gemini** hoặc **OpenAI** để tạo tranh minh họa AI và chấm Vision QA, mở tệp `.env` và điền `GEMINI_API_KEY=...` hoặc `OPENAI_API_KEY=...`.

### Bước 4: Khởi động Studio

```bash
chmod +x ./start.sh
./start.sh
```

Mở trình duyệt truy cập: **http://127.0.0.1:8000**

---

## 📖 Hướng dẫn sử dụng nhanh trên Web Studio

### 1. Tạo video đầu tiên trong 1 phút
1. Tại màn hình **Tạo video mới**, chọn chế độ:
   - **Kịch bản:** Dán lời bình văn bản thường, kịch bản chia theo `Cảnh 1 / Hình ảnh: / Lời dẫn: / Chữ trên màn hình:`, hoặc bảng phân cảnh 6 cột từ Word/Google Docs/Sheets (bấm **Thử kịch bản mẫu** để xem ví dụ).
   - **Ý tưởng nhanh:** Chỉ cần gõ 1–3 câu chủ đề và chọn thời lượng mục tiêu (`30 giây` → `10 phút`), AI sẽ tự viết kịch bản và phân cảnh.
2. Chọn **Phong cách video (Style)** (mặc định: *2D Comic Bouzuu · 0 USD*) và khung hình (**16:9 Ngang** hoặc **9:16 Dọc**).
3. Bấm **Sản xuất video** — Studio sẽ tự động chia cảnh, khóa ngoại hình nhân vật, thu giọng đọc, chụp lưới Storyboard kiểm tra trước và kết xuất video `.mp4`.

### 2. Học phong cách mới từ bất kỳ video `.mp4` mẫu nào
1. Mở mục **Kho Style & Video mẫu** ở thanh bên trái.
2. Tải lên một tệp video `.mp4` mẫu mà bạn muốn học phong cách (hoặc chép sẵn tệp vào thư mục `video-template/`), đặt tên tùy chọn rồi bấm **Phân tích & Lưu Style**.
3. Bấm **Dùng Style này** — Studio tự áp dụng họ engine, bảng màu, độ dày nét vẽ, kiểu phụ đề và nhịp chuyển cảnh của video mẫu cho các kịch bản tiếp theo.

### 3. Kiểm tra nhanh, chỉnh sửa từng cảnh & Xuất video
- **Nhân vật đã khóa & Lưới Storyboard xem nhanh:** Ngay sau khi tạo tài nguyên, bạn thấy ngay danh sách nhân vật (giới tính, kiểu tóc, màu áo) và ảnh chụp từng cảnh mà chưa cần chờ xuất MP4.
- **Xem bản nháp trực tiếp:** Bấm **Xem bản nháp** ở khung trình phát để phát thử chuyển động + lời đọc + SFX ngay trên trình duyệt bằng Remotion Player (0 giây chờ render).
- **Chỉnh sửa lẻ từng cảnh:** Sửa lời bình → **Lưu lời bình** → **Thu âm lại**, hoặc bấm **Xem 1 Frame** / **Kiểm tra nhanh Storyboard**. Cảnh nào đã ưng ý có thể bấm **Khóa cảnh** để bảo toàn tuyệt đối ở các lần chạy sau.
- **Xuất & Tải MP4:** Mở nút **Xuất video**, chọn khổ `16:9` hoặc `9:16`, bật/tắt phụ đề và bấm **Xuất & Tải về máy (.mp4)**.

---

## ⚙️ Các tùy chọn nâng cao

### 1. Thêm nhạc nền bản quyền sạch của riêng bạn
Bỏ các tệp nhạc `.mp3` / `.wav` (ví dụ từ *YouTube Audio Library*) vào thư mục `music_library/` theo tâm trạng:
- `music_library/dark_documentary/`
- `music_library/tech_explainer/`
- `music_library/dramatic/`
- `music_library/upbeat/`

Studio sẽ tự chọn nhạc khớp phong cách, căn nhịp cắt cảnh (Beat-Sync) và tự hạ nhỏ nhạc nền khi có giọng đọc (Audio Ducking). Nếu thư mục trống, hệ thống tự sinh nhạc nền dự phòng offline.

### 2. Bảng điểm CSV cho phong cách Đua dữ liệu (`Star-Trail Data Race`)
Khi chọn Style **Đua dữ liệu Star Trail**, bạn có thể dán kèm bảng dữ liệu CSV ở cuối ô nội dung để biểu đồ chạy chính xác 100% theo số liệu thật:

```csv
date,entity,score,unit,source
01.2025,Alpha,50,points,Nguồn A
01.2025,Beta,40,points,Nguồn A
02.2025,Alpha,54,points,Nguồn B
02.2025,Beta,62,points,Nguồn B
```

### 3. Giọng đọc tiếng Anh local với Kokoro ONNX (Tùy chọn)
Nếu muốn thu giọng tiếng Anh hoàn toàn offline không qua `Edge-TTS`:

```bash
uv venv --python 3.12 output/kokoro/venv
uv pip install --python output/kokoro/venv/bin/python kokoro-onnx==0.6.1 soundfile==0.14.0
```

Tải `kokoro-v1.0.int8.onnx` và `voices-v1.0.bin` từ [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) đặt vào `output/kokoro/`, sau đó tải lại Studio để chọn giọng **Michael** hoặc **George**.

### 4. Căn phụ đề từng từ bằng MLX Whisper trên Apple Silicon (Tùy chọn)

```bash
export ENABLE_WHISPER_ALIGNMENT=1
export MLX_WHISPER_MODEL=mlx-community/whisper-small-mlx
```

---

## 📁 Cấu trúc thư mục dự án

```text
├── backend/                  # FastAPI server & AI production pipeline
│   ├── main.py               # REST API endpoints & media serving
│   ├── models.py             # Pydantic schemas (Project, Shot, CharacterProfile, StyleDNA...)
│   └── services/             # Đạo diễn LLM, Character Bible, StyleDNA, Pre-Render QA, TTS, SFX
├── renderer/                 # Remotion 4 React/TypeScript video composition engine
│   ├── DocumentaryVideo.tsx  # Trình ghép cảnh & chuyển cảnh chính
│   ├── characterCast.ts      # Khóa danh tính nhân vật nam/nữ xuyên cảnh
│   ├── stageGrammar.ts       # Ngữ pháp nhận diện 17 bối cảnh sân khấu 2D
│   └── components/           # BouzuuComicShot, ParametricBackdrop2D, LineArtShot, StarTrailRace...
├── frontend/                 # Giao diện Web Studio (Neutral Dark Studio, không cần framework nặng)
├── docs/                     # Kịch bản mẫu 6 cột & giấy phép tài nguyên
├── tests/                    # Bộ kiểm thử tự động Python unittest & Node/TypeScript renderer tests
├── video-template/           # (Local, gitignored) Nơi bỏ video .mp4 mẫu để học Style
├── style_presets/            # (Local, gitignored) Các Style Preset JSON bạn đã học từ video mẫu
├── music_library/            # (Local, gitignored) Kho nhạc nền sạch của bạn
├── projects/                 # (Local, gitignored) Dữ liệu dự án, âm thanh và video MP4 đã xuất
└── start.sh                  # Script kiểm tra cổng, build preview và khởi chạy Studio 1 lệnh
```

---

## 🧪 Kiểm thử tự động (Dành cho người phát triển)

Chạy kiểm tra toàn bộ hệ thống trước khi sửa đổi hoặc đóng góp code:

```bash
# 1. Kiểm tra kiểu dữ liệu TypeScript (0 lỗi)
npx tsc --noEmit

# 2. Kiểm tra logic phụ đề, camera, nhãn đua dữ liệu, nhân vật & bối cảnh Remotion
npm run test:renderer

# 3. Kiểm tra cú pháp JavaScript giao diện & đóng gói bản xem trước
node --check frontend/app.js
npm run build:preview

# 4. Chạy toàn bộ bộ kiểm thử Python (offline, không tốn hạn mức API)
.venv/bin/python -m unittest discover -s tests -v
```

---

## 🚢 Triển khai qua Docker (Tùy chọn cho máy chủ / VPS ARM64 & x86_64)

Khi triển khai lên máy chủ từ xa, hãy bật `APP_TOKEN` (hoặc `APP_USERNAME` + `APP_PASSWORD`) trong `.env` để bảo vệ API:

```bash
cp .env.example .env
chmod 600 .env
# Mở .env và đặt APP_TOKEN=<chuỗi-ngẫu-nhiên-dài>, giữ ALLOW_RUNTIME_SETTINGS=false
docker compose up -d --build
docker compose logs -f app
```

Mặc định container chỉ lắng nghe tại `127.0.0.1:8000`; có thể truy cập an toàn qua SSH tunnel (`ssh -L 8000:127.0.0.1:8000 user@IP_MAY_CHU`) hoặc đặt sau HTTPS reverse proxy.

---

## ❓ Xử lý sự cố thường gặp (Troubleshooting)

- **Bấm khởi chạy báo thiếu `uvicorn` hoặc thư viện Python:** Chạy `uv sync --locked` ở thư mục gốc dự án rồi chạy lại `./start.sh`.
- **Giao diện báo *"Thiếu gói giao diện"*:** Chạy `npm ci && npm run build:preview` rồi tải lại trình duyệt (`Cmd+Shift+R`).
- **Mở `http://127.0.0.1:8000` bị hỏi mật khẩu (`401 Unauthorized`):** Mở tệp `.env` và xóa trống các dòng `APP_TOKEN=`, `APP_USERNAME=`, `APP_PASSWORD=` khi dùng trên máy cá nhân.
- **Lỗi không xuất được khung hình Remotion trên macOS:** Kiểm tra máy đã cài **Google Chrome** tại `/Applications/Google Chrome.app` (hoặc khai báo đường dẫn trình duyệt vào `CHROME_BIN` trong `.env`).
