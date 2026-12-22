# V7 · Đạo diễn cục bộ bằng Ollama

Mục tiêu là tạo được video trên Mac khi không có khóa Claude. Dự án USS ngày 22/12/2026 mất 16 phút 37 giây ở bước kịch bản. Sáu cảnh minh họa sau đó vẫn gọi Claude để viết SVG. Cần thay cả hai đường này.

1. Tách dịch vụ ngôn ngữ khỏi đạo diễn. Dùng Ollama `qwen3:4b` mặc định, tắt suy luận dài trong từng yêu cầu, giới hạn thời gian, chỉ gửi một tác vụ tại một thời điểm. Chỉ dùng NHUBCODE khi cấu hình chọn rõ.
2. Python đọc bảng sáu cột để giữ mã, thứ tự, thời gian, lời và chỉ dẫn. Qwen bổ sung phần còn thiếu theo cấu trúc JSON. Kiểm tra cả ý tưởng, kịch bản, rút gọn lời và sinh SVG. Tách các dịch vụ ảnh, TTS và Vision khỏi lựa chọn mô hình ngôn ngữ.
3. Hiển thị mô hình, tình trạng kết nối và dữ liệu đang nhận ở Studio. Khi Ollama dừng, báo lỗi có cách khôi phục, không gửi dữ liệu sang dịch vụ khác.
4. Nghiệm thu bằng kiểm thử ngoại tuyến, chạy mẫu USS tám cảnh cục bộ và kiểm tra phim ngắn có giọng và ảnh. Ghi rõ phần mô phỏng, kết quả đo và giới hạn trong STATE. Không sửa dự án người dùng đã xuất.
