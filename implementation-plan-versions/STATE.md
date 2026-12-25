# Project State & Evolution Log (`STATE.md`)

> **Tài liệu bàn giao & lưu vết cho mọi Agent trên mọi máy.**  
> Mọi agent mới khi vào dự án phải đọc tệp này đầu tiên để hiểu **Kim chỉ nam**, **Trạng thái hiện tại**, và **Những sai lầm quá khứ không được lặp lại**, sau đó cập nhật lại tệp này sau mỗi phiên bản triển khai mới.

---

## 1. Kim chỉ nam của dự án (North Star)
> **Đưa vào 1 kịch bản (hoặc ý tưởng) + 1 phong cách video mẫu (`video-template/`) → hệ thống tự động tạo ra 1 video AI hoàn chỉnh đúng phong cách mẫu đó, đủ hấp dẫn để đăng YouTube/Shorts.**

Tiêu chí chất lượng bắt buộc:
- **Tắt tiếng vẫn hiểu câu chuyện:** Hình ảnh/dữ liệu chuyển biến liên tục theo từng ý trong lời bình (không kéo dài 1 hình tĩnh quá 8 giây).
- **Đồng bộ 100% theo Style Preset đã khóa:** Màu sắc, font chữ, bố cục, loại engine dựng hình và nhịp cắt khớp video mẫu từ video #1 đến video #100.
- **Sửa nhanh dưới 20 phút:** Xem trước được trên Web Studio, bấm tạo lại lẻ từng cảnh, xuất kèm Thumbnail `1280×720`, `.srt` và SEO YouTube.

---

## 2. Lịch sử phiên bản & Trạng thái triển khai

