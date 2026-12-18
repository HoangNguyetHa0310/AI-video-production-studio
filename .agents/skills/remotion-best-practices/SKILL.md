---
name: remotion-best-practices
description: Follow official Remotion best practices for deterministic frame-driven animation, video-first layout, composition structure, and reliable macOS rendering in Video AI Studio.
---

# Quy chuẩn Lập trình Remotion (Remotion Best Practices)

Áp dụng cho mọi thay đổi trong `renderer/` (`DocumentaryVideo.tsx`, `Root.tsx`, `camera.ts`, `captions.ts`, `renderer/components/*.tsx`).

## 1. Bắt buộc Video-First & Deterministic (Không Flicker)
- **Mọi chuyển động phải suy ra thuần túy từ `useCurrentFrame()` và `useVideoConfig()`:** Tuyệt đối KHÔNG dùng CSS `transition`, CSS `@keyframes`, `requestAnimationFrame`, `Date.now()`, hoặc `Math.random()` trực tiếp khi render.
- **Seeded randomness:** Mọi vị trí hạt, ngôi sao hoặc rung máy phải dùng hàm hash xác định từ `shot_id` / index (như `seedFromString()` trong `renderer/camera.ts`).
- **Clamp ngoại suy:** Luôn đặt `{ extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }` khi gọi `interpolate()` để tránh giá trị âm hoặc vượt khung hình ở các frame biên.

## 2. Thiết kế cho màn hình Video (1920×1080 & 1080×1920)
- **Cỡ chữ đọc được trên điện thoại:** Không dùng cỡ chữ web nhỏ (`12–16px`). Trên 1080p: tiêu đề chính `56–92px`, tiêu đề phụ/nhãn `28–42px`, chú thích tối thiểu `22px`, luôn có nền tương phản cao hoặc bóng đổ (`textShadow`).
- **Safe Area cho Shorts (`9:16`):** Chừa lề trên `>= 140px`, lề dưới `>= 260px` (tránh giao diện nút bấm YouTube Shorts / TikTok che phụ đề hoặc HUD), lề phải `>= 96px`.
- **Tránh đè chữ (Zero Overlap):** Mọi nhãn động (như bảng xếp hạng, mini-chart, phụ đề) phải có vùng tọa độ tách biệt hoặc thuật toán đẩy khoảng cách tối thiểu (`minGapY`) và kiểm chứng lại bằng `remotion still` / Vision Self-QA.

## 3. Cấu trúc Composition & Media
- Dùng `<Series>` / `<Sequence from={...} durationInFrames={...}>` để tách biệt hệ tọa độ frame nội bộ từng cảnh và từng `SubShot`.
- Dùng `<Img>` (từ `remotion`) thay vì `<img>` thuần và `<OffthreadVideo>` thay cho `<video>` để Remotion chờ tải ảnh/frame hoàn tất trước khi chụp khung hình.
- Tính thời lượng động qua `calculateMetadata` trong `renderer/Root.tsx` thay vì hardcode `durationInFrames`.

## 4. Kiểm tra & Render ổn định trên macOS
- Sau mỗi lần sửa `renderer/`, luôn chạy `npx tsc --noEmit` và `npm run test:renderer`.
- Render kiểm thử 1 frame nhanh: `npx remotion still renderer/index.ts <CompositionId> <out.png> --frame=<N> --browser-executable="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`.
