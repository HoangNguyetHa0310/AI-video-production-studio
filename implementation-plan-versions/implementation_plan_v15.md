# Kế hoạch triển khai v15 — Engine Hoạt hình 2D Comic Bouzuu bằng Remotion (`BouzuuComicShot.tsx`)

## 1. Bối cảnh & Vấn đề
- Ở v14, việc dùng nguồn `pollinations` (Pollinations.ai Flux miễn phí) cho phong cách `bouzuu_comic_2d` tạo ra ảnh hỗn tạp (ảnh chụp thật, 3D anime, tranh đen trắng, ô tô hiện đại) và dính watermark `pollinations.ai`.
- Video mẫu `video-template/YTSave.to_YouTube_Media_I_8hya1QQlw_...BOUZUU-Gấu-Review_003_480p.mp4` thực chất là hoạt hình 2D phẳng (nhân vật đầu tròn trắng viền mực đen dày, thân trụ màu trầm, tay nét đen, đặt trên bối cảnh vẽ 2D tông xám lạnh + phụ đề hộp trắng chữ đen).

## 2. Giải pháp (Phương án 1 — 0 USD, đồng nhất 100%, không watermark)
1. **Engine Remotion `renderer/components/BouzuuComicShot.tsx`:**
   - Nhân vật đầu tròn Bouzuu vẽ Vector 2D có chuyển động (đầu tròn trắng đổ bóng xám, viền đen dày, tóc/mũ theo ngữ cảnh, mắt/lông mày/mũi chữ L/miệng biểu cảm, thân trụ màu trầm, tay nét đen cử động).
   - Hỗ trợ đầy đủ 7 bố cục kể chuyện từ `LineBeat` (`minimal_stage`, `dialogue` 2 nhân vật kiểu Bouzuu, `title_card`, `stat_callout`, `comparison`, `timeline`, `icon_strip`) và các bối cảnh 2D tông xám trầm (`room`, `snow`, `map`, `city`, `sea`, `forest`, `peak`, `plain`).
2. **Phụ đề kiểu Bouzuu trong `renderer/components/CaptionsOverlay.tsx`:**
   - Tự động chuyển sang hộp chữ nền trắng, chữ đen sắc nét khi `shot.scene_template === 'bouzuu_comic'`.
3. **Đấu nối Backend & Frontend:**
   - Thêm `visual_provider = "bouzuu_comic"` và `scene_template = "bouzuu_comic"` vào `backend/models.py`, `renderer/types.ts`, `backend/services/pipeline.py`, `backend/services/visual_engine.py`.
   - Đặt **Hoạt hình 2D Comic (Kiểu Bouzuu · 0 USD)** (`bouzuu_comic`) làm thẻ mặc định khuyên dùng trên Web Studio (`frontend/index.html`, `frontend/app.js`), thay thế `pollinations` khỏi luồng mặc định.