| Phiên bản | Kế hoạch | Trạng thái | Commit | Nội dung đã hoàn thành |
|---|---|---|---|---|
| **v1** | [implementation_plan_v1.md](./implementation_plan_v1.md) | **Đã triển khai** | `e3e5930` | Bỏ giới hạn cố định 8 cảnh; thêm `SubShot` căn theo `word_timestamps`; tạo `style_extractor.py` (giải phẫu video trong `video-template/` thành `StylePreset`); thêm `ExplainerCardShot.tsx`; nâng chuẩn âm thanh lên `-14 LUFS` + hỗ trợ `music_library/`; tạo `thumbnail_engine.py` (`1280×720`); thêm cổng kiểm duyệt nhịp & lặp cảnh trong `visual_review.py`. |
| **v2** | [implementation_plan_v2.md](./implementation_plan_v2.md) | **Đã triển khai & đã render demo** | `9ea4c7c` | Xây dựng engine dữ liệu động `StarTrailRace.tsx` (dựng theo phong cách `video-mau1.mp4`: nền sao parallax, vệt sao băng đua tốc độ, HUD ngày tháng + `NO.1` + số lần đổi ngôi, shockwave vượt ngôi, mini-chart `NVIDIA -17%`, cảnh báo đỏ); thêm `DataRaceSpec` & preset `star_trail_race`; thêm `render_self_qa()` tự trích khung hình kiểm tra khung đen/đứng hình. Đã render thực tế 1080p (`output/star_trail_race_demo_16x9.mp4`, Self-QA đạt). |
| **v3** | [implementation_plan_v3.md](./implementation_plan_v3.md) | **Đã triển khai (chờ nghiệm thu UI live)** | `11ab380` | Đại tu toàn bộ `frontend/` sang giao diện **Dark Studio 3 khung** (cảm hứng OpenCut/Linear): cột trái hiện `video-template/` có nút 1-click *Giải phẫu Style*, thẻ chọn `Style Preset`, chọn thời lượng `1p/2p/3p/5p/10p`, thanh tiến trình 5 chặng, **Timeline trực quan** nhảy nhanh tới từng cảnh, tab *Xuất bản YouTube* (Thumbnail + SEO) và tab *Kiểm duyệt & QA*. Đấu nối `style_preset_id` & `target_duration_sec` từ UI xuống `llm_director.py`. |
| **v4** | [implementation_plan_v4.md](./implementation_plan_v4.md) | **Đã triển khai & kiểm chứng live Vision QA + Openverse** | `1536ff5` | Nâng cấp `visual_engine.py` sang **Gemini Native Image** (`gemini-3.1-flash-image` / `gemini-3-pro-image` / `gemini-2.5-flash-image`) + **OpenAI Images** (`gpt-image-1` / `gpt-image-1-mini`) kèm Circuit-Breaker khi 429 quota và tự chọn nguồn thông minh; đấu nối sinh/hiển thị ảnh riêng cho từng `SubShot` trong `pipeline.py` & `Cinematic2DShot.tsx`; thêm 3 local skills (`cinematic-video-director`, `motion-design-principles`, `remotion-best-practices`) + Narrator Persona trong `llm_director.py`; xây dựng `beat_analyzer.py` (Beat-Sync snap nhịp nhạc) & `openverse_client.py` (tìm/nhập nhạc CC0/CC-BY kèm `credits.txt`); nâng cấp **Vision Self-QA** (`gemini-3-flash-preview` chấm Contact Sheet 3×2) và nút **Xem 1 Frame (`remotion still`)**. |
| **v5** | [implementation_plan_v5.md](./implementation_plan_v5.md) | **Đã triển khai (chờ user cài optional `mflux`/`vieneu`)** | `v5` | Tích hợp `mflux` (FLUX.1-schnell 4-bit MLX local) vào `visual_engine.py`; thêm **chọn ngôn ngữ video linh hoạt** (`vi`/`en`, mở rộng dễ dàng) từ UI xuống `llm_director.py`, `pipeline.py`, `voice_engine.py` và SRT/captions; thêm tùy chọn **30s (Test)** trên UI (`2–4` cảnh); tích hợp provider **`VieNeu-TTS`** local 48kHz (`vieneu:default`, không lỗi `1006`) + tuần tự hóa/retry 3 lần `edge-tts`; khóa 100% preset `star_trail_race` không chèn SVG rời rạc; nâng cấp `StarTrailRace.tsx` với **fractional ranking interpolation**, **đường cong Bezier vượt ngôi**, **Intro/Outro hội tụ `?`**, **camera zoom động** và **avoid label overlap**; thêm nút **`↻ Thử lại`** và toast báo lỗi trên UI; tắt cảnh báo sai `NO.1 LEADER`. |
| **v5.1** | Hotfix đồng bộ & độ mượt `StarTrailRace` | **Đã triển khai & kiểm chứng render 1080p** | `0759b31` | Fix dứt điểm 2 cảnh báo giả trong `visual_review.py` (chuẩn hóa số bỏ số 0 đầu `03`=`3` và bổ sung từ HUD/câu hỏi tiếng Việt); căn `keyframes` của `StarTrailRace` bám theo `word_timestamps` thực tế trong `pipeline.py`; đại tu độ mượt `StarTrailRace.tsx` & `StarTrailBackdrop3D.tsx` (gỡ vòng 3D torus thô & lưới sàn 3D, đổi sao vuông sang sao tròn mịn, thay thứ hạng nguyên bằng soft-rank sigmoid liên tục, thêm bộ đếm ngày liên tục `DD.MM.YYYY`, camera zoom có easing mượt và nới khoảng cách chống chồng chữ). Đã render kiểm chứng `output/star_trail_race_v6_check.mp4`. |
| **v5.2** | Tối ưu UI Neutral Dark, Upload mẫu, Xóa dự án & Fix `9:16` | **Đã triển khai** | `f2d9f43` | Nâng cấp giao diện sang hệ màu **Neutral Dark (Linear/Geist/OpenCut + Radix)**, sửa lỗi nút `Cài đặt API` đè lên danh sách dự án bằng cuộn độc lập trong sidebar; thêm API `POST /api/templates/upload` & nút **Tải lên** ngay mục *Video mẫu*; thêm API `DELETE /api/projects/{id}` & nút xóa từng dự án; sửa lỗi bấm **Xuất 9:16** vẫn giữ khung ngang `16:9` (lưu `proj.aspect_ratio` ở backend + chuyển `state.previewRatio` và khung phát dọc `.is-vertical` ở frontend). |
| **v6** | [Kế hoạch và khảo sát](./implementation_plan_v6.md) | **Đã triển khai phần chính, còn kiểm chứng thực tế** | `9d89ee8` | Đồng bộ giọng, mốc đua và SFX. Giữ cảnh con, nhận diện mẫu, sửa lời theo ngôn ngữ, duyệt trực tiếp và quét toàn phim. |
| **v7** | [Đạo diễn cục bộ](./implementation_plan_v7.md) | **Đã triển khai và thử trên Mac** | `6785497` | Mặc định Ollama Qwen3 4B cho kịch bản, rút gọn lời và SVG. NHUBCODE chỉ hoạt động khi chọn rõ. Tách bảng sáu cột theo nhóm bốn cảnh và báo tiến độ khi nhận dữ liệu. |
| **v8** | [Tránh khởi động trùng](./implementation_plan_v8.md) | **Đã kiểm tra trên Mac** | `89e2afe` | Kiểm tra cổng trước khi chạy Uvicorn. Khi Studio đang chạy, in đường dẫn rồi thoát thành công. Với dịch vụ khác, báo cổng bận và giữ nguyên tiến trình cũ. |
| **v9** | [Duyệt và chỉnh video trong Studio](./implementation_plan_v9.md) | **Đã kiểm tra trên Chrome** | `0938f98` | Tích hợp SweetAlert2, Toastify JS và Inter cục bộ. Danh sách cảnh, tua MP4 và bản nháp, tìm dự án, thanh bên thu gọn, nhóm lệnh xuất và bố cục di động. |
| **v10** | [Kho tư liệu và căn nhịp lời đọc](./implementation_plan_v10.md) | **Đã triển khai phần dùng chung, còn nghiệm thu** | `fe7211f` | Dùng lại ảnh cục bộ, Openverse tùy chọn, thay ảnh con, kiểm tra trước khi xuất và đánh dấu chuyển cảnh theo cụm lời. |
| **v11** | [Từ kịch bản đến MP4](./implementation_plan_v11.md) | **Đã xuất và xem khung hình trên Mac** | `d535899` | Kịch bản và hoạt hình nét vẽ là mặc định. Tự chọn tiếng Việt hoặc Anh, dựng hình theo nhịp lời và xuất MP4. Kho ảnh chỉ là tùy chọn. |
| **v12** | [Khớp kịch bản, lời thoại & phong cách video-mau2](./implementation_plan_v12.md) | **Đã triển khai & kiểm thử tự động** | `3155274` | Nâng cấp `line_story.py` tách sạch kịch bản văn xuôi (`Cảnh N:`, `Hình ảnh:`, `Lời dẫn:`, `Chữ trên màn hình:`), loại bỏ metadata khỏi lời đọc TTS; mở rộng `LineBeat` & `LineArtShot.tsx` sang 7 bố cục kể chuyện phong cách `video-mau2.mp4` (`title_card`, `stat_callout`, `comparison`, `dialogue`, `icon_strip`, `timeline`, `minimal_stage`), nền đen tối giản/tuyết/bản đồ và biểu cảm nhân vật Stickman. |
| **v13** | [Gemini Online Model Lock, Sửa 5 lỗi video_16x9 & UI Chế độ tạo hình](./implementation_plan_v13.md) | **Đã triển khai & kiểm thử tự động** | `848fe33` | Thêm `LLM_PROVIDER=gemini` (hỗ trợ `/v1beta/interactions` với `gemini-4-hydrogen`, khóa 1 model/video, gom batch 40 beat, retry `3s→8s→15s`); sửa 5 lỗi từ `video_16x9.mp4` (cấm `subject="sun"` đè chữ, tách mốc ngày tháng sang `timeline`, không lặp hàng 10 người cho số lớn, khóa ngôn ngữ tiêu đề, tự chuyển `motion_graphic` trống sang `line_art`); thiết kế lại mục *Chế độ tạo hình* thành 3 thẻ chọn trực quan có CSS đồng bộ Dark Studio. |
| **v14** | [Hoạt hình 2D Comic Bouzuu & Pollinations Flux miễn phí](./implementation_plan_v14.md) | **Đã triển khai & kiểm chứng sinh ảnh thật** | `v14` | Tích hợp nguồn sinh ảnh miễn phí không cần thẻ `pollinations` (Pollinations.ai Flux) vào `visual_engine.py` và `models.py`; thêm Style Bible `bouzuu_comic_2d` (nhân vật đầu tròn viền đen dày, bối cảnh 2D tối trầm kiểu Bouzuu Gấu Review); đặt thẻ **Hoạt hình 2D Comic (Kiểu Bouzuu)** làm lựa chọn khuyên dùng mặc định trên Web Studio. |
| **v15** | [Engine Hoạt hình 2D Comic Bouzuu bằng Remotion](./implementation_plan_v15.md) | **Đã triển khai & kiểm thử tự động** | `v15` | Xây dựng `renderer/components/BouzuuComicShot.tsx` (nhân vật đầu tròn trắng viền đen dày, thân trụ màu trầm, tay nét đen cử động, mũ theo ngữ cảnh, bối cảnh 2D tông xám trầm) + phụ đề hộp trắng chữ đen kiểu Bouzuu trong `CaptionsOverlay.tsx`; thêm `visual_provider="bouzuu_comic"` (0 USD, không watermark, đồng nhất 100%) làm mặc định thay `pollinations`. |
| **v16** | [Đồng nhất Đa Nhân Vật (Character Bible & Cast Engine)](./implementation_plan_v16.md) | **Đã triển khai & kiểm chứng render still** | `338ffbb` | Thêm `CharacterProfile` cấp dự án (`Project.characters`, `Shot.character_ids`, `LineBeat.character_ids`) và `backend/services/character_bible.py` trích xuất + khóa cứng ngoại hình từng nhân vật nam/nữ (giới tính, 9 kiểu tóc, màu tóc, màu áo không trùng, phụ kiện, `visual_anchor_en`), gán nhân vật liên cảnh bằng `visual_description_vi` + đại từ; nâng cấp `BouzuuComicShot.tsx` & `LineArtShot.tsx`/`LineActor.tsx` đọc cast cố định và vẽ rõ 2 nhân vật nam/nữ; nâng cấp `visual_engine.py` & `pipeline.py` tiêm `CHARACTER LOCK` đúng nhân vật theo cảnh, truyền `reference_images` (`inlineData`) cho Gemini Native Image, chống cắt cụt prompt/khóa seed cho Pollinations Flux; sửa cảnh báo lặp giả `bouzuu_comic` trong `visual_review.py`. Hotfix v16.1: tiết chế hiệu ứng gõ cửa `door_knock` về đúng 3 nhịp chậm rãi mượt mà và vẽ lại nhân vật mặc áo mưa trùm đầu trong `peephole` & `BouzuuActor` đúng phong cách Bouzuu. |
| **v17** | [Kiến trúc Đa Phong Cách `StyleDNA`, Sân khấu 2.5D Đa Chủ Đề & Pre-Render Auto-Heal QA](./implementation_plan_v17.md) | **Đã triển khai cả 3 giai đoạn & kiểm chứng trên video mẫu thật + Storyboard Sheet** | `v17` | **GĐ 1 (Shift-Left Pre-Render QA & Auto-Heal):** Xây dựng `backend/services/prerender_qa.py` cache bundle Remotion tại `cache/remotion-preview-bundle` chụp still toàn bộ cảnh chỉ trong ~1–3s ngay ở Bước 2 (trước khi xuất MP4), tự kiểm toán thẻ chữ tràn + pixel/tương phản nhân vật + Gemini Vision Art Director kèm vòng Auto-Heal tự sửa (`safe_stage`, rút gọn headline, regenerate ảnh lỗi) và ghép `prerender_storyboard_sheet.jpg`; thêm API `POST /api/projects/{id}/prerender-qa`, dải **Nhân vật đã khóa** và **Lưới Storyboard Xem Nhanh** trên Web Studio. **GĐ 2 (Deep Style Extractor `StyleDNA`):** Mở rộng `reference_features.py` & `style_extractor.py` đo viền mực, mảng màu phẳng, hộp phụ đề trắng, nền đen tối giản + trích 3 khung hình mẫu chuẩn + tinh chỉnh Vision để phân loại chính xác 4 họ (`comic_rig_2d`, `cinematic_2d`, `minimal_explainer`, `data_motion`) và 4 kiểu phụ đề trong `CaptionsOverlay.tsx`. **GĐ 3 (Engine 2.5D Đa Chủ Đề & Parametric Rig):** Tạo `renderer/stageGrammar.ts` & `ParametricBackdrop2D.tsx` hỗ trợ lớp ảnh nền 2.5D parallax + 17 sân khấu đa thể loại (bệnh viện ECG, phòng thí nghiệm, đồn cảnh sát bảng manh mối, quán cà phê, văn phòng, lớp học, phố đêm, đại dương, núi tuyết, rừng sương, bản đồ...) và biến `BouzuuComicShot.tsx` thành Parametric Character Rig 12 tư thế (`lie_bed`, `sit_desk`, `hold_document`, `point_explain`...) điều khiển bởi `StyleDNA` + Luật VFX sự kiện hữu hạn. |

