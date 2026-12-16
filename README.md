# 🎬 CineBoard AI Studio — Xưởng Sản Xuất Phim Tài Liệu Hoạt Hình 2D Quốc Tế

Hệ thống sản xuất video AI tự động khép kín chạy ngay trên máy Mac Apple Silicon của bạn, thiết kế riêng cho người tập trung vào **ý tưởng & kịch bản** (không cần kỹ năng dựng phim hay cắt ghép).

## ✨ Tính năng cốt lõi
1. **Đạo diễn AI (Claude Sonnet 5.5):** Ném kịch bản phân cảnh thô (6 cột, kể cả bị dính dòng) hoặc chỉ 1 câu ý tưởng — tự động viết lời bình Tiếng Anh chuẩn phim tài liệu Mỹ (*Fern / Lemmino / Imperial* style), chia phân cảnh JSON và tạo trọn bộ tiêu đề/mô tả/chapters/hashtags cho YouTube, TikTok và Facebook Reels.
2. **Kết hợp Hoạt hình 2D Điện ảnh & Đồ họa Code chính xác (Remotion 4):**
   - **Cảnh Hoạt hình 2D (`2d_cinematic`):** Sinh tranh minh họa 2D đồng nhất phong cách + hiệu ứng máy quay (`Camera Shake`, `Push-in`, `Split-level Pan`, `Bird's-eye Descend`, `Horizontal Pan`) + hiệu ứng hạt thời gian thực (tia lửa vụ nổ, bọt khí & tia nắng dưới đáy biển, ánh bình minh).
   - **Cảnh Đồ họa Chuyển động (`motion_graphic`):** Tự động code hóa bản đồ hải quân quét radar (`#081B29`), trang nhật ký hải trình cổ điển (`#F2EAD3`) hiện chữ theo giọng đọc và gạch chân bút đỏ (`#C93B2B`), thẻ số liệu động — chuẩn 100% chính tả và mã màu.
3. **Giọng đọc Tiếng Anh + Phụ đề từng từ + Trộn SFX đa lớp (0 USD):**
   - Giọng đọc thuyết minh Tiếng Anh trầm hùng (`edge-tts` WordBoundary + dự phòng macOS offline TTS) tự co giãn thời lượng từng cảnh khớp khít từng mili-giây.
   - Tự tổng hợp hiệu ứng âm thanh điện ảnh (sóng biển đêm, ngư lôi rít, tiếng nổ, sonar bíp, nhịp tim, động cơ cánh quạt, tiếng ngòi bút máy trên giấy, còi tàu...) + nhạc nền phim tài liệu + **Audio Ducking** tự hạ âm lượng nền khi có lời bình, chuẩn hóa âm lượng `-15 LUFS`.
4. **Xuất đa khung hình:** Hỗ trợ cả `16:9` (`1920x1080` YouTube Documentary) và `9:16` (`1080x1920` TikTok / Shorts / Facebook Reels), kèm file phụ đề `.srt` và `thumbnail.png`.
5. **Production checkpoints & Human-in-the-loop:** Mỗi dự án lưu stage, manifest asset và trạng thái duyệt/khóa từng shot; có thể tiếp tục sau khi pipeline bị gián đoạn mà không tạo lại asset còn nguyên.
6. **Quality gate hậu kỳ:** Sau khi mux MP4, hệ thống dùng `ffprobe` để ghi nhận file tồn tại, thời lượng render và chênh lệch timeline.

## 🧭 Cơ chế vận hành mới

- Mỗi shot có trạng thái `draft → review → approved → locked`.
- Shot đã `locked` không bị regenerate tự động.
- API `POST /api/projects/{id}/resume` tiếp tục từ checkpoint gần nhất.
- Asset đã có trong manifest sẽ được tái sử dụng (voice, SFX và artwork).
- Có thể bật căn phụ đề bằng MLX Whisper trên Apple Silicon:

```bash
export ENABLE_WHISPER_ALIGNMENT=1
export MLX_WHISPER_MODEL=mlx-community/whisper-small-mlx
```

Nếu MLX Whisper chưa cài hoặc model chưa tải, hệ thống tự quay về Edge-TTS WordBoundary và phân bổ thời gian dự phòng.

