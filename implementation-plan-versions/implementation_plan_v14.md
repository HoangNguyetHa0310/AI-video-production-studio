# Kế hoạch triển khai v14 — Phong cách Hoạt hình Kể chuyện 2D Comic (`Bouzuu Style`) & Tạo ảnh Miễn phí

## 1. Mục tiêu
Giải phẫu từ video mẫu `video-template/YTSave.to_YouTube_Media_I_8hya1QQlw_...mp4` (Bouzuu Gấu Review):
- **Nhân vật:** Hoạt hình 2D đầu tròn trắng, viền mực đen dày (`bold black ink outlines`), trang phục màu phẳng tối giản, biểu cảm khuôn mặt rõ nét.
- **Bối cảnh:** Tranh vẽ tay 2D chi tiết, tông màu tối trầm (`desaturated dark teal-grey / warm dark`), tối 4 góc (`moody vignette`).
- **Nhịp cắt & Không lặp cảnh:** Mỗi cảnh/sub-shot được sinh **1 bức tranh 2D comic riêng biệt** khớp nội dung lời thoại, thay đổi góc máy liên tục (wide → medium → close-up).
- **Phụ đề:** Hộp chữ nền trắng chữ đen sắc nét ở mép dưới.

## 2. Phạm vi thay đổi
1. **`backend/services/visual_engine.py` & `backend/models.py`:**
   - Thêm nguồn sinh ảnh miễn phí `pollinations` (Pollinations.ai Flux) với retry, kiểm tra MIME/kích thước ảnh hợp lệ và fallback an toàn.
   - Hỗ trợ `visual_provider="pollinations"` (và `visual_style="bouzuu_comic_2d"`).
2. **`backend/services/style_extractor.py` & `backend/services/pipeline.py`:**
   - Thêm Style Preset dựng sẵn `bouzuu_comic_2d` với Style Bible khóa nét vẽ 2D comic viền đen dày & nền xám xanh trầm.
   - Đấu nối `visual_provider="pollinations"` để tự động sinh ảnh 2D cho từng cảnh (và sub-shot) không cần API key trả phí.
3. **`renderer/components/CaptionsOverlay.tsx`:**
   - Hỗ trợ kiểu phụ đề hộp trắng chữ đen sắc nét khi `bg_color` / style thuộc `bouzuu_comic_2d`.
4. **`frontend/index.html` & `frontend/app.js`:**
   - Thêm thẻ chọn **Hoạt hình 2D Comic (Miễn phí · Kiểu Bouzuu)** ngay trong mục **Chế độ tạo hình**, tự động chọn `pollinations` + `bouzuu_comic_2d`.
