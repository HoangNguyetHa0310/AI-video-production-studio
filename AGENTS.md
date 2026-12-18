# Video AI Studio — Project Context & Rules (`AGENTS.md`)

> Hướng dẫn cho agent làm việc trong repository này. Các mục tiêu dưới đây không mặc nhiên là tính năng đã hoàn thành.

## Kim chỉ nam & Lưu vết tiến hóa dự án (`implementation-plan-versions/`)
- **Kim chỉ nam (North Star):** Đưa vào **1 kịch bản (hoặc ý tưởng)** + **1 video mẫu cung cấp phong cách** (`video-template/`) → hệ thống tự động tạo ra **1 video AI hoàn chỉnh đúng phong cách mẫu đó**, sẵn sàng đăng YouTube/Shorts.
- **Bắt buộc đọc đầu tiên:** Trước khi lập kế hoạch hay sửa code lớn, mọi agent phải đọc `implementation-plan-versions/STATE.md` để nắm rõ trạng thái thực tế, các commit đã làm và **danh sách sai lầm quá khứ không được lặp lại**.
- **Quy ước cập nhật:** Mọi kế hoạch mới lưu thành `implementation-plan-versions/implementation_plan_vN.md` (tăng dần theo phiên bản). Sau khi triển khai xong mỗi phiên bản, cập nhật `implementation-plan-versions/STATE.md` (trạng thái, commit, bài học mới) rồi commit & push.

## Quy trình Git theo sở thích chủ dự án
- Chủ dự án tập trung vào ý tưởng và chất lượng sản phẩm; agent chủ động lập trình, kiểm tra, tạo commit bằng tiếng Việt và push các thay đổi thuộc nhiệm vụ lên nhánh upstream hiện tại sau khi hoàn thành, không cần hỏi lại cho từng lần thông thường.
- Trước khi commit, xem trạng thái Git, chỉ đưa vào các thay đổi thuộc nhiệm vụ và không đưa bí mật như `.env` vào Git. Giữ nguyên thay đổi không liên quan; báo cáo commit, kết quả push và các kiểm tra đã chạy.
- Không force push, ghi đè lịch sử, xử lý xung đột bằng cách bỏ thay đổi, hay đẩy sang đích khác nếu chưa được yêu cầu; nếu gặp trở ngại, báo rõ và xin hướng dẫn khi cần.

## Trạng thái triển khai và kiểm tra
- `backend/` là FastAPI và pipeline Python; `frontend/` là giao diện tĩnh; `renderer/` là Remotion; mẫu đầu vào nằm trong `docs/`.
- TTS hiện dùng Edge-TTS, có dự phòng macOS; căn từ dùng WordBoundary, tùy chọn MLX Whisper và có dự phòng ước lượng. Kokoro, image-to-video và độ chính xác mili-giây tuyệt đối là mục tiêu, không được khẳng định đã hoàn thành nếu chưa kiểm chứng.
- Chạy ứng dụng: `./start.sh`. Kiểm tra offline: `.venv/bin/python -m unittest discover -s tests`. Kiểm tra TypeScript: `npx tsc --noEmit`. API, TTS và render thực tế có thể cần mạng, khóa và công cụ cục bộ; báo rõ những gì chưa chạy.
- Kịch bản mẫu và các con số lịch sử là dữ liệu đầu vào, không tự động được xác minh. Giữ nguyên mã cảnh, thứ tự, màu và nội dung trích dẫn; nêu điểm chưa chắc chắn khi kiểm duyệt.
- Không tự cài phần mềm hệ thống hoặc làm thay đổi cấu hình cá nhân ngoài phạm vi nhiệm vụ; kiểm tra `ffmpeg` và hướng dẫn cài khi thiếu.

## 1. Mục tiêu dự án & Chân dung người dùng
- **Chủ dự án:** Người sáng tạo nội dung tập trung vào **ý tưởng & kịch bản**, **không có kỹ năng dựng phim/cắt ghép thủ công**.
- **Sản phẩm cần xây dựng:** Một **Local Web App ("AI Storyboard Director Studio")** chạy ngay trên máy Mac của người dùng: chỉ cần ném ý tưởng thô hoặc dán kịch bản phân cảnh (6 cột) vào là hệ thống tự động tạo ra video `.mp4` hoàn chỉnh, cho phép xem trước trên trình duyệt và bấm tạo lại lẻ từng phân cảnh nếu chưa ưng.
- **Thị trường mục tiêu:** **Quốc tế (Tiếng Anh — US/UK/Global)**, định hướng kênh **Phim tài liệu Hoạt hình 2D Điện ảnh (Cinematic 2D Animated Documentary)** theo phong cách *Fern, Lemmino, Imperial, Neo, Kurzgesagt* (RPM cao, tránh tuyệt đối nội dung "AI Slop" ghép stock đại trà).

## 2. Cấu trúc Kịch bản đầu vào chuẩn (6 cột)
Xem kịch bản mẫu thực tế tại: `docs/sample-storyboard-uss-indianapolis.md` (8 phân cảnh, ~2 phút, chủ đề *USS Indianapolis 1945 & Jacques Cousteau*).

