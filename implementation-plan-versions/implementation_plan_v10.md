# V10 · Làm lại hình minh họa và căn nhịp theo giọng đọc

**Đã triển khai phần dùng chung và dựng thử. Còn cần nghiệm thu nghệ thuật và độ chính xác từng từ.** Mốc nghiệm thu đầu tiên là bản thử 24,04 giây gồm 1.1 và 1.2. Giữ bản gốc để so sánh. Chỉ dựng tiếp khi người xem nhận ra chuyện gì đang xảy ra ngay cả khi tắt tiếng.

## Kết quả kiểm tra bản xuất

File `video-result/video_16x9 (1).mp4` trùng từng byte với `exports/video_16x9.mp4` của dự án `20261222-161226-bd6610`. Đầu vào trùng [kịch bản mẫu](../docs/sample-storyboard-uss-indianapolis.md). Video 1920 × 1080, 30 hình/giây, 2.464 khung hình. Thời lượng âm thanh 82,17 giây. Hai luồng bắt đầu cùng lúc và chênh thời lượng khoảng 37 mili giây.

- **Hình.** Dự án lưu `visual_provider=svg_2d`. Hàm `_resolve_provider_order` bỏ qua các mô hình sinh ảnh ở chế độ này. Cả 6 cảnh minh họa dùng `ollama_2d_vector`, chiếm 67,89 giây (82,6%). Qwen viết lệnh vẽ vài mảng màu. 12 đoạn hình chỉ dùng 7 tệp. Các cảnh 1.1, 1.2, 1.4, 1.5 và 1.8 đều lặp lại cùng một ảnh trong hai phần của từng cảnh. PNG nguồn 1.5 có đúng một giá trị RGB (10, 10, 42) trên toàn ảnh. Phụ đề và hiệu ứng được ghép sau.
- **Chỉ dẫn vẽ.** Ba cảnh 1.1, 1.2 và 1.4 có cùng 320 ký tự mô tả phong cách, thiếu chủ thể và hành động. 1.5 thiếu vây trắng. 1.6 và 1.8 nhắc cá mập trắng lớn, sai loài so với kịch bản. Mô tả chung còn áp bầu trời đêm cho cả cảnh ban ngày. Đổi riêng nguồn ảnh vẫn có thể tái sử dụng ảnh cũ hoặc vẽ sai nội dung.
- **Giọng.** Đối chiếu dạng sóng từng MP3 với âm thanh giải mã từ MP4 ở 16 kHz bằng tương quan chéo. Cả 8 đỉnh đều ở đầu cảnh cộng 0,25 giây đúng theo bộ trộn, hệ số tương quan 0,75–0,97. Giữ vị trí ghép hiện tại. Dịch cả đường tiếng sẽ làm lệch những đoạn đang đúng.
- **Nhịp trong cảnh.** Cả 317 mốc từ của VieNeu được đánh dấu `estimated`. Phụ đề chia theo độ dài chữ. Tiếng nổ đặt theo phần trăm thời lượng cảnh, trang nhật ký theo số khung hình. Mỗi phần đang chạy theo một cách tính riêng.
- **Kiểm duyệt.** Kiểm tra kỹ thuật đạt. Kiểm tra hình ảnh sau khi xuất báo 60 điểm, yêu cầu sửa 6 cảnh, dự án ở trạng thái `needs_review`. Cần phát hiện sớm để tránh đợi render toàn phim.

## Xem lại tám cảnh

Thời gian tính từ đầu MP4, đơn vị giây. Mốc lời đọc là ước lượng từ nghe lại và các khoảng nghỉ trên sóng âm. Cần đo lại nếu thay giọng.

