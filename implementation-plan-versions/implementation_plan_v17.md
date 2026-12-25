# Kế hoạch triển khai v17 — Kiến trúc Đa Phong Cách (`StyleDNA`), Engine Bối Cảnh Tổng Quát 2.5D & Cổng AI Art Director Pre-Render QA

## 1. Mục tiêu cốt lõi
Giải quyết triệt để 2 nút thắt lớn của dự án:
1. **Chấm dứt vòng lặp thủ công "Xuất cả MP4 → Người dùng xem bắt lỗi → Sửa code → Xuất lại":**
   - Đưa khâu chụp khung hình thật (`remotion still` tốc độ cao dùng bundle cache) và **AI Art Director Pre-Render QA + Auto-Heal** lên **TRƯỚC khi xuất MP4** (ngay cuối Bước 2).
   - Hiển thị **Lưới Storyboard Xem Nhanh** toàn bộ các cảnh ngay trên Web Studio sau vài giây để xem/duyệt tức thì.
2. **Chấm dứt việc chỉ tối ưu cứng cho 1 phong cách / 1 kịch bản:**
   - Nâng cấp giải phẫu `video-template/` thành **`StyleDNA`** phân loại chính xác 4 họ phong cách (`comic_rig_2d`, `cinematic_2d`, `minimal_explainer`, `data_motion`) kèm thông số nét vẽ, tỉ lệ nhân vật, kiểu phụ đề, bảng màu và khung hình tham chiếu.
   - Mở rộng engine dựng cảnh sang **Kiến trúc Lai 2.5D Đa Chủ Đề (16 bối cảnh sân khấu tham số hóa + lớp ảnh nền 2.5D + Parametric Character Rig 12 tư thế cơ học + Luật VFX hữu hạn theo mốc thoại)** để mọi chủ đề kịch bản (kinh dị, y tế, trinh thám, công sở, lịch sử, đại dương, đời thường...) và mọi Style học từ `video-template/` đều vận hành mượt mà.

---

## 2. Thiết kế kỹ thuật cả 3 giai đoạn

### Giai đoạn 2 (Tầng nền dữ liệu): Deep Style Extractor (`StyleDNA`)
- **`backend/models.py` & `renderer/types.ts`:**
  - Thêm `StyleDNA` vào `StylePreset.style_dna` (tương thích ngược 100% với preset JSON cũ):
    - `engine_family`: `"comic_rig_2d" | "cinematic_2d" | "minimal_explainer" | "data_motion"`
    - `recommended_provider`: `"bouzuu_comic" | "line_art" | "auto"`
    - `visual_style_key`: khóa Style Bible tương ứng
    - `caption_style`: `"white_box" | "dark_glass" | "karaoke_pill" | "minimal_clean"`
    - `character_head_scale`, `stroke_width`, `face_fill`, `ink_color`, `vignette_strength`, `motion_intensity`, `atmosphere_palette`, `reference_frames`, `vision_summary_vi`.
- **`backend/services/reference_features.py` & `backend/services/style_extractor.py`:**
  - Bổ sung đo lường OpenCV chuyên sâu: mật độ viền mực đen (`ink_edges`), tỉ lệ mảng màu phẳng hoạt hình (`flat_regions`), tỉ lệ hộp phụ đề trắng ở vùng đáy (`bottom_white_box`), nền tối thuần tối giản (`dark_minimal`), kết hợp `hud`/`multiple`/`light` sẵn có.
  - Trích xuất 3 khung hình mẫu giàu chi tiết nhất (bỏ qua khung đen đầu/cuối) lưu vào `style_presets/<id>_ref_<k>.jpg`.
  - Hỗ trợ tinh chỉnh bằng Gemini Vision (`gemini-3-flash-preview`) khi có `GEMINI_API_KEY`, và đảm bảo bộ phân loại OpenCV offline nhận diện chuẩn xác cả `BOUZUU-Gấu-Review.mp4` (`comic_rig_2d` + `white_box`) lẫn `video-mau1.mp4` (`data_motion`).

