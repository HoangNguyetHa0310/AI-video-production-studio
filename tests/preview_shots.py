"""Isolated local fixture for the Playwright shot-controls check."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock

import uvicorn

from backend import config
from backend.models import Project, Shot, VisualBeat


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        # Redirect storage before importing either the pipeline or FastAPI.
        config.PROJECTS_DIR = Path(directory)
        from backend import main

        main.check_llm_status = AsyncMock(return_value={"online": False})
        main.save_project(Project(
            id="ui-fixture", title="Kiểm tra nguồn hình", status="assets_ready",
            visual_notice="Chưa có khóa tạo ảnh. Dùng vector 2D.",
            shots=[
                Shot(shot_id="1.5", status="ready", narration_en="The street lights came on.",
                     review_notes=["Kiểm tra nguồn hình cảnh 1.5."], narration_vi="Những ngọn đèn đường bật sáng.", duration_sec=12,
                     beats=[VisualBeat(at_sec=4, framing="medium"),
                            VisualBeat(at_sec=8, framing="close", cut=False)]),
                Shot(shot_id="1.6", shot_type="motion_graphic"),
            ],
        ))
        main.save_project(Project(
            id="delete-fixture", title="Bản nháp <kiểm tra> & tên dự án rất dài trên màn hình điện thoại",
            status="completed",
        ))
        uvicorn.run(main.app, host="127.0.0.1", port=18927)