| Cảnh và khoảng thời gian | Lỗi quan sát được | Cách dựng đề xuất |
|---|---|---|
| 1.1 · 0–11,50 | Chỉ thấy sóng tối. “Giữa vùng biển” lên phụ đề lúc 2,40, giọng khoảng 3,24. Nổ lúc 2,88, trước “hai quả ngư lôi” khoảng 5,19. | Toàn cảnh tàu giữa đêm. Cho hai vệt bọt lao vào mạn từ cụm “hai quả ngư lôi”. Chớp lửa, rung nhẹ và tiếng nổ cùng lúc đọc “xé toạc”, sau đó đẩy máy vào mạn tàu. |
| 1.2 · 11,50–24,04 | Mảng chéo tối, thiếu thân tàu, bè và người. | Mặt cắt ngang, máy hạ theo mũi tàu đang chìm rồi hướng lên mặt nước khi nghe “Gần chín trăm thủy thủ”. Thấy bè, áo phao và dầu loang. Bỏ còi và bíp lạc cảnh. |
| 1.3 · 24,04–28,74 | Radar nhận ra được. “No rescue” khác nghĩa với “Không ai biết họ đang ở đâu”. | Giữ Remotion, nền `#081B29`, chấm đơn độc và vòng quét. Bỏ nhãn suy diễn, dùng tiếng Việt nếu cần nhãn. |
| 1.4 · 28,74–36,64 | Thiếu người và ánh bình minh. | Mặt trời đỏ, cận gương mặt thủy thủ mặc áo phao dính dầu, chuyển nét theo ánh mắt xuống nước. |
| 1.5 · 36,64–49,02 | Nền một màu suốt 12,38 giây. | Từ trên cao thấy bóng cá và vây ngực dài quanh nhóm người. Hạ máy ngang mặt nước khi nghe “Mép vây”, nhìn rõ chóp trắng của cá mập đầu trắng đại dương. |
| 1.6 · 49,02–62,69 | Hai ảnh gần như trống. Lịch đổi ảnh ở 55,80, trước câu cứu hộ khoảng 2,84 giây. | Theo cá dưới chân người bơi rồi hòa sang PBY Catalina, đưa tiếng động cơ vào khoảng 58,64 theo “Khi tàu cứu hộ”. Duyệt sự khác biệt giữa lời và cột hình trước khi đổi nội dung. |
| 1.7 · 62,69–72,27 | Chữ bắt đầu hiện khoảng 63,1. Câu đã hiện hết trước khi giọng bắt đầu đọc trích dẫn ở khoảng 69,27. | Giới thiệu Cousteau trên giấy `#F2EAD3`. Khi nghe “Đây là loài…”, hiện chữ theo từng cụm, giữ nguyên văn trích dẫn. Gạch chân `#C93B2B` và phát tiếng bút khi kết câu. |
| 1.8 · 72,27–82,17 | Không thấy Calypso. “con tàu nghiên cứu bằng gỗ” lên phụ đề ở 74,32 khi đang đọc năm 1956, giọng vào khoảng 75,49. | Lia theo tàu trắng treo cờ Pháp. Thấy giàn quan sát và bóng vây dưới mũi khi kết lời. Căn lại phụ đề theo tiếng. |

## Thứ tự thực hiện

### 1. Chặn ảnh lỗi trước khi dựng và thử một ảnh khó

