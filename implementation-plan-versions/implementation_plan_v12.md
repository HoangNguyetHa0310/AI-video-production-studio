# Kế hoạch triển khai v12 — Khớp kịch bản, lời thoại & phong cách Minimalist Stickman (`video-mau2.mp4`)

## 1. Bối cảnh & Mục tiêu
Đối chiếu trực tiếp video mẫu `video-template/video-mau2.mp4` với video kết quả `video-result/video_9x16.mp4` (dự án `20261223-100351-0dd63c` — *Napoleon tiến đánh nước Nga 1812*) cho thấy 3 lỗi cốt lõi:
1. **Thoại 1 kiểu, kịch bản 1 kiểu:** Bộ đọc kịch bản chỉ nhận bảng 6 cột, nên khi người dùng dán kịch bản phân cảnh dạng văn xuôi (`Cảnh 1: ...`, `Hình ảnh: ...`, `Lời dẫn: ...`, `Chữ trên màn hình: ...`), toàn bộ metadata, tên cảnh, mốc thời gian và mô tả hình ảnh bị đọc thành lời thoại TTS.
2. **Hình ảnh không ăn khớp lời thoại:** `line_story.py` ép mọi câu vào 7 bối cảnh cứng (`city`, `room`, `sea`...) và icon Lucide rời rạc, khiến kịch bản lịch sử Napoleon hiện toàn chung cư hiện đại, phòng làm việc, đồng hồ, trái tim.
3. **Chưa đạt phong cách `video-mau2.mp4`:** Thiếu nền đen tối giản + spotlight, thiếu Headline/Typography lớn có gạch chân đỏ, thiếu bố cục kể chuyện (số liệu nổi bật, so sánh cột/thanh, bong bóng thoại, lưới icon có nhãn, trục thời gian) và thiếu biểu cảm nhân vật stickman.

## 2. Phạm vi thay đổi

### Giai đoạn 1 — Bộ phân tích kịch bản văn xuôi (`backend/services/line_story.py`)
- Nhận diện cấu trúc phân cảnh văn xuôi (`Cảnh N:`, `Scene N:`, `Phần N:`) với các trường `Hình ảnh:`, `Lời dẫn:` / `Lời bình:` / `Narration:`, `Chữ trên màn hình:` / `On-screen text:`, `Âm thanh:` / `SFX:`.
- Lọc bỏ hoàn toàn phần mở đầu metadata (tiêu đề file, ngày đăng `@...`, ghi chú thời lượng, tên cảnh, mốc `(0:00 – 0:30)`) khỏi lời thoại TTS.
- Chỉ đưa nội dung `Lời dẫn` vào `narration_en`/`narration_vi`; giữ nguyên `Hình ảnh` vào `visual_description_vi` và `Chữ trên màn hình` vào `headline`/beat đầu cảnh.

### Giai đoạn 2 — Mở rộng `LineBeat` & Đạo diễn nhịp hình ảnh (`backend/models.py`, `backend/services/line_story.py`, `renderer/types.ts`)
- Bổ sung vào `LineBeat`:
  - `layout`: `"minimal_stage" | "title_card" | "stat_callout" | "comparison" | "dialogue" | "icon_strip" | "timeline"`
  - `headline`: Tiêu đề/từ khóa nhấn mạnh phía trên màn hình (tối đa ~6–8 từ)
  - `accent_word`: Cụm từ được gạch chân đỏ hoặc tô đỏ nổi bật
  - `stat_value`, `stat_label`: Giá trị số nổi bật (ví dụ `600,000`, `6 / 10`, `60%`) và nhãn ngắn
  - `speech_text`: Nội dung bong bóng thoại (nếu `layout == "dialogue"`)
  - `emotion`: `"neutral" | "curious" | "worried" | "happy" | "determined"`
  - `items`: Danh sách nhãn ngắn (2–3 mục cho `comparison`, `icon_strip`, `timeline`)
  - Mở rộng `world`: thêm `"minimal"` (nền đen sạch + spotlight, là mặc định mới thay cho `peak`/`city`), `"snow"` (tuyết rơi/chiến trường mùa đông), `"map"` (bản đồ tối giản có đường tiến quân/mũi tên đỏ).
- Khi câu không khớp bối cảnh vật lý cụ thể, giữ `world="minimal"` thay vì ép sang `city`/`room`/`sea`.

### Giai đoạn 3 — Nâng cấp Engine dựng hình (`renderer/components/LineArtShot.tsx`, `LineActor.tsx`, `LineWorld.tsx`)
- Nền đen sâu (`#050505`) + spotlight/ngôi sao lấp lánh kiểu `video-mau2.mp4`.
- Bổ sung biểu cảm khuôn mặt cho `Actor` trong `LineActor.tsx` (mắt bình thường, ngại ngùng đỏ má `worried`, vui `happy`, tò mò `curious`, quyết tâm `determined`).
- Render đầy đủ 7 layout kể chuyện (`title_card`, `stat_callout`, `comparison`, `dialogue`, `icon_strip`, `timeline`, `minimal_stage`) tương thích cả `9:16` và `16:9`, không tràn mép, không đè phụ đề.

### Giai đoạn 4 — Kiểm chứng
- Unit tests cho parser kịch bản văn xuôi (Napoleon + kịch bản tâm lý học + bảng 6 cột cũ không hồi quy).
- `npx tsc --noEmit`, `npm run test:renderer`, `.venv/bin/python -m unittest discover -s tests`.
- Chạy dựng thử kịch bản Napoleon 1812 (ít nhất 2–3 cảnh đầu hoặc bản ngắn) và trích khung hình kiểm tra trực quan.
