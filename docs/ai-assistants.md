# Sử dụng AI trong repository

`AGENTS.md` chứa bối cảnh và quy tắc chung của dự án. `CLAUDE.md` hướng Claude Code đến các quy tắc này; mở công cụ tại thư mục gốc repository để nó tìm được hướng dẫn dự án.

Skill `.agents/skills/video-storyboard-review/SKILL.md` hỗ trợ rà soát và phát triển storyboard. Trong Codex có hỗ trợ skill theo repository, yêu cầu dùng `$video-storyboard-review` hoặc mô tả công việc cần làm. Nếu công cụ chưa nhận skill, mở lại phiên hoặc yêu cầu AI đọc trực tiếp đường dẫn trên.

Claude Code có agent chỉ đọc `.claude/agents/storyboard-reviewer.md`. Có thể yêu cầu: “Dùng storyboard-reviewer rà soát kịch bản trong docs/sample-storyboard-uss-indianapolis.md”. Với công cụ AI khác, yêu cầu nó đọc `AGENTS.md` và file skill tương ứng trước khi làm việc.

Ví dụ yêu cầu: “Kiểm tra tính liên tục giữa các cảnh, giữ nguyên mã cảnh và màu, chỉ ra chi tiết lịch sử cần xác minh.” Agent rà soát không tự kiểm chứng thông tin lịch sử hay chất lượng video đã render nếu không được cung cấp bằng chứng và công cụ phù hợp.

Không đưa khóa API hoặc nội dung `.env` vào hội thoại hay file hướng dẫn. Thư mục `projects/` là dữ liệu cục bộ và không được Git sao lưu; hãy tự sao lưu nếu cần.