- Tạo bản nháp riêng. Giữ nguyên mã cảnh, thứ tự, kịch bản, tệp giọng và các ảnh người dùng đã khóa. Giữ Qwen cho việc phân tích văn bản. Giới hạn SVG tự sinh ở bản phác thảo. Giữ đồ họa viết bằng mã cho radar và sổ tay.
- Trong `storyboard_table.py::_assemble` và `llm_director.py::schedule_sub_shots`, lấy chủ thể, hành động, góc máy, thời điểm và cụm lời tương ứng từ hàng gốc. Chỉ nối phong cách sau khi đủ nội dung. Nếu mô hình bỏ sót, dùng lại cột hình gốc. Phát hiện chỉ dẫn trùng giữa các hành động khác nhau. Tách đặc điểm cần giữ xuyên cảnh khỏi ánh sáng theo từng cảnh.
- Dùng cảnh 1.1 để thử nguồn ảnh. Chọn một ảnh minh họa có quyền sử dụng hoặc thử MFLUX cục bộ sau khi có trọng số. Máy mới phát hiện lệnh MFLUX, chưa xác nhận có trọng số hay sinh được ảnh. Thử từng ảnh một, đo thời gian và bộ nhớ. Chỉ thử API ảnh khi người dùng chọn dịch vụ và ngân sách. Không tự chuyển dịch vụ tính phí.
- Ví dụ chỉ dẫn ảnh nền 1.1 dùng cho bản thử

  > Wide elevated view of the USS Indianapolis, a WWII heavy cruiser at midnight on the Philippine Sea. The long steel hull crosses the frame diagonally. Separate the gun turrets and superstructure from the dark sky with cool moonlight. Leave open water in the lower left for two incoming torpedo wakes. Hand-painted 2D documentary illustration, readable silhouette, no text, no explosion yet.

  Đặt vệt bọt, chớp lửa, khói và rung máy thành lớp riêng để điều khiển theo lời. Đối chiếu hình dáng tàu với tư liệu được duyệt và so bảng màu với video mẫu.
- Trong `visual_engine.py` và `pipeline.py::_artwork`, khi thiếu nguồn đạt yêu cầu, dừng ở cảnh lỗi, cho phép thay ảnh hoặc thử lại. Khi tra ảnh đã lưu, cần so khớp nguồn, mô hình, mô tả đầy đủ, phong cách, ảnh tham chiếu và tỉ lệ. Kiểm tra cả đường dẫn ảnh cũ khi đổi nguồn. Không âm thầm tái dùng bản SVG.
- Loại ảnh một màu trước khi ghép chữ. Cảnh quá tối, gần trùng hoặc thiếu chủ thể cần xem lại qua ảnh nhỏ và khung đầu, giữa, cuối. Đánh giá chủ thể bằng mắt hoặc mô hình thị giác nếu có. Không loại mọi cảnh đêm chỉ dựa trên độ sáng.

### 2. Căn một lần trên giọng rồi dùng chung cho hình, chữ và tiếng động

- Trong `voice_engine.py`, tách bản hiển thị và bản đưa vào giọng đọc. Bỏ dấu Markdown khi phát âm, kiểm tra ngày tháng, USS Indianapolis, tên khoa học, tên riêng và chỗ ngắt “Nhật Bản”. Chỉ thu lại đoạn đọc sai. Giữ nguyên lời trích dẫn. Không ép giọng dài tới 120 giây bằng cách kéo âm.
- Ưu tiên mốc thật của máy đọc nếu có. Với tệp VieNeu đã tạo, thử MLX Whisper cục bộ có mốc từ rồi khớp ngược với kịch bản gốc, kể cả cách đọc số. Nếu độ tin cậy thấp, căn theo cụm nói và khoảng nghỉ hoặc tạo giọng từng câu rồi đo độ dài. Đánh dấu chỗ cần duyệt, tắt tô sáng từng từ ở đoạn chưa chắc chắn.
- Lưu thời điểm đầu và cuối từng cụm, nguồn và độ tin cậy. Cộng khoảng đệm giọng đúng một lần. Dùng chung cho phụ đề trong video, SRT, chuyển hình, `sfx_engine.py` và `VintageJournalShot.tsx`. Giảm tiếng nền khi có giọng. Kiểm tra khả năng đọc trên điện thoại, tối đa hai dòng, tránh ngắt giữa tên riêng.

### 3. Nghiệm thu theo từng bước