Hệ thống phải đọc hiểu cả văn bản dán thô (dính cột từ bảng Word/Docs/Sheet) lẫn ý tưởng ngắn và chuẩn hóa thành JSON gồm 6 trường cho mỗi Shot (`1.1`, `1.2`...):
1. **Cú máy (`shot_id`):** Mã phân cảnh (`1.1`, `1.2`...).
2. **Thời gian (`timing`):** Khung thời gian ước tính ban đầu, sau đó **tự động co giãn khớp chính xác từng mili-giây** với độ dài file giọng đọc TTS thực tế của cảnh đó.
3. **Lời bình (`narration`):** Tự động biên tập/chuyển ngữ sang **Tiếng Anh phong cách Documentary Narrator** trầm ấm, giàu kịch tính (vẫn hiển thị bản dịch tiếng Việt trên Web UI để người dùng dễ kiểm duyệt).
4. **Hình ảnh & Chuyển động (`visual_spec`):** Tự động phân loại thành 2 nhánh xử lý:
   - **Nhánh A — Tranh/Hoạt hình 2D Điện ảnh (`2d_illustration`):** Sinh hình minh họa 2D đồng nhất phong cách (ví dụ cảnh tàu trúng ngư lôi `1.1`, mặt cắt đại dương `1.2`, cận cảnh thủy thủ `1.4`, đàn cá mập đầu trắng `1.5`, tàu Calypso `1.8`). Hỗ trợ chế độ tiết kiệm (2.5D Parallax + lớp phủ hạt khói/lửa/nước/ánh sáng bằng code) và chế độ nâng cao (gọi API Image-to-Video).
   - **Nhánh B — Đồ họa chuyển động chính xác bằng Code (`motion_graphic`):** Những cảnh đòi hỏi mã màu, bản đồ, radar, chữ viết hiện theo nhịp đọc (như cảnh `1.3` bản đồ hải quân `#081B29` quét radar, cảnh `1.7` nhật ký hải trình `#F2EAD3` viết chữ mực đen & gạch chân bút đỏ `#C93B2B`) **bắt buộc render bằng code Remotion / HTML-CSS-SVG** để đúng 100% chính tả và mã màu.
5. **Góc máy & Chuyển cảnh (`camera_transition`):** Tự động ánh xạ sang hiệu ứng camera trong engine render (`Camera Shake`, `Push-in`, `Split-level pan`, `Top-down Zoom-out`, `Orbital pan`, `Cross-dissolve`, `Macro Tilt`, `Horizontal Establishing Pan`).
6. **Hiệu ứng âm thanh (`sfx_cues`):** Tự động tìm/sinh hiệu ứng âm thanh nền & điểm nhấn (sóng đêm, ngư lôi rít, tiếng nổ, sonar bíp, tiếng bút máy viết trên giấy, tiếng còi tàu...) và trộn đa kênh kèm **Audio Ducking** (tự hạ âm lượng nhạc/SFX khi có giọng đọc).

## 3. Hạ tầng Máy & Kiến trúc Kỹ thuật đã chốt
- **Phần cứng:** macOS trên chip **Apple M6 (16GB Unified RAM)**. Đã có `node` và `python3`. (Khi khởi tạo pipeline cần kiểm tra và cài `ffmpeg` qua Homebrew nếu chưa có).
- **Lõi Render & Hậu kỳ:** Kết hợp kiến trúc từ hệ sinh thái mã nguồn mở **Remotion / HyperFrames (`heygen-com/hyperframes`) + OpenMontage patterns + FFmpeg**:
  - **Voiceover (TTS) 0 USD cho Tiếng Anh:** Ưu tiên **Kokoro-82M TTS** chạy local trên Apple M6 (giọng Mỹ/Anh tự nhiên) hoặc Edge-TTS / ElevenLabs tùy chọn.
  - **Word-level Subtitles 0 USD:** **Whisper (`whisper.cpp` / `mlx-whisper`)** căn phụ đề chuẩn từng từ.
- **Tài nguyên AI hiện có của người dùng (Cấu hình chi tiết nằm trong `.env` — TUYỆT ĐỐI không hardcode API key vào code hay Git):**
  - **LLM chính (OpenAI-compatible API):** Biến `NHUBCODE_BASE_URL` (`https://api.nhubcode.io.vn/v1`), model `NHUBCODE_MODEL` (`claude-sonet-5.5-high` — lưu ý trên server nhubcode tên model viết 1 chữ `n`), gói quota `10M Token`, kiểm tra hạn mức tại `NHUBCODE_QUOTA_URL` (`https://api.nhubcode.io.vn/check`). Dùng cho toàn bộ tác vụ biên kịch tiếng Anh, bóc tách Storyboard JSON, viết prompt đồng nhất nét vẽ 2D và sinh code đồ họa động Remotion/SVG.
  - **Tài khoản khác:** Người dùng đang có gói **Gemini Pro** cá nhân (lưu ý phân biệt gói chat web Gemini Pro với `GEMINI_API_KEY` của Google AI Studio khi tích hợp tạo ảnh/đa phương thức).

## 4. Nguyên tắc Bảo mật & An toàn Kênh
- Không bao giờ commit file `.env` hoặc in trọn vẹn API key ra file được theo dõi bởi Git.
- Tuyệt đối không dùng Selenium/bot giả lập trình duyệt hay vượt CAPTCHA để đăng bài; chỉ xuất file `.mp4` sạch (`16:9` và/hoặc `9:16`) hoặc đăng qua **Official API** (YouTube Data API v3, TikTok Content Posting API, Meta Graph API) có bước người dùng duyệt trước (Human-in-the-loop).
