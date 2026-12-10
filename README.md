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

## 🚀 Cách khởi động nhanh (Chỉ 1 lệnh)

```bash
chmod +x /Users/hoangpv/Project/video-ai/start.sh
/Users/hoangpv/Project/video-ai/start.sh
```

Sau đó mở trình duyệt truy cập: **http://127.0.0.1:8000**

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
