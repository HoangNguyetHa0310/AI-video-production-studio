# V8 · Tránh khởi động trùng Studio

Trước khi biên dịch giao diện hoặc khởi động Uvicorn, kiểm tra địa chỉ mà `./start.sh` sẽ dùng. Khi cổng có Studio đang phục vụ, in đường dẫn và thoát thành công. Nếu ứng dụng khác chiếm cổng, báo lỗi rõ ràng. Không dừng tiến trình cũ hoặc tự chạy thêm máy chủ trên cổng khác.

Kiểm tra cổng trống, Studio đang chạy và dịch vụ khác bằng cổng thử riêng. Kiểm tra trực tiếp lần chạy lặp trên cổng 8000 khi dự án đang xử lý. Giữ nguyên vùng dữ liệu của người dùng.