### Kiểm chứng v11 ngày 23/12/2026

- Khi tạo dự án mới, chỉ cần dán kịch bản và bấm **Sản xuất video**. Mặc định giữ lời bình, dựng bằng Remotion và đo lại thời lượng theo tệp thu. Mẫu hình nét trắng trên nền tối đến từ yêu cầu của chủ dự án. Không phụ thuộc ảnh tải lên hoặc API tạo ảnh. Dự án v10 không bị đổi nguồn hình.
- Chrome đã tạo hai dự án thật từ văn bản thường. Bản tiếng Việt về ngôi sao, rừng thông và bình minh dài 7,70 giây, 1920×1080. Bản tiếng Anh về tên lửa và hành tinh dài khoảng 6 giây, 1080×1920. Bảng mẫu 8 cảnh gửi qua API chỉ với trường `raw_input` đã xuất phim ngang 83,56 giây. Cả ba có H.264, AAC, SRT, không dùng ảnh đầu vào, không có thao tác duyệt ảnh. Đã kiểm tra khung hình trích từ MP4 và trình phát Studio. Không xác minh dữ kiện lịch sử.
- Bản thử thứ tư chạy tách biệt với lỗi kết nối Ollama giả lập và chặn hai hàm lấy ảnh. Máy vẫn xuất 7,96 giây có cảnh đọc sách, đồng hồ và chạy trong thành phố. Đã kiểm tra lại sau khi bổ sung ghế và điều chỉnh vị trí sách. Thanh tiến độ cập nhật theo số khung dựng được. Có trạng thái chờ khi nhiều phim xếp hàng.
- Đạt 88 kiểm thử Python, 12 kiểm thử renderer, TypeScript, cú pháp JS, build preview và kiểm tra Chrome ở 390 px cùng màn hình máy tính. Kiểm tra đặt lại tùy chọn tính phí trên trình duyệt dùng yêu cầu POST giả lập.
- Giới hạn hiện tại gồm 7 kiểu bối cảnh, 10 nhóm chủ thể, 10 động tác và đạo cụ Lucide. Hình có thể lặp hoặc chưa diễn tả sát chủ đề lạ. Bản thu thử dùng mốc theo cụm lời, bên trong cụm vẫn ước lượng. Chế độ ý tưởng, dịch, bảng không chuẩn và đồ họa nâng cao còn dùng bộ phân tích đầy đủ.
- Bài học v11. Kiểm tra quy trình từ lúc dán kịch bản đến lúc nhận MP4 với nhiều chủ đề. Tránh biến việc tự kiếm, chọn và duyệt ảnh thành yêu cầu của luồng mặc định. Không khắc phục bằng tài nguyên vẽ riêng, điều kiện theo mã dự án hoặc hạ tiêu chuẩn kiểm tra ảnh của chế độ tư liệu.

