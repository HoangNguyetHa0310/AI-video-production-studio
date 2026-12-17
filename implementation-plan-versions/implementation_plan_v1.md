# Kế Hoạch Triển Khai (v1): Video AI Studio — Học & Dựng Theo Phong Cách Video Mẫu

## Mục tiêu sản phẩm
Biến `video-ai` thành một **Local Web Studio** hoạt động theo luồng 3 bước đơn giản:
1. **Đưa vào 1 video mẫu** bất kỳ vào `video-template/` hoặc tải lên qua Web UI (ví dụ: kiểu Motion Graphic Explainer như `video-mau.mp4`, hoặc Phim tài liệu 2D kiểu Fern/Lemmino) -> hệ thống tự giải phẫu và **khóa thành một Style Preset** tái sử dụng vĩnh viễn.
2. **Đưa vào kịch bản / ý tưởng mới** -> hệ thống tự động chia nhịp, tạo hình ảnh/đồ họa, giọng đọc, nhạc nền và dựng thành video hoàn chỉnh **đúng phong cách đã khóa**.
3. **Xem trước & sửa nhanh từng cú máy** -> xuất file `.mp4` chuẩn YouTube kèm Thumbnail và SEO.

---

## Kiến trúc tổng thể luồng mới

```mermaid
flowchart LR
    A["Video mẫu (.mp4)\nvideo-template/"] --> B["Bộ Giải Phẫu Style\n(FFmpeg + AI Vision)"]
    B --> C["Style Preset đã khóa\n(JSON / Skill)"]
    D["Kịch bản / Ý tưởng mới"] --> E["Đạo diễn AI\n(Bỏ giới hạn 8 cảnh\n+ Chia SubShot)"]
    C --> E
    E --> F["Tạo tài nguyên\n(Remotion UI / Ảnh 2D\n+ Voice + Nhạc thật)"]
    F --> G["Nghiệm thu nhanh\n(Frame tĩnh từng SubShot)"]
    G --> H["Render .mp4 chuẩn YouTube\n+ Thumbnail 1280x720"]
```

---

## Lộ trình triển khai 4 Giai đoạn

### Giai đoạn 1 — Động cơ Kể chuyện & Nhịp cắt `SubShot` (Ưu tiên cao nhất)
- **Bỏ giới hạn cố định 8 cảnh / 90–130s** trong `backend/services/llm_director.py`: tự động tính số cảnh và số cú máy dựa theo thời lượng người dùng yêu cầu (1 phút, 3 phút, 5 phút, 10 phút...).
- **Bổ sung thực thể `SubShot`** bên trong mỗi cảnh lớn (`1.5a`, `1.5b`, `1.5c`...):
  - Mỗi `SubShot` gắn chặt với `word_timestamps` của giọng đọc.
  - Áp dụng luật nhịp cắt: **mỗi hình chỉ giữ 2–8 giây** (tùy theo tốc độ của Style Preset), đổi hình ngay khi lời bình chuyển ý/sự kiện.
- **Mở rộng cổng kiểm tra (`visual_review.py`)**: cảnh báo ngay nếu có `SubShot` quá dài, mô tả hình ảnh bị trùng lặp liên tiếp, hoặc lệch thời lượng mục tiêu.

### Giai đoạn 2 — Bộ Giải Phẫu Video Mẫu & Khóa `Style Preset`
- **Tạo module `style_extractor.py`**:
  - Đọc video mẫu từ `video-template/` hoặc file `.mp4` người dùng tải lên trên Web UI.
  - Dùng FFmpeg trích khung hình đại diện theo từng mốc đổi cảnh + đo nhịp cắt trung bình + thông số khung hình (`16:9` / `9:16`).
  - Dùng AI phân tích và xuất ra **`StylePreset` JSON** gồm:
    - `visual_mode`: `motion_graphic_ui` (kiểu `video-mau.mp4`), `2d_documentary` (kiểu phim tài liệu 2D), hoặc `hybrid`.
    - `palette` (mã màu nền, chữ, màu nhấn), `typography` (font, kiểu phụ đề), `safe_zone`.
    - `pacing` (nhịp cắt min/max giây), `camera_motion` (spring, zoom, parallax).
    - `voice_style` (tốc độ đọc, cắt khoảng lặng) & `music_mood`.