Storyboard được kiểm tra trước khi tạo tài nguyên; bảng Markdown có mã cảnh được đối chiếu thứ tự và màu đồ họa. Ảnh từ nguồn dự phòng có cảnh báo ở từng cảnh. Sau khi xuất, ứng dụng kiểm tra tệp, hình, âm thanh, kích thước, thời lượng và tệp SRT nếu bật phụ đề; trạng thái **Cần kiểm tra** cho biết có kiểm tra chưa đạt hoặc ảnh dự phòng. Hãy xem và nghe video trước khi xuất bản.

Nếu server bị dừng giữa chừng, mở lại ứng dụng và bấm **Tiếp tục từ checkpoint**. Chỉ chạy một worker server: cơ chế ngăn các tác vụ trùng cho cùng dự án hoạt động trong một tiến trình, không phải hàng đợi phân tán.

Kiểm tra offline: `.venv/bin/python -m unittest discover -s tests -v` và `npx tsc --noEmit`. GitHub Actions chạy các kiểm tra này khi push hoặc mở pull request; chúng không gọi API hay đánh giá chất lượng hình ảnh/giọng đọc thực tế.

### Kiểm tra chuyển động và phụ đề

Dùng Node.js 22.6 trở lên để chạy trực tiếp mô-đun TypeScript chia phụ đề dùng chung cho video và SRT. Chạy `npm run test:renderer` để kiểm tra việc khôi phục dấu câu, giới hạn hai dòng và bảy từ mỗi cụm, thời điểm tô sáng từ, chuyển động camera và độ phủ khung hình. Phụ đề đối chiếu lời bình với các mốc từ đã thu. Nếu sửa lời bình, hãy thu âm lại trước khi xuất.

Để thử giao diện với dữ liệu tạm, chạy `PYTHONPATH=. .venv/bin/python tests/preview_shots.py` ở thư mục gốc. Trong cửa sổ Terminal khác, chạy các lệnh sau từ cùng thư mục. Đóng máy chủ thử bằng Ctrl+C khi xong.

```bash
mkdir -p output/playwright
cd output/playwright
npx --yes --package @playwright/cli playwright-cli --session cityreview open http://127.0.0.1:18927 --browser=chrome
npx --yes --package @playwright/cli playwright-cli --session cityreview run-code --filename=../../tests/shot-controls.js
npx --yes --package @playwright/cli playwright-cli --session cityreview close
```

Ảnh kiểm tra nằm tại `output/playwright/beats.png` và `output/playwright/city-locked.png`. Thư mục `output/` và các bản phim MP4 chỉ lưu cục bộ.

## 🚀 Cách khởi động nhanh (Chỉ 1 lệnh)

```bash
chmod +x /Users/hoangpv/Project/video-ai/start.sh
/Users/hoangpv/Project/video-ai/start.sh
```

Sau đó mở trình duyệt truy cập: **http://127.0.0.1:8000**

## Chọn nguồn hình cho từng cảnh

Trong **Bảng phân cảnh**, mở khóa cảnh minh họa rồi chọn **Nguồn hình**. Thao tác này đưa cảnh về trạng thái **Chờ duyệt**. Lời bình, âm thanh và thời lượng vẫn giữ nguyên. Chọn **Xuất 16:9** hoặc **Xuất 9:16** để áp dụng thay đổi vào video. Các cảnh đồ họa như bản đồ và nhật ký dùng mẫu riêng.

- **Ảnh minh họa** dùng ảnh đã có nếu phù hợp với tỷ lệ xuất. Camera di chuyển theo các mốc thời gian và đổi khung theo nhịp lời bình. Mở mục **Lời bình, âm thanh** để xem các nhịp máy đã lưu. Với dự án cũ chưa có nhịp, lần xuất tiếp theo sẽ tính và lưu nhịp cho cảnh minh họa. Với ảnh đã phóng lớn hoặc ảnh Pollinations cũ chưa rõ kích thước nguồn, mức phóng thêm của mỗi nhịp giới hạn ở 1,14×. Nhân vật trong ảnh vẫn là hình tĩnh. Chọn lại mục này để quay về ảnh sau khi thử một mẫu.
- **Phố đêm 2D phân lớp** có người đi bộ, xe và các lớp nền cuộn với tốc độ khác nhau. Mẫu phù hợp với cảnh đường phố hiện đại theo phong cách vector phẳng.
- **Bờ biển 3D khủng long** dùng Three.js và Remotion để dựng hai nhân vật, ba góc máy, sóng tràn và tro bay. Có thể thử ở cảnh 1.4 của dự án khủng long.

