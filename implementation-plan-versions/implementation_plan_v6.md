# V6 · Từ video mẫu đến bản dựng có thể duyệt

**Cập nhật 22/12/2026.** Đã triển khai phần chính trong `9d89ee8`. Xem [kết quả kiểm chứng và phần còn lại](./STATE.md). Các số liệu, vị trí dòng và nhận xét khảo sát bên dưới mô tả mã nguồn trước khi sửa.

**Báo cáo khảo sát và kế hoạch đề xuất, 21/12/2026.** Mốc mã nguồn `f2d9f43` (v5.2). Phạm vi gồm FastAPI, Studio, Remotion, hai video mẫu, một số bản xuất cục bộ và tài liệu kỹ thuật liên kết bên dưới.

**Khuyến nghị** — Giữ FastAPI, Remotion và FFmpeg. Việc đầu tiên là làm cho bản tải từ Git tạo được một cảnh có tiếng, sau đó bảo toàn ý đồ từng cảnh và kiểm tra toàn bộ bản xuất. Lợi ích dễ thấy nhất cho người dựng là chọn đúng mẫu ngay lần đầu, nhận ra nhãn bị khuất trước khi xuất và thu lại đúng câu vừa sửa.

Trang `output/review-v6.html` trên máy khảo sát có ba khung hình thật, nút bật lề tham khảo, biểu đồ nhận diện mẫu và phép thử QA. Ảnh được nhúng cục bộ. Tệp chứa nội dung dự án nên nằm ngoài Git.

## 1. Những lỗi cần sửa trước