- **Giao diện Quản lý Style Preset trên Web UI**:
  - Người dùng xem lại thông số hệ thống vừa giải phẫu, chỉnh sửa lại theo gu riêng rồi bấm **Lưu & Khóa Preset**.
  - Các video sau chỉ cần chọn Preset có sẵn, đảm bảo video #1 và video #100 đồng bộ tuyệt đối.

### Giai đoạn 3 — Mở rộng Engine Render cho đa phong cách & Âm thanh chuẩn YouTube
- **Hai nhánh render linh hoạt trong `renderer/` (Remotion):**
  - *Nhánh Motion Graphic / Explainer (như `video-mau.mp4`):* bổ sung bộ component đồ họa sạch (thẻ UI, sơ đồ quy trình, hộp code/prompt, highlight từ khóa theo nhịp đọc, hiệu ứng spring & con trỏ chuột).
  - *Nhánh 2D Documentary:* giữ nguyên phong cách tranh 2D có chiều sâu + 2.5D parallax, bổ sung khóa `Style Bible` cố định để giữ nhất quán nhân vật/bối cảnh.
- **Nâng cấp Âm thanh chuẩn xuất bản:**
  - Thay nhạc nền tổng hợp bằng **kho nhạc sạch có giấy phép** (YouTube Audio Library lưu local theo nhóm cảm xúc: *Tech Explainer*, *Dark Documentary*, *Dramatic*).
  - Tự động cắt khoảng lặng thừa của giọng đọc bằng FFmpeg, giữ Audio Ducking và chuẩn đầu ra **-14 LUFS** cho YouTube.

### Giai đoạn 4 — Nghiệm thu nhanh & Gói Xuất Bản YouTube
- **Nghiệm thu bằng Frame tĩnh (`remotion still`) trước khi render `.mp4`:**
  - Xuất nhanh 1 ảnh preview cho mỗi `SubShot` để rà toàn bộ mạch hình ảnh trong 10 giây (kiểm tra tiêu chí *"tắt tiếng vẫn hiểu câu chuyện"*).
  - Cho phép bấm **Tạo lại** hoặc nhập lệnh sửa nhanh riêng từng `SubShot` trên Web UI rồi mới bấm render video cuối.
- **Gói xuất bản hoàn chỉnh:**
  - Tự động sinh **Thumbnail `1280×720`** từ khung hình ấn tượng nhất + tiêu đề nổi bật.
  - Xuất kèm file `.mp4` sạch, phụ đề `.srt`, và bộ SEO YouTube (Title, Description, Chapters, Hashtags).

---

## Tiêu chí nghiệm thu sau khi hoàn thành
1. **Đúng phong cách mẫu:** Màu sắc, font chữ, bố cục và nhịp dựng khớp với `Style Preset` đã khóa.
2. **Tắt tiếng vẫn hiểu chuyện:** Hình ảnh đổi liên tục theo sự kiện trong lời bình, không có cảnh nào đứng yên quá 8 giây.
3. **Âm thanh sạch, có cảm xúc:** Nhạc thật đúng mood, giọng đọc tự nhiên không có khoảng lặng chết, đạt `-14 LUFS`.
4. **Sửa nhanh dưới 20 phút:** Chỗ nào chưa ưng có thể bấm tạo lại lẻ từng `SubShot` trên Web UI.
5. **Sẵn sàng đăng YouTube:** Đủ `.mp4` (1080p), Thumbnail `1280×720`, phụ đề và SEO.