### Kiểm chứng v10 ngày 23/12/2026

- Đã chạy 79 kiểm thử Python, 11 kiểm thử renderer, TypeScript, kiểm tra cú pháp JS, build preview và git diff. Chrome xác nhận chọn ảnh máy và thay ảnh trên bản sao tạm, không tràn ngang tại 390 và 1440 px.
- Ollama Qwen3 4B phân tích hai kịch bản sáu cột ngắn về điện mặt trời và gấu trúc đỏ. Kokoro thu âm, Openverse trả tư liệu. Ảnh gốc Flickr không tải được nên hai ảnh thử chỉ đạt 600 × 400. Sau khi giả lập duyệt trên dữ liệu thử, đã xuất hai video 3,73 và 3,58 giây, kiểm tra pixel đạt. Dùng lại tệp khi chặn mạng và chặn sinh ảnh. Chưa kiểm chứng độ phù hợp tự động trên cả kịch bản dài.
- Bản sao USS Indianapolis `20261223-090840-6748b5` dựng lại hai cảnh đầu từ bốn tranh tạo riêng trước khi đổi hướng, giọng gốc và cụm lời đánh dấu thủ công. Bản thử dài 24,04 giây, 720 khung hình được kiểm tra. Cần duyệt vì ảnh nguồn 1672 × 941 nhỏ hơn khung xuất. Chưa chạy MLX Whisper, Gemini Vision hay MFLUX thật trong lần này. Các tệp xuất nằm cục bộ ở `output/review-v10/`.
- Bài học v10. Tách xuất video khỏi tạo ảnh để tránh tốn hạn mức khi đổi tỉ lệ hoặc mở dự án cũ. Một kiểm thử dự án cũ ban đầu chạm Gemini và OpenAI và bị từ chối hạn mức. Nay đã chặn sinh ảnh trong đường xuất và thêm kiểm thử. Tách góc máy khỏi từ khóa tìm ảnh. Dùng tên tệp và tiêu đề để đề xuất, luôn cho kiểm tra tư liệu và nguồn. Không đưa câu thoại hoặc chủ thể của kịch bản mẫu vào quy tắc tính mốc.


