---
name: motion-design-principles
description: Apply Disney's 12 principles of animation, timing/easing curves, stagger choreography, and motion weight classes when building Remotion components and motion graphics.
---

# 12 Nguyên tắc Hoạt hình & Chuyển động UI (Motion Design Skill)

Áp dụng khi thiết kế hoặc chỉnh sửa các component đồ họa chuyển động trong `renderer/components/` (`ExplainerCardShot`, `StarTrailRace`, `NavalRadarMapShot`, `VintageJournalShot`, `DataInfographicShot`, `CaptionsOverlay`).

## 1. Các nguyên tắc cốt lõi áp dụng cho Video Motion Graphic
- **Slow In & Slow Out (Easing):** Không bao giờ dùng chuyển động tuyến tính (`linear`) cho thẻ UI, chữ hoặc biểu đồ (trừ chuyển động cơ học như quét radar hoặc cuộn nền sao liên tục). Dùng `spring({ fps, frame, config })` hoặc `Easing.bezier(0.22, 1, 0.36, 1)` (ease-out mạnh khi vào, ease-in khi ra).
- **Anticipation & Follow-Through:** Trước khi một con số hoặc sự kiện lớn bùng nổ (ví dụ vượt ngôi trong `StarTrailRace`), tạo nhịp nén ngắn (scale 0.96 hoặc sáng nhẹ 3–5 frame) rồi bật ra có độ đàn hồi (`damping: 12–16`) kèm shockwave/glow tắt dần.
- **Staging (Tập trung thị giác):** Tại mỗi khoảnh khắc chỉ có **1 điểm sáng/tiêu điểm chính**. Làm mờ nhẹ hoặc hạ độ tương phản phần phụ khi làm nổi bật từ khóa/số liệu.
- **Secondary Action:** Lớp nền luôn có chuyển động vi mô tinh tế (sao trôi, hạt bụi sáng, ánh sáng thở nhẹ) để khung hình không bao giờ chết, nhưng biên độ phải nhỏ để không tranh chấp với chữ chính.
- **Exaggeration có kiểm soát:** Dùng cho biểu đồ tăng vọt, cảnh báo đỏ, highlight từ khóa trong phụ đề.

## 2. Nhịp điệu & Trọng lượng chuyển động (Weight Classes)
Chọn cấu hình `spring` theo phong cách `StylePreset`:
- **Documentary / Nghiêm túc (`dark_documentary_2d`):** Nặng, đầm, ít nảy — `damping: 22–28, stiffness: 90–120`, vào/ra trong `14–22 frames` (0.45–0.7s @30fps).
- **Explainer UI (`clean_explainer_ui`):** Sắc nét, hiện đại — `damping: 18–22, stiffness: 160–200`, vào trong `10–14 frames`.
- **Data Race / Shorts tốc độ cao (`star_trail_race`):** Giàu năng lượng, đàn hồi nhẹ — `damping: 13–16, stiffness: 210–260`, vào trong `8–12 frames`.

## 3. Quy tắc Stagger 1/3 (Choreography)
Khi nhiều thẻ/nhãn xuất hiện nối tiếp (danh sách sự kiện, cột dữ liệu, từ khóa):
- Phần tử tiếp theo bắt đầu khi phần tử trước đã đi được khoảng **1/3 thời lượng vào** (thường cách nhau `4–6 frames` ở 30fps).
- Không để tổng thời gian stagger quá dài gây trễ nhịp lời bình; khóa mốc xuất hiện theo `word_timestamps` hoặc `beat` nhạc nền.
