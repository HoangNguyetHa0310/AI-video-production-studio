from __future__ import annotations

import asyncio
import sys
sys.path.insert(0, "/Users/hoangpv/Project/video-ai")
from backend.config import DOCS_DIR
from backend.services.pipeline import (
    create_project_record,
    step1_parse_storyboard,
    step2_generate_assets,
    step3_render_video,
)


async def main() -> None:
    sample_text = (DOCS_DIR / "sample-storyboard-uss-indianapolis.md").read_text(encoding="utf-8")
    proj = create_project_record(
        raw_input=sample_text,
        input_mode="script",
        aspect_ratio="16:9",
        voice_id="en-US-ChristopherNeural",
        visual_style="dark_historical_2d",
        visual_provider="auto",
        subtitles_enabled=True,
    )
    print(f"[1/3] Created project {proj.id}. Parsing storyboard via Claude API...")
    proj = await step1_parse_storyboard(proj.id)
    print(f"      -> Title: {proj.title} ({len(proj.shots)} shots)")
    for s in proj.shots:
        print(f"         Shot {s.shot_id} [{s.shot_type} | {s.camera_motion}]: {s.narration_en[:75]}...")

    print("[2/3] Generating English voiceovers, word timestamps, 2D illustrations & SFX...")
    proj = await step2_generate_assets(proj.id)
    print(f"      -> Total duration: {proj.total_duration_sec}s")
    for s in proj.shots:
        print(f"         Shot {s.shot_id}: dur={s.duration_sec}s, visual={s.visual_source}, words={len(s.word_timestamps)}")

    print("[3/3] Rendering 16:9 1080p MP4 via Remotion + FFmpeg Master Audio Mix...")
    proj = await step3_render_video(proj.id, aspect_ratio="16:9", subtitles_enabled=True)
    print("      -> COMPLETED 16:9:", proj.outputs)


if __name__ == "__main__":
    asyncio.run(main())