### Kiểm chứng v9 ngày 22/12/2026

- Trên cây Git sạch, chạy `npm ci`, `npm run build:preview`, TypeScript, 10/10 kiểm thử renderer và 69/69 kiểm thử Python với môi trường Python của máy. Đã kiểm tra cú pháp JS và diff. Khi cập nhật từ v8, nhớ cài gói npm và biên dịch lại cả giao diện trước khi mở trang.
- Hai luồng Playwright trên dự án tạm xác nhận khóa cảnh đủ tài nguyên, kiểm tra dữ liệu nhập, tìm không dấu, tên dự án có ký tự đặc biệt, tiêu điểm mặc định ở Hủy, Esc, đổi mẫu và thanh bên di động. Mô phỏng HTTP 409 khi xác nhận xóa để kiểm tra thông báo lỗi. Không xóa dự án thật hay thử dịch vụ tính phí.
- Đọc dự án USS trên trình duyệt. Tua MP4 đến 22,76 giây và bản nháp đến cảnh 1.4. Không tràn ngang ở các cỡ thử 340–1440 px. Tệp ảnh kiểm tra nằm tại `output/review-v9/` ngoài Git. Chưa kiểm tra Safari hoặc điện thoại thật.
- Bài học khi đổi giao diện. CSS đặt display cho nút từng làm lộ nút thử lại khi đang dựng. Giữ quy tắc ẩn nhất quán. Khi thay nguồn hình, tài nguyên chờ cập nhật nên nút khóa phải tạm vô hiệu hóa cho đến khi cảnh sẵn sàng.

### Kiểm chứng v8 ngày 22/12/2026

