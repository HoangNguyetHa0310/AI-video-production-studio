import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi import BackgroundTasks, HTTPException

from backend import main
from backend.models import CreateProjectRequest, LineBeat, Project, Shot, UpdateShotRequest, WordTimestamp
from backend.services import line_story, pipeline
from backend.services.storyboard_table import read_table


class LineStoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(pipeline, "PROJECTS_DIR", Path(folder)))
        self.settings = self.enterContext(patch.object(line_story, "get_settings"))
        self.settings.return_value.llm_provider = "ollama"
        self.llm = self.enterContext(patch.object(line_story, "call_llm", new_callable=AsyncMock))
        self.llm.side_effect = RuntimeError("Offline")

    def create(self, text):
        request = CreateProjectRequest(raw_input=text)
        self.assertTrue(request.auto_run_full_pipeline)
        return pipeline.create_project_record(**request.model_dump(exclude={"auto_run_full_pipeline"}))

    async def test_bad_table_is_reported_without_creating_a_job(self):
        row = "2.1\t10s\tHello\tDawn\tWide\tWaves"
        with self.assertRaises(HTTPException) as error:
            await main.api_create_project(CreateProjectRequest(raw_input=row+"\n"+row), BackgroundTasks())
        self.assertEqual(error.exception.status_code, 400)
        self.assertIn("2.1", error.exception.detail)

    async def test_edits_refresh_directions_without_reusing_old_sound(self):
        p = await pipeline.step1_parse_storyboard(self.create("A ship at sea.").id)
        self.assertIn("night_waves", p.shots[0].sfx_tags)
        await main.api_update_shot(p.id, "1.1", UpdateShotRequest(narration_en="She runs through the city."))
        self.assertFalse(pipeline.load_project(p.id).shots[0].line_beats)
        with patch.object(pipeline, "synthesize_voiceover_for_shot", return_value=(2, [])), \
             patch.object(pipeline, "synthesize_sfx_for_shot"), patch.object(pipeline, "_subtitles"):
            shot = (await pipeline.step2_generate_assets(p.id)).shots[0]
        self.assertEqual(shot.line_beats[0].world, "city")
        self.assertEqual(shot.line_beats[0].action, "run")
        self.assertNotIn("night_waves", shot.sfx_tags)

    async def test_script_only_through_to_render_without_any_art_or_director(self):
        raw = "Vì sao ngôi sao trên đỉnh núi vẫn sáng? Anh bước qua rừng thông."
        project = self.create(raw)
        self.assertEqual((project.input_mode, project.visual_provider, project.language), ("script", "line_art", "vi"))
        async def render(pid):
            p = pipeline.load_project(pid)
            self.assertEqual(p.status, "assets_ready")
            self.assertFalse(pipeline.check_artwork(p))
            self.assertEqual(" ".join(s.narration_vi for s in p.shots), raw)
            self.assertEqual([s.line_beats[0].world for s in p.shots], ["peak", "forest"])
            self.assertEqual(p.shots[0].line_beats[0].symbol, "question")
            self.assertEqual(p.shots[1].line_beats[0].action, "walk")
            self.assertTrue(all(s.status == "ready" and s.scene_template == "line_art"
                                and not s.image_url and not s.sub_shots for s in p.shots))
            p.status = "completed"
            return p

        with patch.object(pipeline, "build_storyboard_from_input", side_effect=AssertionError("rewrote script")), \
             patch.object(pipeline, "select_art", side_effect=AssertionError("asked for library")), \
             patch.object(pipeline, "generate_visual_for_shot", side_effect=AssertionError("spent on art")), \
             patch.object(pipeline, "synthesize_voiceover_for_shot", return_value=(2, [])), \
             patch.object(pipeline, "synthesize_sfx_for_shot"), \
             patch.object(pipeline, "_subtitles"), \
             patch.object(pipeline, "step3_render_video", side_effect=render) as export:
            finished = await pipeline.run_full_production_pipeline(project.id)
        self.assertEqual(finished.status, "completed", finished.progress_message)
        export.assert_awaited_once_with(project.id)

    async def test_other_language_and_topic_do_not_require_a_custom_template(self):
        self.settings.return_value.llm_provider = "nhubcode"
        p = self.create("A rocket lifts off. The planet glows. A camera captures the view.")
        self.assertEqual(p.language, "en")
        p = await pipeline.step1_parse_storyboard(p.id)
        self.llm.assert_not_awaited()
        self.assertEqual([s.line_beats[0].subject for s in p.shots[:2]], ["rocket", "planet"])
        self.assertEqual([s.line_beats[0].world for s in p.shots[:2]], ["space", "space"])
        if line_story.symbols():
            beat = pipeline.composition_props(p)["shots"][2]["line_beats"][0]
            self.assertEqual(beat["symbol"], "camera")
            self.assertTrue(beat["nodes"])

    async def test_table_preserves_ids_narration_and_authored_graphics(self):
        raw = Path("docs/sample-storyboard-uss-indianapolis.md").read_text()
        p = await pipeline.step1_parse_storyboard(self.create(raw).id)
        rows = read_table(raw)[1]
        self.assertEqual([(s.shot_id,s.narration_vi) for s in p.shots], [(r[0],r[2]) for r in rows])
        self.assertEqual(p.shots[0].line_beats[0].subject, "ship")
        self.assertEqual(p.shots[2].motion_graphic.bg_color, "#081B29")
        self.assertEqual(p.shots[6].motion_graphic.accent_color, "#C93B2B")
        self.assertIn(p.shots[6].motion_graphic.quote_text, rows[6][2])
        self.assertTrue(all(s.line_beats or s.shot_type == "motion_graphic" for s in p.shots))
        self.llm.assert_awaited_once()  # one failure disables retries for the remaining batches

    async def test_local_model_cannot_rewrite_spoken_text_or_inject_drawings(self):
        self.llm.side_effect = None
        self.llm.return_value = json.dumps({"0": {"world":"city", "action":"sit", "subject":"invalid",
                                                  "symbol":"<script>", "narration_en":"changed"}})
        p = await pipeline.step1_parse_storyboard(self.create("Dr. Lane thinks about love.").id)
        self.assertEqual(len(p.shots), 1)
        self.assertEqual(p.shots[0].narration_en,"Dr. Lane thinks about love.")
        b = p.shots[0].line_beats[0]
        self.assertEqual((b.world,b.action,b.subject,b.symbol), ("city","sit","person","heart"))

    def test_real_word_clock_takes_precedence_and_uses_local_time(self):
        shot = Shot(shot_id="A7", narration_en="She runs then stops.", start_sec=40, duration_sec=10,
                    word_timestamps=[WordTimestamp(word=w,start_ms=t,end_ms=t+100)
                                     for w,t in zip(["She","runs","then","stops"], [200,450,1200,1444])],
                    line_beats=[LineBeat(world="city", action="run", subject="person", word_index=0),
                                LineBeat(world="city", action="sad", subject="person", word_index=2)])
        self.assertEqual([b["at_sec"] for b in line_story.render_beats(shot,"en")], [0,1.2])
        shot.word_timestamps.clear()
        self.assertEqual(line_story.render_beats(shot,"en")[1]["at_sec"], 5)

    async def test_waiting_projects_remain_visible_to_polling(self):
        p = self.create("A short story.")
        lock = asyncio.Lock()
        with patch.object(pipeline, "_RENDER_LOCK", lock), patch.object(pipeline, "_step3_render_video_unlocked"):
            async with lock:
                task = asyncio.create_task(pipeline.step3_render_video(p.id))
                await asyncio.sleep(0)
                self.assertEqual(pipeline.load_project(p.id).status, "rendering")
            await task

    def test_render_progress_is_saved_and_failures_propagate(self):
        p = Project(id="render", title="Demo", progress_percent=80)
        pipeline._render_frames([sys.executable, "-c", "print('Rendered 20/40')"], p)
        self.assertEqual(pipeline.load_project(p.id).progress_percent, 87)
        with self.assertRaisesRegex(RuntimeError, "broken"):
            pipeline._render_frames([sys.executable, "-c", "raise RuntimeError('broken')"], p)
