# 🎬 CineBoard AI Studio — Xưởng Sản Xuất Phim Tài Liệu Hoạt Hình 2D Quốc Tế

Hệ thống sản xuất video AI tự động khép kín chạy ngay trên máy Mac Apple Silicon của bạn, thiết kế riêng cho người tập trung vào **ý tưởng & kịch bản** (không cần kỹ năng dựng phim hay cắt ghép).

## Từ kịch bản đến MP4 · v11

Mở [Studio](http://127.0.0.1:8000/), dán lời bình tiếng Việt hoặc tiếng Anh rồi bấm **Sản xuất video**. Mặc định Studio tự chọn giọng đọc, chia cảnh, vẽ hoạt hình nét trắng trên nền tối, thêm phụ đề và hòa âm. Khi xuất xong, bấm **Tải MP4**. Khung ngang 16:9 được chọn sẵn. Có thể chuyển sang 9:16 trước khi bắt đầu.

- Văn bản thường được tách theo câu và ngắt đoạn. Tiêu đề Markdown cấp 1 dùng để đặt tên. Bảng Markdown hoặc bảng phân cách bằng tab dùng lời bình ở cột thứ ba. Trong chế độ kịch bản, thời lượng đi theo bản thu.
- Remotion vẽ nhân vật, cử chỉ, cảnh nền và đạo cụ bằng SVG. Một số đạo cụ dùng [Lucide](https://github.com/lucide-icons/lucide) theo [giấy phép đi kèm](docs/licenses/lucide-static.txt). Hình thu nhỏ trên dòng thời gian lấy từ phim đã xuất. Chế độ này không cần kho ảnh, bước duyệt ảnh hay API tạo ảnh.
- Với lời bình thông thường, Ollama chọn chuyển động từ danh sách có sẵn. Khi mô hình không trả lời, Studio chọn theo từ khóa. Chủ đề lạ có thể chỉ được minh họa tượng trưng. Chế độ ý tưởng, dịch, bảng không chuẩn và một số đồ họa đặc biệt vẫn dùng bộ phân tích kịch bản đầy đủ.
- Studio ưu tiên VieNeu cho tiếng Việt và Kokoro cho tiếng Anh nếu có trên máy. Tải mô hình lần đầu hoặc dùng Edge có thể cần mạng. Nếu không có mốc nhận dạng từng từ, Studio căn theo khoảng ngắt trong bản thu và ước lượng thời điểm trong cụm.
- API tạo phim nhận `POST /api/projects` với `{"raw_input":"Vì sao ngôi sao trên đỉnh núi vẫn sáng?"}`. Theo dõi `GET /api/projects/{id}` và lấy đường dẫn trong `outputs["16:9"]`. Các chế độ tư liệu và ảnh cũ nằm trong **Giọng đọc, phụ đề và cách tạo hình**. Dự án cũ giữ cấu hình đã lưu.

## Giao diện Studio · v9

Khi cài mới hoặc cập nhật các gói phụ thuộc, chạy `npm ci` và `npm run build:preview` để tạo gói giao diện và trình xem trước. Sau đó chạy `./start.sh` hoặc tải lại trang nếu Studio đang mở. Bản dựng dùng phông Inter, [SweetAlert2](https://github.com/sweetalert2/sweetalert2) cho xác nhận và nhập nhãn, [Toastify JS](https://github.com/apvarun/toastify-js) cho thông báo. Trình duyệt tải các tệp từ Studio.

- Tìm tên dự án có dấu hoặc không dấu ở thanh bên. Trên màn hình nhỏ, bấm biểu tượng góc trái để mở danh sách.
- Trong **Cảnh phim**, bấm từng cảnh để tua video hoặc bản nháp. Bấm bút để sửa. **Kiểm duyệt** hiển thị các lưu ý. **Đăng tải** chứa ảnh bìa và nội dung để sao chép. Bấm **Xuất video** để chọn ngang hoặc dọc.
- Khi xóa dự án, kiểm tra tên trước khi xác nhận. Bấm **Hủy** hoặc Esc để quay lại. Xóa vĩnh viễn bao gồm cả tài nguyên và bản xuất của dự án.

## Đạo diễn cục bộ với Ollama · v7

Mở ứng dụng Ollama trên Mac. Nếu chưa có mô hình, chạy `ollama pull qwen3:4b`. Khởi động Studio bằng `./start.sh` và kiểm tra dòng **Ollama · qwen3:4b** trên giao diện. Bạn có thể thoát cửa sổ trò chuyện bằng `/bye` và để ứng dụng Ollama chạy nền.

Studio mặc định dùng các giá trị sau, kể cả khi `.env` còn khóa NHUBCODE cũ.

```dotenv
LLM_PROVIDER=ollama
OLLAMA_MODEL=qwen3:4b
OLLAMA_BASE_URL=http://127.0.0.1:11434
```

- Ollama xử lý ý tưởng, phân cảnh, rút gọn lời và vẽ SVG. Studio tắt suy luận dài cho từng yêu cầu và hiển thị số ký tự đã nhận. Mỗi lượt chờ và sinh có giới hạn tổng cộng 5 phút. Nếu mất kết nối khi phân cảnh, mở lại Ollama rồi bấm **Tiếp tục sản xuất**. Studio không tự chuyển sang Claude.
- Với bảng Markdown hoặc văn bản phân cột bằng tab, ghi rõ **Lời bình tiếng Việt** hoặc **Lời bình tiếng Anh** ở cột 3 để giữ nguyên lời khi đọc cùng ngôn ngữ. Mẫu tài liệu 2D xử lý tối đa 4 cảnh mỗi lượt. Bảng dính cột dùng bộ phân tích tổng quát. Với ý tưởng đua dữ liệu, dán bảng điểm để Studio dùng đúng dữ liệu và đọc kết quả từ bảng. Cần duyệt bản dịch, các nhãn, lời bình và số liệu minh họa.
- Chọn **Kho ảnh trên máy**, Ollama và giọng cục bộ đã cài nếu muốn dựng từ tư liệu của mình. Edge, các nhà cung cấp ảnh trên mạng và Vision có thể dùng mạng. Chế độ kho ảnh và Openverse bỏ qua Gemini Vision khi xuất tự động.
- Nếu chủ động muốn dùng lại API từ xa, đặt `LLM_PROVIDER=nhubcode` và `NHUBCODE_API_KEY` trong `.env`. Khi `ALLOW_RUNTIME_SETTINGS=false`, cửa sổ **Cài đặt API** chỉ hiển thị cấu hình. Không đưa `.env` vào Git.

## Duyệt bản dựng v6

Chạy `npm ci` khi cập nhật từ v5. Lệnh `./start.sh` biên dịch trình xem trước. Nếu khởi động uvicorn trực tiếp, chạy `npm run build:preview` sau mỗi lần đổi mã renderer.

- Chọn mẫu trước khi tạo dự án. Studio đề xuất tỷ lệ một lần và lưu cấu hình theo dự án. Mẫu chưa đủ dấu hiệu sẽ hiện **Chưa khóa**. Các màu, nhịp và kiểu dựng là ước lượng. Phông hiển thị phụ thuộc phông có sẵn trên máy.
- Bấm **Xem bản nháp** để duyệt ngay trong trình duyệt. Bấm cảnh trên timeline để tua. Bản nháp dùng giọng và SFX riêng từng cảnh. Bản MP4 có thêm nhạc, hạ âm nền và chuẩn hóa âm lượng.
- Sửa lời ở ngôn ngữ đang đọc, chọn **Lưu lời bình** rồi **Thu âm lại**. Studio gỡ liên kết đến bản xuất cũ. Cần mở khóa trước khi sửa. Khi **Tiếp tục sản xuất**, Studio tận dụng các tệp còn dùng được.
- Xem bảng kiểm duyệt để đến cảnh cần sửa. FFmpeg quét toàn phim để tìm đoạn đen hoặc đứng hình. Cảnh cố ý tối hoặc tĩnh có thể cần người duyệt. Vision chỉ có điểm sau khi chạy thành công. Khi thiếu khóa, bảng hiển thị **Chưa chạy**.
- Phần tạo ảnh có lựa chọn **MFLUX** trên Mac khi tìm thấy CLI và trọng số Schnell tương thích trong bộ nhớ đệm Hugging Face. Tác vụ ảnh này chạy ngoại tuyến, mỗi lần một ảnh. Các dịch vụ ảnh, giọng và Vision khác vẫn có thể cần mạng. Studio không tự tải trọng số MFLUX.

### Nhập bảng điểm tùy chọn

Với mẫu đua dữ liệu, có thể dán CSV hoặc các ô phân cách bằng tab ở cuối nội dung. Bảng minh họa sau dùng số liệu giả.

```csv
date,entity,score,unit,source
01.2025,Alpha,50,points,Demo A
01.2025,Beta,40,points,Demo A
02.2025,Alpha,54,points,Demo B
02.2025,Beta,62,points,Demo B
```

Giữ đúng tên cột, thứ tự thời gian và một đơn vị điểm từ 0 đến 100. Mỗi ngày có ít nhất hai đối thủ. Nếu ngày hoặc tên trong kịch bản AI không khớp, Studio dừng trước khi thu âm. Khi đồng điểm, giữ người dẫn đầu nếu còn trong nhóm cao nhất, sau đó xét mã đối thủ theo thứ tự chữ. Điểm ở giữa hai mốc là nội suy để dựng hình. Tác giả cần đối chiếu nguồn và nội dung trước khi đăng.

### Tùy chọn giọng tiếng Anh Kokoro

Trên máy mới, tạo môi trường riêng tại thư mục gốc dự án nếu cần hai giọng này.

```bash
uv venv --python 3.12 output/kokoro/venv
uv pip install --python output/kokoro/venv/bin/python kokoro-onnx==0.6.1 soundfile==0.14.0
```

Đặt hai tệp `kokoro-v1.0.int8.onnx` và `voices-v1.0.bin` từ [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0) vào `output/kokoro/`. Tải lại Studio và chọn **Michael** hoặc **George**. Nếu Edge tiếng Anh thử lại vẫn thất bại, hệ thống dùng Kokoro khi môi trường này có sẵn. Các tệp này nằm ngoài Git và Docker. Xóa `output/` cũng xóa bộ giọng. Mốc thời gian của giọng cục bộ là ước lượng nếu chưa bật nhận dạng MLX Whisper.

## ✨ Tính năng cốt lõi
1. **Đạo diễn AI (mặc định Ollama với Qwen3):** Ném kịch bản phân cảnh thô (6 cột, kể cả bị dính dòng) hoặc chỉ 1 câu ý tưởng — tự động viết lời bình Tiếng Anh chuẩn phim tài liệu Mỹ (*Fern / Lemmino / Imperial* style), chia phân cảnh JSON và tạo trọn bộ tiêu đề/mô tả/chapters/hashtags cho YouTube, TikTok và Facebook Reels.
2. **Kết hợp Hoạt hình 2D Điện ảnh & Đồ họa Code chính xác (Remotion 4):**
   - **Cảnh Hoạt hình 2D (`2d_cinematic`):** Sinh tranh minh họa 2D đồng nhất phong cách + hiệu ứng máy quay (`Camera Shake`, `Push-in`, `Split-level Pan`, `Bird's-eye Descend`, `Horizontal Pan`) + hiệu ứng hạt thời gian thực (tia lửa vụ nổ, bọt khí & tia nắng dưới đáy biển, ánh bình minh).
   - **Cảnh Đồ họa Chuyển động (`motion_graphic`):** Remotion dựng đồ họa từ nội dung kịch bản, gồm mốc thời gian, trích dẫn, sơ đồ liên kết, tọa độ và số liệu. Mẫu radar và nhật ký vẫn dùng được cho kịch bản phù hợp.
3. **Giọng đọc Tiếng Anh + Phụ đề từng từ + Trộn SFX đa lớp (0 USD):**
   - Giọng đọc thuyết minh Tiếng Anh trầm hùng (`edge-tts` WordBoundary, có thể chọn hoặc dự phòng bằng Kokoro cục bộ khi đã cài) điều chỉnh thời lượng từng cảnh theo tệp giọng đọc.
   - Tự tổng hợp hiệu ứng âm thanh điện ảnh (sóng biển đêm, ngư lôi rít, tiếng nổ, sonar bíp, nhịp tim, động cơ cánh quạt, tiếng ngòi bút máy trên giấy, còi tàu...) + nhạc nền phim tài liệu + **Audio Ducking** tự hạ âm lượng nền khi có lời bình, chuẩn hóa âm lượng mục tiêu `-14 LUFS`.
4. **Xuất đa khung hình:** Hỗ trợ cả `16:9` (`1920x1080` YouTube Documentary) và `9:16` (`1080x1920` TikTok / Shorts / Facebook Reels), kèm file phụ đề `.srt` và `thumbnail_1280x720.jpg`.
5. **Production checkpoints & Human-in-the-loop:** Mỗi dự án lưu stage, manifest asset và trạng thái duyệt/khóa từng shot; có thể tiếp tục sau khi pipeline bị gián đoạn mà không tạo lại asset còn nguyên.
6. **Quality gate hậu kỳ:** Sau khi mux MP4, hệ thống dùng `ffprobe` để ghi nhận file tồn tại, thời lượng render và chênh lệch timeline.

## 🧭 Cơ chế vận hành mới

- Mỗi shot có trạng thái `draft → review → approved → locked`.
- Shot đã `locked` không bị regenerate tự động.
- API `POST /api/projects/{id}/resume` tiếp tục từ checkpoint gần nhất.
- Asset đã có trong manifest sẽ được tái sử dụng (voice, SFX và artwork).
- Có thể bật căn phụ đề bằng MLX Whisper trên Apple Silicon:

```bash
export ENABLE_WHISPER_ALIGNMENT=1
export MLX_WHISPER_MODEL=mlx-community/whisper-small-mlx
```

Nếu MLX Whisper chưa cài hoặc model chưa tải, hệ thống tự quay về Edge-TTS WordBoundary và phân bổ thời gian dự phòng.

### Kiểm tra nội dung và nguồn hình

Trước khi tạo tài nguyên, Studio kiểm tra thứ tự mã cảnh và màu từ bảng Markdown. Đồ họa thiếu dữ liệu sẽ báo mã cảnh cần sửa. Ví dụ, `timeline` cần ít nhất hai mốc, `quote_card` cần nguyên văn trích dẫn và `network` cần 2–6 nhãn. `map_focus` hiển thị lưới tọa độ minh họa và chỉ đặt điểm khi có cặp vĩ độ, kinh độ dạng số.

### Dùng lại tư liệu cho nhiều kịch bản

- **Kho ảnh trên máy** là lựa chọn riêng khi muốn dựng từ ảnh có sẵn. Đặt ảnh có quyền sử dụng vào `image_library/` ở gốc dự án, đặt tên theo chủ thể, chẳng hạn `solar-panels-roof.jpg`. Studio khớp từ khóa với tên tệp, không phân tích ngữ nghĩa của pixel. Hỗ trợ JPG, PNG, WebP tối đa 16 MiB và 32 megapixel. Các mẫu hoạt hình và đồ họa bằng mã vẫn hoạt động riêng.
- **Kho máy + Openverse** tìm trong kho và bộ nhớ đệm trước. Khi thiếu, Studio gửi cụm từ tìm ảnh tới Openverse, lọc kết quả được gắn CC0 hoặc PDM và tải từ các máy chủ được hỗ trợ. Nếu ảnh gốc không truy cập được, ảnh xem trước có thể có độ phân giải thấp. Xem ghi chú từng cảnh và kiểm tra nguồn, quyền sử dụng, chủ thể và độ nét trước khi duyệt. Tư liệu tải về nằm trong `image_library/.archive/` và có thể dùng lại ngoại tuyến với cùng từ khóa.
- Trong từng cảnh, sửa cụm từ rồi chọn **Tìm trên máy**, **Tìm Openverse** hoặc **Chọn ảnh**. Studio giữ giọng đọc và các ảnh khác. Dùng **Duyệt cảnh** sau khi kiểm tra các ảnh được đề xuất. Bộ kiểm tra dừng trước khi xuất nếu thiếu ảnh, ảnh gần đơn sắc hoặc còn bản phác thảo SVG. **Xuất video** dùng lại hình đã chọn, kể cả khi đổi tỉ lệ. Kiểm tra khung cắt dọc ở bản nháp.
- Các chế độ sinh ảnh và vẽ SVG phải được chọn riêng. **Sinh ảnh tự động** có thể lần lượt gọi nhiều dịch vụ tính phí. Kho ảnh và Openverse không gọi mô hình sinh ảnh. Ollama vẫn phân tích văn bản. Phụ đề dùng mốc phát âm khi có, hoặc khớp khoảng nghỉ trong bản thu và ước lượng từ bên trong cụm.

Trước khi báo hoàn tất, Studio kiểm tra các nguồn minh họa, độ phân giải gốc nếu biết, nội dung đồ họa, luồng hình, tiếng, thời lượng và SRT. Xem từng mã cảnh ở trạng thái **Cần kiểm tra**. Với dự án cũ dùng radar ngoài ngữ cảnh, bản xuất chuyển sang sơ đồ liên kết và đánh dấu cảnh để duyệt. Đối chiếu từ khóa có thể bỏ sót lỗi hoặc báo nhầm khi câu được diễn đạt lại. Người dựng vẫn cần kiểm tra dữ kiện và xem phim trước khi đăng.

Nếu server bị dừng giữa chừng, mở lại ứng dụng và bấm **Tiếp tục từ checkpoint**. Chỉ chạy một worker server: cơ chế ngăn các tác vụ trùng cho cùng dự án hoạt động trong một tiến trình, không phải hàng đợi phân tán.

Kiểm tra offline: `.venv/bin/python -m unittest discover -s tests -v` và `npx tsc --noEmit`. GitHub Actions chạy các kiểm tra này khi push hoặc mở pull request; chúng không gọi API hay đánh giá chất lượng hình ảnh/giọng đọc thực tế.

### Kiểm tra chuyển động và phụ đề

Dùng Node.js 22.6 trở lên để chạy trực tiếp mô-đun TypeScript chia phụ đề dùng chung cho video và SRT. Chạy `npm run test:renderer` để kiểm tra việc khôi phục dấu câu, giới hạn hai dòng mỗi cụm với tối đa 7 từ ở 16:9 và 5 từ ở 9:16, thời điểm tô sáng từ, chuyển động camera và độ phủ khung hình. Phụ đề đối chiếu lời bình với các mốc từ đã thu. Nếu sửa lời bình, hãy thu âm lại trước khi xuất.

Để thử giao diện với dữ liệu tạm, chạy `PYTHONPATH=. .venv/bin/python tests/preview_shots.py` ở thư mục gốc. Trong cửa sổ Terminal khác, chạy các lệnh sau từ cùng thư mục. Đóng máy chủ thử bằng Ctrl+C khi xong.

```bash
mkdir -p output/playwright
cd output/playwright
npx --yes --package @playwright/cli playwright-cli --session cityreview open http://127.0.0.1:18927 --browser=chrome
npx --yes --package @playwright/cli playwright-cli --session cityreview run-code --filename=../../tests/shot-controls.js
npx --yes --package @playwright/cli playwright-cli --session cityreview run-code --filename=../../tests/studio-ui.js
npx --yes --package @playwright/cli playwright-cli --session cityreview close
```

Ảnh kiểm tra nằm tại `output/playwright/beats.png` và `output/playwright/shot-locked.png`. Thư mục `output/` và các bản phim MP4 chỉ lưu cục bộ.

## 🚀 Cách khởi động nhanh (Chỉ 1 lệnh)

```bash
chmod +x /Users/hoangpv/Project/video-ai/start.sh
/Users/hoangpv/Project/video-ai/start.sh
```

Sau đó mở trình duyệt truy cập: **http://127.0.0.1:8000**

## Chọn nguồn hình cho từng cảnh

Trong **Bảng phân cảnh**, mở khóa cảnh minh họa rồi chọn **Nguồn hình**. Thao tác này đưa cảnh về trạng thái **Chờ duyệt**. Lời bình, âm thanh và thời lượng vẫn giữ nguyên. Chọn **Xuất 16:9** hoặc **Xuất 9:16** để áp dụng thay đổi vào video. Các cảnh đồ họa như bản đồ và nhật ký dùng mẫu riêng.

- **Ảnh minh họa** dùng ảnh đã có nếu phù hợp với tỷ lệ xuất. Camera di chuyển theo các mốc thời gian và đổi khung theo nhịp lời bình. Mở mục **Lời bình, âm thanh** để xem các nhịp máy đã lưu. Với dự án cũ chưa có nhịp, lần xuất tiếp theo sẽ tính và lưu nhịp cho cảnh minh họa. Với ảnh đã phóng lớn hoặc ảnh Pollinations cũ chưa rõ kích thước nguồn, mức phóng thêm của mỗi nhịp giới hạn ở 1,14×. Nhân vật trong ảnh vẫn là hình tĩnh. Chọn lại mục này để quay về ảnh sau khi thử một mẫu.
- **Phòng điều hành** có 1–6 người vận hành, màn hình động và cửa trượt.
- **Mạng liên kết** truyền tín hiệu giữa 2–6 nhãn. Khi chọn bằng tay, nhập các nhãn từ lời bình và ngăn cách bằng dấu phẩy.
- **Hệ quỹ đạo** minh họa 1–6 vật thể chuyển động quanh một hành tinh. Quỹ đạo chỉ có tính minh họa.
- **Phố đêm 2D phân lớp** có người đi bộ, xe và các lớp nền cuộn với tốc độ khác nhau. Mẫu phù hợp với cảnh đường phố hiện đại theo phong cách vector phẳng.
- **Bờ biển 3D khủng long** dùng Three.js và Remotion để dựng hai nhân vật, ba góc máy, sóng tràn và tro bay. Có thể thử ở cảnh 1.4 của dự án khủng long.

Chạy `npm run remotion:studio` để xem trước `ParallaxWalk`, `ParallaxWalkVertical`, `CretaceousCoast` và `CretaceousCoastVertical`. Hai mẫu dùng nhân vật dựng sẵn.

Đạo diễn chọn `scene_template` và các tham số phù hợp trong `scene_content` như màu nhấn, ánh sáng, tốc độ, số lượng, hành động hoặc nhãn. Có thể gửi các trường này qua `PUT /api/projects/{id}/shots/{shot_id}`.

### Clip điểm nhấn có phí

Khi có `FAL_KEY`, cảnh minh họa đã có ảnh PNG và đang mở khóa sẽ có nút **Tạo clip 5 giây · Có phí**. Sau khi bạn xác nhận, Studio gửi ảnh và mô tả tới [Wan 2.7 trên fal.ai](https://fal.ai/models/fal-ai/wan/v2.7/image-to-video/api). Chỉ bật được tối đa hai clip cùng lúc trong một phim. Bước sản xuất tự động không gọi dịch vụ tạo clip này. Chế độ ảnh tự động vẫn có thể dùng fal.ai để tạo ảnh nếu có khóa.

Xuất lại phim để ghép clip ở đầu cảnh, tắt tiếng của clip và chuyển dần về ảnh gốc. Có thể tắt rồi bật lại clip đã lưu cho cùng một ảnh. Tạo lại ảnh hoặc đổi sang ảnh tỷ lệ khác sẽ gỡ liên kết clip cũ. Nếu dịch vụ hết thời gian chờ, kiểm tra lịch sử tính phí trên fal.ai trước khi thử lại.

## 🔎 Phân tích video tham chiếu có quyền sử dụng

Trong màn tạo dự án, mở **Phân tích cấu trúc video tham chiếu**, dán URL YouTube/TikTok (để ghi nguồn) và tải lên bản video mà bạn có quyền dùng để phân tích. Studio dùng PySceneDetect và `ffprobe` tại máy để tạo brief về thời lượng, nhịp cắt và các vai trò nhịp truyện; tệp tạm bị xóa ngay sau khi phân tích.

Brief chỉ được chuyển vào đạo diễn AI như tham chiếu cấu trúc. Nó không tạo transcript, không lưu/tái sử dụng frame hoặc âm thanh nguồn, và prompt cấm sao chép lời thoại, chuỗi cảnh, phong cách nhận diện, nhạc/SFX hay tài sản của video tham chiếu. YouTube không cho phép tải hay sử dụng nội dung trừ khi dịch vụ hoặc chủ sở hữu quyền cho phép, vì vậy Studio không tự tải video từ link; hãy dùng bản mà bạn có quyền sử dụng. [YouTube Terms](https://yt-terms.static.usercontent.goog/pdf/terms/20231215/en_us_20231215.pdf)

Thành phần nguồn mở được tích hợp: [PySceneDetect (BSD-3-Clause)](https://github.com/Breakthrough/PySceneDetect) cho scene-cut/pacing. Các lựa chọn giai đoạn sau là faster-whisper/WhisperX để căn transcript theo từ khi người dùng có quyền xử lý audio; chúng chưa được bật mặc định vì tải model lớn trên máy cục bộ.

## 🚢 Triển khai Docker trên VPS ARM64

Ảnh Docker được thiết kế để build ngay trên máy chủ đích, tránh khác biệt giữa
Apple Silicon và Oracle Ampere ARM64:

```bash
cp .env.example .env
chmod 600 .env
# Đặt APP_TOKEN và OLLAMA_BASE_URL mà container có thể truy cập trong .env
# Nếu chọn NHUBCODE, đặt LLM_PROVIDER=nhubcode và NHUBCODE_API_KEY
docker compose up -d --build
docker compose logs -f app
```

Trong container, `127.0.0.1` là chính container. Với Docker Desktop trên Mac có thể thử `OLLAMA_BASE_URL=http://host.docker.internal:11434` nếu Ollama cho phép kết nối từ container.

Mặc định container chỉ bind vào `127.0.0.1:8000`. Có thể truy cập an toàn qua
SSH tunnel:

```bash
ssh -L 8000:127.0.0.1:8000 ubuntu@IP_MAY_CHU
```

Sau đó mở `http://127.0.0.1:8000` trên máy cá nhân. Khi đặt Caddy hoặc reverse
proxy HTTPS phía trước, hãy giữ `APP_TOKEN` hoặc cặp `APP_USERNAME`/`APP_PASSWORD`
để bảo vệ toàn bộ API và thư mục media. Không bật `ALLOW_RUNTIME_SETTINGS` trên
máy chủ công khai; cấu hình API nên được thay đổi trực tiếp trong `.env`.

Health check dành cho UptimeRobot:

```text
https://ten-mien-cua-ban.example/api/health
```