- Đạt 69/69 kiểm thử Python, `bash -n start.sh` và kiểm tra diff. Trên cây Git sạch, khởi động Uvicorn thật ở cổng thử riêng rồi chạy lại lệnh. Lần thứ hai trả về đúng địa chỉ và giữ nguyên máy chủ đầu tiên. Thử lại trên cổng 8000 khi dự án đang tạo tài nguyên cũng giữ nguyên PID.
- Uvicorn có thể chạy thủ tục khôi phục dự án trước khi báo cổng bận. Cần kiểm tra cổng trước khi nạp ứng dụng. Kiểm tra này áp dụng cho `./start.sh`, chưa ngăn hai lệnh khởi chạy cùng thời điểm hay hai máy chủ dùng chung thư mục dự án ở các cổng khác nhau.

### Kiểm chứng v7 ngày 22/12/2026

- Đã đối chiếu đầu vào dự án `20261222-110022-06df92` với mẫu USS. Thử riêng trên máy với Ollama `qwen3:4b` và tiếng Việt. Hai lần phân cảnh mất 36,5 và 36,9 giây, chưa tính tạo tài nguyên và xuất phim. Kiểm tra đủ sáu cột của tám cảnh, hai cảnh con 1.6, nguyên văn trích dẫn và tên tác giả ở 1.7, màu radar và nhật ký. Không ghi lại dự án cũ.
- Xuất thử riêng cảnh 1.2 và 1.4 của Six Minutes Ahead với các khóa dịch vụ đã tắt. Kokoro Michael, cảnh phố, đồ họa timeline, Remotion và FFmpeg chạy thật. MP4 H.264/AAC 1920×1080 dài 11,62 giây, phụ đề SRT, quét 347 khung hình. Không chạy Gemini Vision. Tệp cục bộ ở `output/review-v7/`.
- Thử ý tưởng ngắn tiếng Anh và rút gọn lời thật. Thử đua dữ liệu có CSV minh họa và mẫu Cuộc đua AI không có CSV. Mẫu sau ra tám cảnh trong 46,6 giây nhưng bị lặp và đảo tháng. Đã thêm nhãn điểm minh họa và cảnh báo cho ngày lặp hoặc ngày ISO đi lùi. Điểm, lời, nhãn và mốc lịch sử do mô hình sinh cần được đối chiếu. Với bảng điểm, Python đọc kết quả từ bảng, ưu tiên ba đối thủ đứng đầu mỗi mốc và tóm tắt mốc đầu, cuối nếu nhóm có hơn bốn ngày.
- Bài học từ Qwen nhỏ. Ràng buộc kiểu JSON vẫn có thể cho ra nội dung sai, nhất là tác giả, năm hoặc số liệu. Tránh để mô hình viết lại các cột đã biết. SVG thử có lớp trùng, hình tàu chưa rõ chủ thể. Cần duyệt hình dù tệp SVG hợp lệ. Phim thử dùng mẫu dựng bằng code. Chưa dựng lại trọn phim USS.
- Kiểm tra trên cây Git sạch, dùng lại môi trường Python và thư viện Node của máy. Đạt 67/67 bài Python, 10/10 bài renderer, TypeScript, cú pháp JS và shell, build preview và kiểm tra diff. Chrome qua Playwright xác nhận Ollama, tên mô hình, trạng thái chỉ đọc và ẩn hạn mức. Lỗi luồng, mất kết nối và NHUBCODE được kiểm tra bằng mô phỏng. Chưa thử Docker và NHUBCODE thật. Nguồn ảnh tự động, Edge và Vision có thể dùng mạng độc lập với Ollama.

### Kiểm chứng v6 ngày 22/12/2026