Chạy `npm run remotion:studio` để xem trước `ParallaxWalk`, `ParallaxWalkVertical`, `CretaceousCoast` và `CretaceousCoastVertical`. Hai mẫu dùng nhân vật dựng sẵn.

Để phát triển từ mẫu này, dùng [skill Remotion](https://github.com/remotion-dev/skills) cho timeline và góc máy. [Blender Rigify](https://docs.blender.org/manual/en/latest/addons/rigging/rigify/index.html) hỗ trợ dựng bộ xương nhân vật dùng lại giữa các cảnh. [Runway](https://docs.dev.runwayml.com/guides/models/) hoặc [fal Wan](https://fal.ai/models/fal-ai/wan/v2.7/image-to-video/api) có thể tạo clip từ ảnh tham chiếu cho các cảnh cần chuyển động phức tạp.

## 🔎 Phân tích video tham chiếu có quyền sử dụng

Trong màn tạo dự án, mở **Phân tích cấu trúc video tham chiếu**, dán URL YouTube/TikTok (để ghi nguồn) và tải lên bản video mà bạn có quyền dùng để phân tích. Studio dùng PySceneDetect và `ffprobe` tại máy để tạo brief về thời lượng, nhịp cắt và các vai trò nhịp truyện; tệp tạm bị xóa ngay sau khi phân tích.

Brief chỉ được chuyển vào đạo diễn AI như tham chiếu cấu trúc. Nó không tạo transcript, không lưu/tái sử dụng frame hoặc âm thanh nguồn, và prompt cấm sao chép lời thoại, chuỗi cảnh, phong cách nhận diện, nhạc/SFX hay tài sản của video tham chiếu. YouTube không cho phép tải hay sử dụng nội dung trừ khi dịch vụ hoặc chủ sở hữu quyền cho phép, vì vậy Studio không tự tải video từ link; hãy dùng bản mà bạn có quyền sử dụng. [YouTube Terms](https://yt-terms.static.usercontent.goog/pdf/terms/20231215/en_us_20231215.pdf)

Thành phần nguồn mở được tích hợp: [PySceneDetect (BSD-3-Clause)](https://github.com/Breakthrough/PySceneDetect) cho scene-cut/pacing. Các lựa chọn giai đoạn sau là faster-whisper/WhisperX để căn transcript theo từ khi người dùng có quyền xử lý audio; chúng chưa được bật mặc định vì tải model lớn trên máy cục bộ.

## 🚢 Triển khai Docker trên VPS ARM64

Ảnh Docker được thiết kế để build ngay trên máy chủ đích, tránh khác biệt giữa
Apple Silicon và Oracle Ampere ARM64:

```bash
cp .env.example .env
chmod 600 .env
# Điền NHUBCODE_API_KEY và APP_TOKEN trong .env
docker compose up -d --build
docker compose logs -f app
```

Mặc định container chỉ bind vào `127.0.0.1:8000`. Có thể truy cập an toàn qua
SSH tunnel:

```bash
ssh -L 8000:127.0.0.1:8000 ubuntu@IP_MAY_CHU
```

Sau đó mở `http://127.0.0.1:8000` trên máy cá nhân. Khi đặt Caddy hoặc reverse
proxy HTTPS phía trước, hãy giữ `APP_TOKEN` hoặc cặp `APP_USERNAME`/`APP_PASSWORD`
để bảo vệ toàn bộ API và thư mục media. Không bật `ALLOW_RUNTIME_SETTINGS` trên
máy chủ công khai; cấu hình API nên được thay đổi trực tiếp trong `.env`.

Health check dành cho UptimeRobot:

```text
https://ten-mien-cua-ban.example/api/health
```