| Ưu tiên | Bằng chứng và tác động | Thay đổi và cách nghiệm thu |
|---|---|---|
| P0 · Tạo âm thanh | Trên bản sạch `f2d9f43`, chạy `step2_generate_assets` với một cảnh timeline và TTS giả lập trả lỗi **5 đối số, hàm nhận tối đa 4**. [Pipeline](../backend/services/pipeline.py#L583) và đường [tạo lại](../backend/services/pipeline.py#L1074) đều truyền thêm danh sách keyframe. [Hàm SFX](../backend/services/sfx_engine.py#L100) trong Git chưa nhận nó. Tệp đang sửa trên máy đã thêm tham số, nên có thể che lỗi khi thử cục bộ. | Đồng bộ chữ ký hàm và hai nơi gọi trong cùng thay đổi. Chạy trên bản Git sạch với TTS giả lập, SFX thật, cả cảnh thường và cảnh đua. Kiểm tra WAV có thời lượng đúng và cả thao tác tạo lại. |
| P0 · Khớp tiếng và hình | [WordTimestamp](../backend/models.py#L53) lưu `start_ms`. [Căn sự kiện](../backend/services/pipeline.py#L85) đọc `wt.start`. Khi tên “Beta” trùng từ ở 2.200 ms, tái hiện được `AttributeError`. Hai nơi tạo SFX đọc `scene_content.data_race` và nhận `None` dù `motion_graphic.data_race` có đủ hai mốc. | Đổi đơn vị tại một chỗ, dùng `start_ms / 1000` và giữ phần bù giọng 250 ms đã có. Tính mốc cuối **sau TTS, trước SFX**. Dùng chung cho tiếng, hình và xem trước. Kiểm tra từ lặp, không khớp, số có số 0 ở đầu, mốc luôn tăng và nằm trong cảnh. |
| P0 · Hình con bị mất | Giả lập LLM trả hai `sub_shots` với prompt A, B. [Khi dựng Shot](../backend/services/pipeline.py#L467), kết quả còn 0. [Bộ chia](../backend/services/llm_director.py#L306) tạo lại hai đoạn dùng cùng prompt cha. [Bộ tạo ảnh](../backend/services/pipeline.py#L617) sẽ dùng lại ảnh. Với cảnh 15 giây, mốc kết thúc từ duy nhất ở giây 3, giới hạn 8 giây vẫn cho hai đoạn 3 và 12 giây. | Nhận, kiểm tra và giữ ID, hành động, prompt, camera của từng đoạn. Chỉ chọn mốc từ nếu phần còn lại vẫn chia được, dùng mốc đều khi thiếu từ. Tính cả đoạn sau ảnh thứ tư và lúc tạo lại. Kiểm thử A/B qua parse → TTS → ảnh → props. Đánh dấu khi hình thực tế lặp quá 8 giây, kể cả khi có nhiều ID. |
| P0 · Thu lại sai câu | [Studio](../frontend/app.js#L806) chỉ lưu `narration_en`. [TTS tiếng Việt](../backend/services/voice_engine.py#L103) ưu tiên `narration_vi`. Khi trường Việt đã có nội dung, văn bản mới lưu ở trường Anh không được đọc. [API sửa cảnh](../backend/main.py#L333) chỉ kiểm tra khóa ở nhánh đổi mẫu hoặc nội dung mẫu. | Chỉnh đúng ngôn ngữ đang đọc. Đánh dấu giọng, mốc từ, SRT, SFX phụ thuộc và bản xuất cần cập nhật. Giữ ảnh không đổi khi chỉ sửa lời. Thử sửa, lưu, thu lại, tải lại trang ở cả hai ngôn ngữ. Từ chối thay đổi nội dung cảnh đã khóa cho tới khi mở khóa. |
| P0 · Báo đạt sai | [Kiểm tra pixel](../backend/services/visual_review.py#L193) lấy 6 ảnh cách 2 giây từ đầu. Clip thử 24 giây đen từ giây 16 vẫn trả `qa_ok=True`. [Khi không có khóa Vision](../backend/services/visual_review.py#L339), kết quả là `vision_checked=False`, `vision_score=100`. [UI](../frontend/app.js#L530) có thể hiển thị điểm này. | Quét trọn video, lưu thời điểm lỗi và ID cảnh. Tách trạng thái kỹ thuật và AI. Chỉ hiển thị điểm khi Vision thực sự chạy. Khi thiếu khóa, hiển thị “Chưa chạy”. Khi quét kỹ thuật lỗi, báo cần kiểm tra. |

**Vì sao đồng bộ vẫn có thể lệch sau khi sửa tên biến?** [Python](../backend/services/pipeline.py#L54) có thể co giãn mốc lúc cảnh còn mang thời lượng mặc định 10 giây. [StarTrailRace](../renderer/components/StarTrailRace.tsx#L134) lại co giãn theo độ dài sequence. Ở bản 181,84 giây, cảnh 1.2 dài 19,49 giây nhưng mốc cuối tại 8,8 giây. Có 10,69 giây không có mốc dữ liệu mới, dù nền vẫn chuyển động. Nên lưu riêng mốc gốc và mốc cuối tính theo giọng. Phần nhìn chỉ nội suy giữa các mốc cuối. Kiểm thử chạy lại hai lần cho cùng kết quả và đo chênh lệch giữa hiệu ứng hình với tiếng tương ứng trong một khung ở 30 fps. Đây là mục tiêu cho hai hiệu ứng dùng chung mốc, không đảm bảo sai số căn từ với giọng thật.

## 2. Đo phong cách video mẫu

Nút lấy phong cách dùng [style_extractor.py](../backend/services/style_extractor.py#L180). Nó lấy tối đa 4 khung, dùng độ sáng để chọn một trong hai chế độ rồi gán sẵn phông, nhịp, máy quay và nhạc. Nhánh này không thể trả về `data_race`. Trong khi đó [preset dựng sẵn](../backend/services/style_extractor.py#L51) đã nhận diện đúng nhu cầu của mẫu đua. [Phân tích video tải lên](../backend/services/reference_analyzer.py#L67) chỉ tạo mô tả nhịp riêng. Hai đường xử lý cần dùng chung kết quả đo.

| Video mẫu | Thời lượng | Chế độ tự chọn | Số đoạn ContentDetector / AdaptiveDetector | Khung có đường chéo dài |
|---|---:|---|---:|---:|
| `video-mau.mp4` · thẻ giao diện | 154,97 s | `motion_graphic_ui` | 2 / 3 | 0/77 |
| `video-mau1.mp4` · đua dữ liệu | 125,77 s | `2d_documentary` | 0 / 2 | 60/63 |

Cả hai mẫu đều là 576 × 1024, 30 fps. Số đoạn là số phần tử hàm trả về. Kết quả rỗng không có nghĩa màn hình đứng yên. Một thẻ thay nội dung hay một đối thủ vượt lên có thể diễn ra trong cùng bố cục.

**Thử nghiệm cục bộ.** Dùng [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) 0.7.4 với cấu hình hiện tại và [AdaptiveDetector mặc định](https://www.scenedetect.com/docs/latest/api/detectors.html). Để đo đường chéo, lấy một khung mỗi hai giây từ khoảng giây 1, thu về rộng 360 px, giữ tỷ lệ. Dùng [OpenCV HoughLinesP](https://docs.opencv.org/4.x/d9/db0/tutorial_hough_lines.html) trên ảnh xám qua Canny(30, 80), `rho=1`, `theta=π/180`, ngưỡng 22, chiều dài tối thiểu 54 px, khoảng hở tối đa 6 px. Đếm khung có ít nhất một đoạn góc −75° đến −25°.

Đối chứng cho thấy cả giá trị và giới hạn của phép đo. Bản đua ngang dài 181,84 giây có 88/91 khung đạt, hai bản đi bộ mỗi bản 0/5, nhưng bản dọc có radar và nhật ký cũng đạt 38/51. **Đây là dấu hiệu bổ trợ.** Chưa đủ dữ liệu để suy ra độ chính xác phân loại.

### Luồng đề xuất cho người sáng tạo

1. Đọc mẫu một lần, đo phân bố màu, vùng chữ cố định, hướng di chuyển, khoảng giữa lần thay nội dung, tỷ lệ khung. Tách mốc cắt cảnh khỏi mốc thay đổi trong cảnh.
2. So với các kiểu dựng Studio đã có. Với đường đua, tìm đồng thời vệt nghiêng, nhiều đầu vệt chuyển động và vùng ngày hoặc thứ hạng ổn định. Với thẻ giao diện, nhận vùng tiêu đề và khối nội dung trung tâm. Khi thiếu căn cứ, đưa hai bản xem trước ngắn để chọn. Lưu thông số trừu tượng, không đưa logo, lời hay hình mẫu vào phim mới.
3. Lưu bản chụp cấu hình của preset trong dự án, gồm phiên bản, phông thực tải, màu, giới hạn nhịp, tỷ lệ và kiểu dựng. [LLM](../backend/services/llm_director.py#L488) hiện nhận chỉ dẫn khóa, nhưng [bước xác thực](../backend/services/pipeline.py#L339) chưa đối chiếu mẫu đã chọn. Phát hiện lệch ngay trước khi tạo ảnh. Khi kịch bản yêu cầu đồ họa chính xác, giữ mã cảnh, chữ và màu do tác giả cung cấp.
4. Thử hai mẫu đã đổi tên, video radar, cảnh thành phố và mẫu tối khác chưa dùng chỉnh ngưỡng. Đo số lần chọn đúng, chọn sai và cần người dùng chọn. Chỉ tự khóa khi có đủ bằng chứng. So bản xuất theo bố cục, chuyển động và nhịp kể, tránh chấm giống từng pixel giữa hai câu chuyện khác nhau.

## 3. Chất lượng bản dựng và thao tác sửa

### Bản dọc

Playwright mở Studio từ bản sạch. Thẻ `star_trail_race` được chọn sẵn và ghi 9:16, nhưng nút tỷ lệ chọn 16:9. Bấm lại thẻ mới đổi sang 9:16. [Khởi tạo giao diện](../frontend/app.js#L151) cần áp dụng mặc định của preset một lần và giữ lựa chọn thủ công sau đó. Đây là lúc tạo dự án, khác với nút xuất lại đã được sửa ở v5.2.

Dùng dữ liệu dựng của bản 181,84 giây, đổi `aspectRatio` trên bản sao sang 9:16 và render ba ảnh thật bằng Remotion. Kết quả ở 30 fps như sau.

| Khung | Quan sát | Cách xử lý |
|---|---|---|
| 560 · cảnh 1.2 | Dấu phẩy đứng đầu trang phụ đề. | Gắn dấu câu vào từ trước khi chia trang, dùng chung kết quả cho phụ đề và SRT. |
| 2915 · cảnh 1.6 | Tên đối thủ đè lên dòng chữ dưới biểu đồ đỏ. | Dành vùng riêng cho biểu đồ, ngày, người dẫn đầu và phụ đề. |
| 3755 · cảnh 1.7 | Nhãn dài bị cắt ở mép phải. | Đo chữ bằng phông đã tải, thử đặt trái, phải hoặc hai dòng. Ưu tiên tên dẫn đầu, rút gọn thông tin phụ khi thiếu chỗ. |

[StarTrailRace](../renderer/components/StarTrailRace.tsx#L338) giãn nhãn theo Y rồi chặn ở cùng mức trần. Nhãn đặt tại `head.x + 20` chưa xét chiều rộng. Lề trên của bảng là 84 px, [phụ đề](../renderer/components/CaptionsOverlay.tsx#L25) cách đáy 145 px. Mốc nội bộ cho khung 1080 × 1920 là trên 140, dưới 260, phải 96 px. Tính cả zoom và căn lại dải tháng để tránh chồng phụ đề. Chạy thử 2, 6 và 16 đối thủ, nhãn 48 ký tự, tiếng Anh và tiếng Việt. Đo giao nhau tại sự kiện và ±6 khung, kiểm tra thêm bản thu nhỏ rộng 360 px. Tính bố cục xác định theo timeline để khi nhảy tới một khung, nhãn giữ nguyên vị trí.

### Kể chuyện, thời lượng và dữ liệu

- **Thời lượng.** Bốn dự án kịch bản tiếng Việt đặt 30 giây đã xuất dài 40,97–50,07 giây. Trung vị 45,74 giây. Một dự án 180 giây đạt 181,84 giây. Đây là lịch sử cục bộ qua nhiều lần sửa, không đại diện mọi đầu vào. [Pipeline](../backend/services/pipeline.py#L549) đặt ít nhất 5,5 giây mỗi cảnh, thêm 0,95 giây vào giọng. [QA](../backend/services/visual_review.py#L177) chỉ cảnh báo khi lệch trên 35%. Với ý tưởng, ước tính theo tốc độ từng giọng, đo sau tổng hợp rồi rút gọn trước khi sinh ảnh. Với kịch bản nguyên văn, báo trước thời lượng và giữ nguyên lời trừ khi tác giả cho phép biên tập. Đề xuất thử mục tiêu ±10% cho ý tưởng.
- **Độ tin cậy.** [Prompt đua](../backend/services/llm_director.py#L488) yêu cầu nhiều lần đổi ngôi. [Kiểm tra](../backend/services/visual_review.py#L23) chủ yếu đếm thực thể và keyframe. Trong bản dài 181,84 giây có 1/46 mốc mà người dẫn đầu không có điểm cao nhất. Nhận dữ liệu dạng bảng gồm ngày, thực thể, điểm, đơn vị và nguồn. Tính thứ hạng, số lần đổi ngôi từ dữ liệu, định nghĩa xử lý đồng điểm. Phân biệt số liệu nguồn và chuyển động nội suy. Thiếu nguồn thì gắn cờ minh họa và yêu cầu duyệt trước khi đăng. Các dữ kiện trong mẫu chưa được kiểm chứng.
- **Phim tài liệu.** Lấy [USS Indianapolis](../docs/sample-storyboard-uss-indianapolis.md) làm bài thử. Cảnh 1.6 cần thực sự chuyển từ dưới nước sang giải cứu. Cảnh 1.3 giữ radar `#081B29`, cảnh 1.7 giữ nguyên câu trích dẫn, giấy `#F2EAD3` và nét đỏ `#C93B2B`. Với [Six Minutes Ahead](../docs/sample-storyboard-six-minutes-ahead.md), dùng cùng bố cục mái tháp ở 1.7–1.8 và chỉ thay ánh sáng. Lưu mô tả nhân vật, đạo cụ và bố cục có thể dùng lại giữa cảnh. Khi tắt tiếng, người duyệt phải nhận ra hành động thay đổi.
- **Duyệt nhanh.** [Một khung xem trước](../backend/services/pipeline.py#L1128) và [bản xuất](../backend/services/pipeline.py#L835) đang tạo props riêng, khác ở clip đầu cảnh, giới hạn zoom và lời đọc. Dùng chung hàm tạo dữ liệu. Đổi một cảnh chỉ làm mới các tài nguyên phụ thuộc, lập lại lịch các đoạn con và ảnh theo tỷ lệ. Nút sửa từ QA nhảy tới đúng cảnh và giây lỗi. Xuất ảnh bìa 1280 × 720 từ khung đã duyệt kể cả khi phim toàn đồ họa. [Hiện tại](../backend/services/pipeline.py#L690) bước tự động chỉ sao chép ảnh đầu tiên nếu có.

### Chạy trên Mac 16 GB

- Máy khảo sát có `mflux` 0.25.0, `vieneu` 3.9.0 trong môi trường Python. Có tệp `.venv/bin/mflux-generate`, nhưng [kiểm tra bằng PATH](../backend/services/visual_engine.py#L361) trả về rỗng ở phiên chưa kích hoạt môi trường. [start.sh](../start.sh) gọi uvicorn theo đường dẫn. Nên tìm thêm CLI cạnh Python đang chạy và phân biệt “có CLI”, “có trọng số”, “đã sinh thử”.
- [Chọn nguồn ảnh](../backend/services/pipeline.py#L388) ép SVG nếu thiếu cả khóa Gemini và fal. Thử cấu hình giả chỉ có OpenAI hoặc chỉ có MFLUX đều bị chuyển sang SVG. [API](../backend/models.py#L262) và UI chưa có lựa chọn MFLUX. Gom logic thành một nơi. Cho phép chế độ chỉ dùng máy, không tự gọi nguồn có phí. Chạy subprocess ngoài vòng lặp FastAPI, thử một tác vụ ảnh mỗi lượt, đo RAM và thời gian trước khi tăng.
- [MLX Whisper](../backend/services/voice_engine.py#L146) đang cố định tiếng Anh. Truyền ngôn ngữ dự án, lưu nguồn mốc từ là Edge, nhận dạng hoặc ước lượng. So với 20 mốc nghe thủ công mỗi ngôn ngữ, ưu tiên tên riêng, số và ngày. Đo sai số trung vị và phân vị 95. [Nhánh tiếng Anh](../backend/services/voice_engine.py#L292) hiện báo lỗi sau khi thử Edge, chưa thấy đường dự phòng macOS như README mô tả.
- Thư mục nhạc trống ở lần kiểm tra. Bản 181,84 giây đo được −14,45 LUFS và đỉnh thực −1,43 dBTP sau mã hóa. Chưa có căn cứ để thay bộ trộn. Ưu tiên hiển thị nguồn nhạc, trạng thái dự phòng và ghi công theo từng bản xuất. [Tải video mẫu](../backend/main.py#L489) hiện đọc trọn tệp vào RAM và ghi theo tên. Nên ghi từng khối, kiểm tra media và tránh ghi đè mẫu trùng tên.

## 4. GitHub và tài liệu nên dùng

Các dự án dưới đây được đối chiếu qua tài liệu và mã công khai. Chưa cài thêm thư viện hay chạy thử các repo bên ngoài. Mỗi đề xuất chỉ giải quyết một việc có thể đo.

| Lựa chọn | Áp dụng vào Studio | Quyết định |
|---|---|---|
| [video-sharingan](https://github.com/nikolasfaria/video-sharingan) và [video-replica-studio](https://github.com/taotao135791-bit/video-replica-studio) | Tham khảo cách ước lượng chuyển động camera bằng đặc trưng ảnh, ghép cảnh với component và so bản dựng song song với mẫu. Thử tách chuyển động nền khỏi đối tượng trên hai mẫu. | Đọc thuật toán trước. Đánh giá trên dữ liệu khác nội dung, không lấy lại tài sản gốc. |
| [d3fc-label-layout](https://github.com/d3fc/d3fc/blob/master/packages/d3fc-label-layout/README.md), [Vega Label](https://vega.github.io/vega/docs/transforms/label/) và [Remotion measureText](https://www.remotion.dev/docs/layout-utils/measure-text) | Đo hình chữ nhật của nhãn, thử các vị trí neo theo thứ tự ưu tiên, loại phương án vượt biên hoặc đè biểu đồ. | Áp dụng sớm trong hàm TypeScript thuần. Chưa cần thêm cả thư viện biểu đồ. |
| [FFmpeg blackdetect](https://ffmpeg.org/ffmpeg-filters.html#blackdetect_002c-blackdetect_005fvulkan), [freezedetect](https://ffmpeg.org/ffmpeg-filters.html#freezedetect) và [HyperFrames review](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes/references/review.md) | Quét toàn phim, tạo dải ảnh quanh điểm cắt và ảnh ở cỡ điện thoại. So với chủ ý fade, nền tối, cảnh tĩnh. | Ưu tiên FFmpeg hiện có. Dùng cách kiểm tra của HyperFrames, giữ một bộ dựng. |
| [OpenMontage](https://github.com/microhustlestack/openmontage) | Kiểm tra kế hoạch, sự phù hợp của kiểu dựng và tài nguyên thiếu trước khi render. Lưu lý do dùng nguồn dự phòng. | Áp dụng trong pipeline hiện tại, giữ chế độ chạy tự động. |
| [Remotion Player](https://www.remotion.dev/docs/player/player/) | Nhúng một vùng React nhỏ trong Studio tĩnh. Dùng cùng composition, `seekTo`, URL media và âm thanh xem trước. Hiện âm thanh master được ghép riêng bằng FFmpeg. | Thử sau khi đồng nhất props. Đo thời gian từ sửa đến xem, kiểm tra khung và tiếng với MP4. |
| [MFLUX](https://github.com/mflux-community/mflux), [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) và [MLX Whisper](https://pypi.org/project/mlx-whisper/) | Hoàn thiện các đường đã có trước khi thêm mô hình. | Đo một ảnh ngang, một ảnh dọc, một đoạn tiếng Việt trên máy đích. |
| [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx) hoặc [MLX Audio](https://github.com/Neywa-Labs/mlx-audio) | So giọng Anh Mỹ và Anh Anh với Edge trên cùng đoạn 30 giây. MLX Audio còn có thể thử căn văn bản đã biết bằng Qwen3. [Danh sách ForcedAligner](https://github.com/QwenLM/Qwen3-ASR/blob/main/README.md) có tiếng Anh, không có tiếng Việt. | Chỉ thử một nhánh đầu tiên khi cần giọng Anh offline. Chấm nghe ẩn tên, đo thời gian, RAM và sai số căn từ. |

## 5. Thứ tự triển khai và tiêu chí chốt

1. **Chạy được từ bản Git sạch.** Thêm bài kiểm tra xuyên suốt từ storyboard giả lập tới WAV, SRT và props cho hai ngôn ngữ. Sửa SFX, mốc từ, giữ prompt con, lưu đúng lời đọc và QA báo sai. Chạy lại từ checkpoint, không tạo lại cảnh đã khóa.
2. **Tạo đúng kiểu và duyệt được.** Sửa mặc định tỷ lệ, đo mẫu, kiểm tra preset trước khi sinh ảnh, bố trí nhãn và kiểm tra theo sự kiện. Hai mẫu được đề xuất đúng cả sau khi đổi tên. Không tự gán đường đua cho video radar. Ba khung lỗi ở mục 3 phải đạt khi dựng lại, đo thêm các mốc lân cận.
3. **Giảm thời gian sửa.** Đo một lượt ý tưởng 30 giây và một kịch bản sáu cột. Chỉnh một câu, tạo lại một hình, xem trước, xuất hai tỷ lệ và kiểm tra SRT, ảnh bìa, SEO. Ghi thời gian thao tác riêng với thời gian máy chạy. Đối chiếu mục tiêu sửa dưới 20 phút rồi mới quyết định thêm Player hay TTS mới.

### Kiểm chứng đã thực hiện

- 46/46 unittest trên bản Git sạch và thư mục làm việc, 7/7 kiểm tra renderer, TypeScript và cú pháp JavaScript đạt. Có cảnh báo Node về kiểu module. Bài thử SFX độc lập tái hiện lỗi ở bản sạch dù toàn bộ unittest đạt.
- Dùng Playwright với bản sao Studio ở localhost, không có khóa. Kiểm tra trạng thái mặc định, bấm lại preset và kiểm tra trang minh chứng ở 1250 và 390 px. Dựng ba ảnh bằng Chrome cục bộ sau khi trình duyệt đi kèm báo lỗi `spawn -88`.
- Đã đọc 16 hồ sơ cục bộ ở thời điểm khảo sát. Số liệu từng bản chỉ dùng để chẩn đoán. Chưa gọi API sản xuất, chưa tổng hợp giọng hay ảnh mới, chưa dựng lại MP4 toàn phim, chưa xác minh sự kiện lịch sử hoặc hiệu năng mô hình trên máy 16 GB.

Để tái hiện phép thử đoạn đen, chạy trong thư mục gốc với FFmpeg có sẵn.

```bash
qa_dir="$(mktemp -d)"
ffmpeg -v error -f lavfi -i testsrc2=s=320x180:r=30:d=16 \
  -f lavfi -i color=c=black:s=320x180:r=30:d=8 \
  -filter_complex '[0:v][1:v]concat=n=2:v=1:a=0[v]' -map '[v]' \
  -c:v libx264 -preset veryfast "$qa_dir/black-tail.mp4"
.venv/bin/python -c 'from pathlib import Path
from sys import argv
from backend.services.visual_review import render_self_qa
print(render_self_qa(Path(argv[1]), 6))' "$qa_dir/black-tail.mp4"
ffmpeg -hide_banner -nostats -i "$qa_dir/black-tail.mp4" \
  -vf 'blackdetect=d=1:pix_th=0.1,freezedetect=n=-60dB:d=2' -an -f null -
```

Trên bản khảo sát, FFmpeg tìm thấy đen và đứng hình từ giây 16. Phép kiểm tra pixel kết luận đạt. Bảng ảnh Vision lấy đều toàn phim gồm giây 18 và 22, nhưng việc tạo bảng ảnh không tự kiểm tra nội dung của các khung đó.