- **Bản sạch.** Xuất cây Git sang thư mục riêng. Chạy `uv sync --locked --no-install-project`, `npm ci`, 58/58 bài Python, 10/10 bài renderer, `npx tsc --noEmit`, `node --check frontend/app.js`, `bash -n start.sh` và `npm run build:preview`. Dựng một cảnh đua 4,30 giây dọc bằng Chrome, TTS giả lập và SFX thật, có thu lại. Đủ 129 khung, âm thanh, SRT và bìa 1280 × 720. Studio yêu cầu duyệt vì điểm minh họa thiếu nguồn.
- **Trên máy làm việc.** Đổi tên tệp đầu vào khi thử. Hai video mẫu lần lượt đề xuất thẻ giao diện và đua dữ liệu. Hai bản đi bộ, một bản radar dọc và một đoạn đối chứng khác đều trả về `hybrid` chưa khóa. Đây là thử nghiệm trên sáu tệp. Chưa có số đo độ chính xác tổng quát.
- **Bố cục.** Dùng bản sao props của phim dài 181,84 giây, dựng lại các khung 560, 2915, 3755 và hai phía cách 6 khung. Ở ba khung chính, phụ đề hết dấu phẩy đứng riêng, nhãn tránh biểu đồ và nằm trong mép ảnh. Kiểm thử hình chữ nhật với 2, 6 và 16 đối thủ. Nhãn phụ có thể ẩn nếu không đủ chỗ.
- **Luồng chỉnh sửa.** Playwright trên localhost tách biệt xác nhận mặc định 9:16, giữ lựa chọn 16:9 khi nạp lại danh sách mẫu, sửa lời tiếng Việt rồi tải lại, khóa ô sửa, mở Player và tua theo timeline hoặc QA. Bản nháp dùng voice và SFX, bản hòa âm đầy đủ ở MP4.
- **Ý tưởng mục tiêu 30 giây.** Kịch bản thử bốn cảnh được mô phỏng. Kokoro Michael, SFX, FFmpeg và Remotion chạy thật. Lần đầu 25,79 giây có cảnh báo. Sau khi thêm khoảng nghỉ giới hạn cho ý tưởng ngắn, cả hai bản xuất dài 27,85 giây, sai lệch 7,2%. Thu lại một câu mất khoảng 1,1 giây. Tổng thời gian máy khoảng 119 giây cho tạo tài nguyên, thu lại và xuất hai tỷ lệ. QA kỹ thuật đạt. Nhãn chưa khớp lời vẫn cần duyệt. Kết quả riêng trên máy ở `output/review-v6/`.
- **Sáu cột.** Với Six Minutes Ahead, mô phỏng LLM và ảnh minh họa, dùng Kokoro George thật. Giữ 10 mã, 10 lời Anh và 10 chương. Lời cùng khoảng nghỉ dài 62,54 giây so với 90 giây dự kiến. Đã tạo lại ảnh 1.7 và dựng ảnh xem trước 1.2. Chưa nghiệm thu liên tục tạo hình 1.7–1.8 hay cảnh giải cứu USS 1.6 bằng ảnh thật.
- **Mô hình.** Đã thử cả hai giọng Kokoro và một đoạn VieNeu ngoại tuyến dài 3,52 giây. Môi trường Kokoro tùy chọn nằm trong `output/kokoro/`, xem [README](../README.md). Chỉ phát hiện CLI MFLUX và bộ trọng số chưa đủ. Một lần kiểm thử ban đầu đã bắt đầu tải trọng số và được dừng. Lệnh tạo ảnh hiện chạy với `HF_HUB_OFFLINE=1` và kiểm tra cache trước.


---

## 3. Sổ Sai Lầm Quá Khứ & Bài Học Cốt Lõi (KHÔNG ĐƯỢC LẶP LẠI)

1. **Sai lầm #1 — Cố định 8 cảnh / 90–130s cho mọi video:**
   - *Hậu quả:* Video 4–5 phút bị kéo giãn trung bình >32 giây/cảnh, lời bình chuyển qua 4–5 sự kiện nhưng hình vẫn đứng yên.
   - *Quy tắc mới:* Luôn tính số cảnh động theo `target_duration_sec` (`infer_target_duration_sec` + `recommended_shot_count`) và chia `SubShot` tối đa 2–8 giây/hình.
2. **Sai lầm #2 — Dùng tranh minh họa SVG/2D trừu tượng cho chủ đề dữ liệu/cạnh tranh:**
   - *Hậu quả:* Kết quả `video_16x9 (1).mp4` chiếu các chấm tròn và cột màu vô danh trong khi lời bình nói về *GPT-2, GPT-3, cuộc đua AI* — cực kỳ đơn điệu so với `video-mau1.mp4`.
   - *Quy tắc mới:* **Code-Driven Reusable Components > Flat Image Warping.** Biến mỗi phong cách video mẫu thành một Visual Engine dữ liệu tái sử dụng (`StarTrailRace`, `ExplainerCardShot`, `Cinematic2DShot`), không ép mọi chủ đề vào 1 kiểu tranh tĩnh.
3. **Sai lầm #3 — Dùng nhạc nền tổng hợp bằng numpy cho bản xuất bản:**
   - *Hậu quả:* Nghe đều đều như tiếng drone, tạo cảm giác nghiệp dư.
   - *Quy tắc mới:* Ưu tiên nhạc có giấy phép sạch đặt trong `music_library/<mood>/` (YouTube Audio Library), trộn Audio Ducking chuẩn `-14 LUFS`; chỉ dùng nhạc tổng hợp làm phương án dự phòng offline.
4. **Sai lầm #4 — Tin vào JSON mà không kiểm tra khung hình render thực tế:**
   - *Hậu quả:* Ở lần render đầu `StarTrailRace`, nhãn `Claude 3.5 Sonnet` bị đè vào tia sáng `Gemini` và thẻ `NVIDIA -17%` đè lên `Llama 3`.
   - *Quy tắc mới:* Luôn chạy **Render Self-QA** (xuất still/trích frame + kiểm tra trực quan và `render_self_qa()`) để phát hiện chồng chữ, khung đen hoặc đứng hình trước khi chốt.
