# Kế Hoạch Triển Khai (v3): Đại Tu Giao Diện Web Studio (Chuẩn Bố Cục OpenCut / Dark Studio)

> Giải quyết triệt để vấn đề giao diện hiện tại đơn điệu, rối thông tin và khó dùng; đồng thời đưa toàn bộ tính năng v1 & v2 (`Style Preset từ video-template/`, `StarTrailRace`, `SubShot`, `Target Duration`, `Thumbnail 1280×720`, `Render Self-QA`) ra bề mặt trực quan, dễ thao tác chỉ trong vài cú bấm.

---

## 1. Chẩn đoán giao diện hiện tại (`frontend/`)
- **Quá giống biểu mẫu web cũ:** Nền sáng nhạt, bố cục form dài dọc, mọi thứ bị nhồi thành danh sách khiến người dùng không nhìn thấy bức tranh tổng thể của video.
- **Ẩn mất các tính năng quan trọng nhất:**
  - Chưa có khu vực quản lý & giải phẫu **Video mẫu (`video-template/`) → Style Preset**.
  - Chưa có bộ chọn **Thời lượng mục tiêu** (`1p / 3p / 5p / 10p`) và **Visual Engine** (`StarTrailRace`, `Explainer UI`, `2D Documentary`).
  - Chưa có **Timeline trực quan** hiển thị độ dài từng cảnh, vạch `SubShot` và điểm cảnh báo QC.
  - Chưa có khu vực **Gói Xuất Bản YouTube** (Thumbnail `1280×720`, `.mp4`, `.srt`, SEO, báo cáo `Render Self-QA`).

---

## 2. Thiết kế giao diện mới — Kiến trúc Studio 3 Khung (Cảm hứng OpenCut & Linear)

```mermaid
flowchart LR
    L["Cột Trái (270px)\n• + Dự án mới\n• Kho Style Preset & video-template/\n• Danh sách Dự án + trạng thái"]
    C["Trung Tâm (Studio Stage)\n• Màn hình Preview Video / Frame / Thumbnail\n• Thanh tiến trình 5 bước sản xuất\n• Timeline kéo/chọn Shot & SubShot theo giây"]
    R["Cột Phải (360px - Inspector)\n• Tab Cảnh: Sửa lời bình, prompt, tạo lại lẻ\n• Tab Xuất bản: Thumbnail 1280x720, MP4, SRT, SEO\n• Tab QA: Báo cáo Self-QA & kiểm duyệt nhịp"]
    L --- C --- R
```

### Hệ thống thẩm mỹ (Design System)
- **Dark Studio chuyên nghiệp:** Nền chính `#090B10`, bề mặt panel `#111520`, thẻ nổi `#171C2B`, viền tinh tế `rgba(255,255,255,0.08)`, chữ chính `#F8FAFC`, chữ phụ `#94A3B8`, màu nhấn xanh điện `#3B82F6` & xanh ngọc trạng thái `#10B981`.
- **Giữ tốc độ khởi chạy tức thì:** Thiết kế bằng HTML5 + CSS Design Tokens hiện đại + Vanilla JS mô-đun (tương thích 100% với `./start.sh` và các bài kiểm thử hiện có, không cần dựng thêm build server nặng nề).

---

## 3. Lộ trình triển khai 4 hạng mục trong v3

### Hạng mục 3.1 — Thanh điều hướng & Trung tâm `Style Preset` từ `video-template/`
- **Bảng Style Preset ngay trên giao diện:**
  - Hiển thị trực quan các Preset đã khóa (`Star-Trail Data Race`, `Clean Explainer UI`, `Cinematic 2D Documentary`, và các Preset tự tạo) dưới dạng thẻ có **3 chấm bảng màu** (`bg / accent / text`), nhãn nhịp cắt (`1.5–4.0s`) và loại engine.
  - Danh sách tệp trong thư mục `video-template/` kèm nút **1-click "Giải phẫu Style"** (gọi `POST /api/style-presets/extract`) để tự động rút màu sắc, khung hình, nhịp cắt và lưu thành Preset mới ngay trên Web UI.