### Giai đoạn 3: Engine Bối Cảnh Tổng Quát 2.5D + Parametric Character Rig
- **`renderer/components/ParametricBackdrop2D.tsx`:**
  - Hỗ trợ **Hybrid 2.5D Image Layer** (khi cảnh có ảnh nền `asset_rel_path` từ MFLUX/Gemini/Upload thì áp parallax + color-grading/vignette theo `StyleDNA` rồi đặt Rig nhân vật lên trên).
  - Xây dựng **16 Môi trường Sân khấu 2D Tham số hóa** tự động nhận bảng màu & độ dày nét mực từ `StyleDNA`, phủ trọn các nhóm chủ đề:
    - Trong nhà / Tâm lý / Kinh dị: `rain_room`, `door_knock`, `peephole`, `closet_ajar`, `hand_shoulder`, `hallway`, `living_room`.
    - Y khoa / Khoa học / Công sở / Giáo dục: `hospital` (giường bệnh, màn hình ECG nhịp tim, giá truyền dịch), `laboratory` (bàn thí nghiệm, ống nghiệm, màn hình dữ liệu), `office` (bàn họp, màn hình biểu đồ, cửa kính đô thị), `classroom` (bảng lớn, kệ sách).
    - Trinh thám / Đời sống / Ngoài trời / Lịch sử: `police_board` (bảng manh mối nối chỉ đỏ, đèn thẩm vấn), `cafe_diner` (bàn đôi, tách cà phê nóng, cửa sổ phố đêm), `street_night`, `ocean_deck`, `snow_mountain`, `forest_mist`, `strategy_map`.
- **`renderer/components/BouzuuComicShot.tsx` & `renderer/components/CaptionsOverlay.tsx`:**
  - Biến `BouzuuActor` thành **Parametric Character Rig** điều khiển bởi `StyleDNA` (`stroke_width`, `character_head_scale`, `face_fill`, `ink_color`) + `CharacterProfile`, mở rộng lên **12 tư thế cơ học tổng quát** (`stand`, `walk`, `run`, `sit_desk`, `lie_bed`, `phone_ear`, `phone_hand`, `hold_document`, `point_explain`, `cover_mouth`, `look_back`, `wave`).
  - Mọi hiệu ứng điểm nhấn (gõ cửa, chớp sét, sóng ECG, đèn nháy) tuân thủ **Luật VFX hữu hạn (`Finite Event Cues`)** tính theo thời lượng cảnh hoặc `event_times`, không lặp `sin` vô tận.
  - `CaptionsOverlay.tsx` hỗ trợ đủ 4 kiểu phụ đề từ `StyleDNA.caption_style`.

### Giai đoạn 1: Cổng AI Art Director Pre-Render QA & Auto-Heal + Lưới Storyboard Xem Nhanh
- **`backend/services/prerender_qa.py`:**
  - Cache bundle Remotion cục bộ (`.cache/remotion-preview-bundle`) theo mtime của `renderer/` giúp chụp `remotion still` cho mỗi cảnh chỉ tốn ~0.2s (không copy lại `projects/` 200MB mỗi lần).
  - Tự động chụp ảnh xem trước cho toàn bộ các cảnh ngay cuối `step2_generate_assets`, tạo `prerender_storyboard_sheet.jpg`.
  - **Kiểm tra Tự động 2 tầng + Auto-Heal trước khi xuất MP4:**
    1. *Tầng 1 (Offline Pixel & Layout Audit):* Phát hiện khung rỗng/đen, mật độ chi tiết bất thường, thiếu tương phản vùng nhân vật, hoặc headline quá dài gây tràn hộp.
    2. *Tầng 2 (Optional Vision Art Director với `gemini-3-flash-preview`):* Đối chiếu bảng Storyboard Still với kịch bản + `CharacterProfile` + ảnh mẫu `StylePreset`.
    3. *Auto-Heal (tối đa 1 vòng tự sửa không làm phiền người dùng):* Tự động rút gọn headline tràn, chuyển cảnh bị che khuất về bố cục rõ nhân vật (`safe_stage_override`), hoặc regenerate ảnh AI bị lỗi với `FIX REQUIRED` prompt, rồi chụp lại still xác nhận đạt.
- **API & Web Studio UI (`backend/main.py`, `frontend/index.html`, `frontend/app.js`, `frontend/styles.css`):**
  - Thêm `POST /api/projects/{id}/prerender-qa` và nút **"Kiểm tra nhanh Storyboard"**.
  - Hiển thị **Dải Storyboard Xem Nhanh** (click vào ô nào nhảy thẳng tới cảnh đó / mở Live Draft Player) và đồng bộ tự động `StyleDNA` khi người dùng chọn bất kỳ Style tự học nào trong Kho Style.