5. **Sai lầm #5 — Quăng link TikTok/YouTube cho Agent tự tải về phân tích:**
   - *Hậu quả:* Bị nền tảng chặn bot (`403`), gây lỗi và đốt token vô ích.
   - *Quy tắc mới:* Chủ dự án bỏ sẵn file `.mp4` mẫu vào `video-template/`, hệ thống giải phẫu cục bộ bằng FFmpeg/Pillow.
6. **Sai lầm #6 — Ôm đồm cài 20 repo cùng lúc hoặc xây game engine lắp ghép nhân vật:**
   - *Quy tắc mới:* Tập trung vào 3 lõi chính **Remotion + FFmpeg + FastAPI** (mở rộng có chọn lọc với `Three.js` / `HyperFrames` / `Fish Speech` khi cần), ưu tiên tạo ra video đạt chuẩn đăng YouTube nhanh nhất.
7. **Sai lầm #7 — Gọi model tạo ảnh cũ đã ngừng hỗ trợ (`imagen-3.0`, `dall-e-3`) hoặc nhầm gói chat web với hạn mức API:**
   - *Hậu quả:* `imagen-3.0-generate-002` và `dall-e-3` trả `404/400`; khóa Gemini Free Tier có `limit: 0` cho model ảnh và khóa OpenAI chưa nạp credit trả `429 insufficient_quota`, khiến pipeline âm thầm rơi về SVG thô mà không giải thích rõ.
   - *Quy tắc mới:* Dùng **Gemini Native Image** (`gemini-3.1-flash-image` → `gemini-3-pro-image`) và **OpenAI `gpt-image-1` / `gpt-image-1-mini`**, có Circuit-Breaker khi gặp `429 quota` và hiển thị cảnh báo rõ nguyên nhân billing/credit trên giao diện; tận dụng `gemini-3-flash-preview` (chạy tốt ở Free Tier) cho Vision Self-QA.

8. **Bài học v6.** Một tệp SFX sửa dở trên máy từng che lỗi chữ ký hàm trong Git. Luôn thử trên cây Git sạch với WAV thật. Tách thời gian nguồn và thời gian sau TTS, đổi mili giây đúng một lần. Giả lập nguồn ảnh trong kiểm thử ngoại tuyến. Phân biệt có CLI, có trọng số và đã sinh ảnh.
9. **Bài học QA.** Sáu ảnh đầu bỏ sót đoạn đen ở giây 16 trong phim 24 giây. Kiểm tra toàn bộ luồng hình, lưu giây lỗi và mã cảnh. Điểm Vision chỉ có nghĩa khi tác vụ thực sự chạy. Kiểm tra đạt kỹ thuật vẫn có thể cần người duyệt nội dung.

---

## 4. Lưu ý kỹ thuật & Kiểm tra khi chuyển sang máy mới

### Kiểm tra nhanh sau khi `git clone` / `git pull`
- **Unit tests (offline):** `.venv/bin/python -m unittest discover -s tests` (mốc hiện tại: **46/46 passed**).
- **TypeScript:** `npx tsc --noEmit` (mốc hiện tại: **0 lỗi**).
- **JavaScript UI:** `node --check frontend/app.js` (0 lỗi).
- **Remotion Renderer tests:** `npm run test:renderer` (mốc hiện tại: **7/7 passed**).
- **Render Remotion trên macOS:** Nếu Chrome headless mặc định của Remotion gặp lỗi `spawn -88`, truyền `--browser-executable="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`.

### Các tệp/thư mục cục bộ KHÔNG đẩy lên Git (nhớ chép tay khi đổi máy)
- `.env` (chứa API keys `NHUBCODE_*`, `GEMINI_API_KEY`, `FAL_KEY`...).
- `video-template/` (chứa các video mẫu như `video-mau.mp4`, `video-mau1.mp4`).
- `music_library/` (chứa nhạc nền sạch phân theo thư mục con `tech_explainer/`, `dark_documentary/`, `dramatic/`, `upbeat/`).
- `style_presets/` (các Style Preset JSON do người dùng tự giải phẫu & lưu thêm).
- `projects/` và `output/` (dữ liệu dự án và file `.mp4` đã render).

---

## 5. Phần còn lại sau v6

- Đo thêm mẫu mới, thử gợi ý hai đoạn xem trước khi thiếu căn cứ, so sánh nhịp và chuyển động với mẫu gốc. Cấu hình hiện lưu phông yêu cầu, chưa xác nhận phông thực tải ở mọi máy.
- Thử LLM, Vision, nguồn ảnh trực tuyến, MFLUX đủ trọng số và âm nhạc có ghi công trên dự án thực. Chưa đo sai số MLX Whisper tại 20 mốc mỗi ngôn ngữ hoặc nghe so sánh ẩn tên với Edge. Chưa xác minh dữ liệu lịch sử.
- Thử một phiên dựng có người dùng thực hiện để đo mục tiêu sửa dưới 20 phút. Đo riêng thời gian người dùng và thời gian máy.
- Tiếp tục xem xét giao diện tìm và nhập nhạc Openverse khi cần.