### Hạng mục 3.2 — Màn hình "Tạo Video Mới" trực quan 3 bước rõ ràng
1. **Bước 1 — Chọn Style Preset (Card trực quan):** Bấm chọn 1 thẻ phong cách -> tự động điền tỉ lệ khung hình, giọng đọc và chế độ dựng hình tương ứng.
2. **Bước 2 — Chọn Thời lượng & Đầu ra:** Nút chọn nhanh thời lượng mục tiêu (`60s`, `120s`, `180s`, `300s`, `600s`), khung hình (`16:9 YouTube` / `9:16 Shorts`), và giọng đọc.
3. **Bước 3 — Nhập Ý tưởng / Kịch bản:** Ô soạn thảo rộng, rõ đếm từ & ước tính số cảnh, kèm nút nạp mẫu nhanh (có cả mẫu *4 năm cạnh tranh AI — StarTrailRace* và mẫu *USS Indianapolis*).

### Hạng mục 3.3 — Màn hình Studio Dự án: Viewport + Timeline + Inspector
- **Thanh tiến trình 5 chặng rõ ràng:** `1. Kịch bản` → `2. Voice & Timestamp` → `3. Visual / Data` → `4. Hòa âm -14 LUFS` → `5. Render & Self-QA`.
- **Viewport Trung tâm:** Trình phát video `.mp4` (chuyển nhanh giữa bản `16:9`, `9:16`, và ảnh `Thumbnail 1280×720`) hoặc xem ảnh preview lớn của cảnh đang chọn.
- **Timeline trực quan ở đáy màn hình:**
  - Mỗi cảnh là một khối có chiều rộng tỉ lệ theo `duration_sec`, hiện mã cảnh (`1.1`, `1.2`...), loại cảnh (`StarRace` / `Explainer` / `2D`), số lượng `SubShot`, và chấm đỏ nếu có cảnh báo từ `visual_review.py`.
  - Bấm vào bất kỳ khối nào trên Timeline → **Inspector bên phải** lập tức mở chi tiết cảnh đó để sửa lời bình, prompt, mẫu đồ họa, khóa cảnh hoặc bấm **Tạo lại lẻ cảnh này**.

### Hạng mục 3.4 — Bảng Xuất Bản YouTube & Báo cáo Self-QA
- **Tab Xuất Bản (1 màn hình đủ hết để đăng YouTube):**
  - Nút **Tạo Thumbnail `1280×720`** (gọi `POST /api/projects/{id}/thumbnail`), xem trước ảnh thumbnail ngay tại chỗ và nút tải xuống.
  - Nút tải `.mp4` (16:9 / 9:16), tải phụ đề `.srt`.
  - Các ô Copy 1-click cho: **Tiêu đề YouTube**, **Mô tả**, **Chapters mốc thời gian**, và **Hashtags**.
- **Tab Kiểm duyệt & QA:**
  - Hiển thị bảng chấm điểm trực quan (độ dài mục tiêu vs thực tế, cảnh chưa có `SubShot`, cảnh lặp mẫu liền kề, kết quả `Render Self-QA`).

---

## 4. Tiêu chí nghiệm thu v3
1. Mở `./start.sh` lên thấy ngay giao diện **Dark Studio 3 cột** sạch, hiện đại, mọi thông tin quan trọng nằm trong tầm mắt (không phải cuộn dài đi tìm).
2. Chọn được video trong `video-template/` để giải phẫu thành **Style Preset** ngay trên giao diện và dùng Preset đó tạo dự án mới.
3. Trong màn hình dự án: nhìn rõ **Timeline theo giây**, bấm sửa lẻ từng cảnh ở cột phải, và tạo/tải **Thumbnail `1280×720`** chỉ bằng 1 nút bấm.
4. Tất cả bài test Python (`tests/`) và kiểm tra JS/TS (`npx tsc --noEmit`) đều đạt, kiểm tra trực quan giao diện hoạt động tốt trên màn hình desktop.