1. Dựng thử 1.1–1.2 với âm thanh gốc. Tắt tiếng và ẩn phụ đề vẫn nhận ra tàu, hai vệt ngư lôi, vụ nổ, tàu chìm, người và bè. Bật lại tiếng để duyệt nhịp. Nếu sai chủ thể, sửa ảnh trước khi thử tiếp.
2. Duyệt riêng 1.5 để kiểm tra đúng loài và 1.7 để kiểm tra trích dẫn. Hoàn thành các cảnh còn lại khi các thử nghiệm đạt. Dùng lại tài sản đã duyệt, tránh tạo lại cả phim khi một cảnh lỗi.
3. Đề xuất kiểm tra ít nhất 20 mốc lời trải đều 8 cảnh. Ít nhất 90% lệch không quá 0,20 giây, không mốc nào quá 0,40 giây. Nghe riêng vụ nổ, cứu hộ và câu trích dẫn. Không còn ảnh một màu, cảnh thiếu chủ thể hay ảnh lặp ngoài chủ ý. Mọi cảnh có nguồn ảnh rõ ràng.
4. Bổ sung kiểm thử hồi quy cho ảnh đơn sắc 1.5, chỉ dẫn trùng, đổi nguồn ảnh, khoảng đệm 0,25 giây, năm 1956, nhịp chữ 1.7 và giới hạn xuất bản khi còn lỗi. Chạy kiểm thử Python, TypeScript, xem lại bản nháp rồi mới xuất 1080p và kiểm tra MP4 cuối.

Phạm vi kiểm tra lần này là chất lượng bản dựng. Các số liệu lịch sử, phát biểu gán cho Cousteau và chi tiết cứu hộ cần đối chiếu nguồn trước khi phát hành.


## Cập nhật ngày 23/12/2026 theo ưu tiên dùng lại cho nhiều kịch bản

Mục tiêu là tránh sửa mã và tránh tạo tranh mới mỗi khi đổi chủ đề. Phần mềm lấy từ khóa hình, cụm lời đánh dấu chuyển cảnh và điểm phát hiệu ứng trong lượt phân tích văn bản. Các ví dụ ở bảng trên chỉ là dữ liệu kiểm tra. Không dùng mã cảnh, tên nhân vật hay câu thoại riêng của phim để chọn thời gian.

1. Mặc định dùng kho ảnh máy. Tùy chọn Openverse chỉ gửi từ khóa khi thiếu tư liệu phù hợp. Lưu tệp gốc nhận được cùng nguồn, dùng lại cho kịch bản khác và tỉ lệ khác. Không tự gọi dịch vụ sinh ảnh khi tìm tư liệu hoặc xuất video.
2. Đối chiếu từ khóa với tên tệp hoặc tiêu đề, loại ảnh thiếu dữ liệu hoặc gần đơn sắc trước khi ghép phụ đề. Tạm dừng ở ảnh cần duyệt. Người làm phim có thể sửa từ khóa, tìm lại hay nhập ảnh riêng cho một đoạn. Giữ giọng và hình đã chọn ở đoạn khác.
3. Dùng thời điểm phát âm có sẵn hoặc đo khoảng nghỉ trên đường giọng riêng. Dò cụm lời được chỉ định trong kịch bản. Phụ đề, chuyển ảnh và các hiệu ứng được hỗ trợ lấy cùng mốc cục bộ. Nếu không tìm được cụm, áp dụng cách chia cảnh dự phòng.
4. Kiểm tra với hai kịch bản độc lập về điện mặt trời và gấu trúc đỏ. Chặn gọi mô hình tạo ảnh, kiểm tra dùng lại tư liệu khi không có mạng, kiểm tra ảnh đơn sắc sau cắt dọc. Bản dựng thử phim biển dùng bốn tranh đã tạo và các mốc cụm lời được đánh dấu thủ công trong bản sao.

Chưa có kiểm chứng tự động rằng ảnh đúng mọi chi tiết kịch bản. Chưa đạt nghiệm thu căn từng từ trên 20 mốc và chưa dựng lại toàn bộ phim mẫu. Tư liệu lưu trữ không bảo đảm đồng nhất nét vẽ giữa các cảnh. Xem hướng dẫn sử dụng trong README.
