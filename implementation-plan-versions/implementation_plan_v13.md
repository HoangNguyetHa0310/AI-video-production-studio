# Kế hoạch triển khai v13 — Đạo diễn Gemini Online (Model Lock), Sửa 5 lỗi `video_16x9.mp4` & UI Chế độ tạo hình

## 1. Mục tiêu
1. **Chuyển sang AI Online miễn phí chất lượng cao nhất (`LLM_PROVIDER=gemini`):**
   - Hỗ trợ gọi Google AI Studio Interactions API (`/v1beta/interactions`, mặc định `gemini-4-hydrogen`) và `generateContent` API.
   - **Khóa 1 Model duy nhất cho cả video (Video-Level Model Lock):** Gom toàn bộ beat vào 1–2 lượt gọi lớn để đồng nhất 100% văn phong/style từ đầu đến cuối; tự retry giãn cách (`3s → 8s → 15s`) khi gặp `503/429`; tuyệt đối không trộn 2 model trong cùng 1 video.
   - Giữ tùy chọn `ollama` dự phòng (gợi ý `qwen3:8b` thay cho `qwen3:4b`), không bắt buộc cài đặt khi chạy online.
2. **Sửa triệt để 5 lỗi bóc tách từ `video_16x9.mp4`:**
   - Cấm `subject="sun"` vẽ quả bóng đỏ đè chữ/số liệu; chỉ kích hoạt `sun` khi lời thoại thực sự nói về mặt trời/bình minh.
   - Phân biệt rạch ròi **Mốc ngày tháng** (`Tháng 12 năm 1812`, `Ngày 24 tháng 6`, `Ngày 7 tháng 9` → layout `timeline`) với **Số liệu/Tỷ lệ** (`600,000`, `6/10`, `60%` → layout `stat_callout`).
   - Đa dạng hóa `StatCallout`: chỉ vẽ hàng 10 người cho tỷ lệ `X/10` hoặc `%`; con số lớn hiển thị thẻ số liệu nổi bật + thanh nhấn.
   - Chống lặp bố cục liên tiếp giữa 2 beat kề nhau; khóa ngôn ngữ tiêu đề đúng ngôn ngữ kịch bản.
   - Tự chuyển các cảnh `motion_graphic` thiếu dữ liệu (khung trống) sang `line_art`.
3. **Thiết kế lại & CSS mục "Chế độ tạo hình":**
   - Thay dropdown `<select>` 8 dòng rối mắt bằng 3 thẻ chọn trực quan (Radio Cards) có badge (`Khuyên dùng`, `Miễn phí`, `Có thể tính phí`) và mô tả rõ ràng; đưa tùy chọn kỹ thuật lẻ vào mục nâng cao thu gọn.
   - Tùy biến CSS cho toàn bộ `<select>` trong Studio để đồng bộ Dark UI.
