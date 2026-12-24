# Kế hoạch triển khai v16 — Đồng nhất Đa Nhân Vật (Character Bible & Cast Consistency Engine)

## 1. Vấn đề thực tế
Khi người dùng đưa vào kịch bản có **cả nam lẫn nữ hoặc nhiều nhân vật khác nhau** (hoặc ngay cả 1 nhân vật nữ đi qua nhiều cảnh), nhân vật A liên tục bị biến đổi ngoại hình giữa các khung cảnh:
1. **`BouzuuComicShot.tsx` đoán giới tính độc lập từng cảnh bằng regex trên `narration_en + beat.headline`** (bỏ quên `visual_description_vi` và bỏ quên danh tính toàn kịch bản):
   - Cảnh nào không có từ `"Linh"`/`"cô"` trong lời dẫn (ví dụ Cảnh 6 *"Tiếng gõ biến thành tiếng đập dồn dập..."*) sẽ lập tức biến nhân vật nữ thành tóc ngắn (nam).
   - Chỉ hardcode 1 cặp màu `shirt1/shirt2` nên mọi nhân vật (nam, nữ, nhân vật phụ) đều mặc chung màu áo, không phân biệt được nhân vật A, B, C.
   - Cảnh có 2 nhân vật không phân biệt giới tính/tóc/áo riêng của từng người; nhân vật thứ 2 luôn bị ép quay lưng tóc ngắn.
2. **Thiếu `CharacterProfile` (Character Bible) ở cấp độ `Project` và `character_ids` ở cấp độ `Shot` / `LineBeat`:**
   - Đường đi nhanh `script_board()` / `direct_lines()` cho `bouzuu_comic` & `line_art` không tạo hồ sơ nhân vật.
   - Đường AI Image (`llm_director.py`, `pipeline.py`, `visual_engine.py`) chỉ nối chuỗi `project.continuity` tự do vào cuối prompt: Pollinations cắt cụt ở 380 ký tự làm rơi hoàn toàn mô tả nhân vật; Gemini Native Image chưa truyền ảnh tham chiếu (`inlineData`) của nhân vật đã sinh ở cảnh trước; các cảnh solo không lọc đúng nhân vật đang xuất hiện trong cảnh.
3. **`visual_review.py` cảnh báo lặp giả cho `bouzuu_comic`:** Mọi cảnh `1.2..1.8` đều bị gắn nhãn `Lặp mẫu cảnh 'bouzuu_comic' liền kề` giống lỗi cũ của `line_art`.

## 2. Giải pháp triển khai
1. **Mô hình dữ liệu Cast (`backend/models.py` & `renderer/types.ts`):**
   - Thêm `CharacterProfile` (`id`, `name`, `aliases`, `role`, `gender`, `age_group`, `hair_style`, `hair_color`, `shirt_color`, `accent_color`, `accessory`, `outfit_summary`, `visual_anchor_en`, `reference_image_url`).
   - Thêm `Project.characters`, `Shot.character_ids`, `LineBeat.character_ids` và truyền `characters` xuống `DocumentaryCompositionProps`.
2. **Engine khóa danh tính đa nhân vật (`backend/services/character_bible.py`):**
   - Trích xuất nhân vật từ toàn bộ kịch bản (cả tên riêng Tiếng Việt/Tiếng Anh lẫn vai trò như *Mẹ*, *Bố*, *người phụ nữ áo mưa*, *bác sĩ*...) và merge với `characters` do LLM sinh ra (nếu có).
   - Khóa cứng giới tính (`female`/`male`/`neutral`) dựa trên **tổng hợp ngữ cảnh toàn kịch bản** (tên + danh xưng + đại từ liền kề) — tuyệt đối không lật giới tính ở từng cảnh.
   - Cấp phát **palette màu áo, kiểu tóc (8 kiểu nam/nữ), màu tóc và phụ kiện (`glasses`, `raincoat`, `scarf`, `tie`, `hat`, `bicorne`, `earrings`)** riêng biệt không trùng nhau cho từng nhân vật, tôn trọng mô tả trang phục trong kịch bản.
   - Gán `shot.character_ids` và `beat.character_ids` bằng phân tích kết hợp `visual_description_vi` (ưu tiên cao nhất) + `narration` + đại từ liên cảnh (`cô`/`cô ấy` → nhân vật nữ đang hoạt động gần nhất; `anh`/`anh ấy` → nhân vật nam đang hoạt động gần nhất).
   - Tự động sinh `visual_anchor_en` khóa ngoại hình cho AI Image và `build_shot_character_prompt()` đặt khối `[CHARACTER LOCK]` chỉ cho đúng nhân vật xuất hiện trong cảnh.
3. **Đấu nối Pipeline & AI Image (`llm_director.py`, `storyboard_table.py`, `pipeline.py`, `visual_engine.py`, `visual_review.py`):**
   - Luôn chạy `ensure_project_characters()` sau `step1_parse_storyboard` và tự động backfill tương thích ngược cho dự án cũ trong `composition_props` / `step2` / `step3`.
   - Nâng cấp `_try_gemini_native_image()` hỗ trợ truyền `reference_images` (`inlineData`) lấy từ cảnh đầu tiên đã sinh thành công có nhân vật đó để khóa khuôn mặt & trang phục.
   - Nâng cấp `_try_pollinations_flux()` giữ trọn khối mô tả nhân vật (không cắt cụt ở 380 ký tự) và dùng seed ổn định theo dự án/nhân vật.
   - Sửa `visual_review.py` không đánh dấu lặp giả cho `bouzuu_comic`.
4. **Nâng cấp Renderer (`BouzuuComicShot.tsx`, `LineArtShot.tsx`, `LineActor.tsx`, `DocumentaryVideo.tsx`):**
   - `BouzuuComicShot` đọc trực tiếp từ `characters` + `character_ids` (có fallback suy luận toàn phim cho dự án cũ), hỗ trợ 8 kiểu tóc nam/nữ, khác biệt nét mặt/vai nam-nữ, phụ kiện cố định, bố cục 2 nhân vật đối thoại rõ mặt/góc nghiêng với danh tính độc lập, và sửa `detectStoryCue` dùng cả `visual_description_vi`.
   - `LineActor` / `LineArtShot` hỗ trợ phân biệt giới tính & kiểu tóc tinh tế cho nhân vật nam/nữ khi có `CharacterProfile`.
