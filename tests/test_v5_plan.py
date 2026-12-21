from __future__ import annotations

import unittest

from backend.models import DataRaceEntity, DataRaceKeyframe, DataRaceSpec, MotionGraphicSpec, Shot
from backend.services.llm_director import build_director_system_prompt, recommended_shot_count
from backend.services.pipeline import _normalize_data_race_continuity
from backend.services.voice_engine import get_available_voices, get_spoken_narration


class V5PlanTests(unittest.TestCase):
    def test_spoken_narration_follows_language(self) -> None:
        shot = Shot(
            shot_id="1.1",
            narration_vi="Một cuộc chiến công nghệ đang diễn ra.",
            narration_en="A technology war is underway.",
        )
        self.assertEqual(get_spoken_narration(shot, "vi"), "Một cuộc chiến công nghệ đang diễn ra.")
        self.assertEqual(get_spoken_narration(shot, "en"), "A technology war is underway.")

    def test_30s_quick_test_shot_count(self) -> None:
        self.assertEqual(recommended_shot_count(30), (2, 4))

    def test_director_system_prompt_is_language_aware(self) -> None:
        vi_prompt = build_director_system_prompt("vi")
        en_prompt = build_director_system_prompt("en")
        self.assertIn("Vietnamese", vi_prompt)
        self.assertNotIn("American Documentary English", vi_prompt)
        self.assertIn("American Documentary English", en_prompt)

    def test_data_race_continuity_and_localization(self) -> None:
        entities = [
            DataRaceEntity(id="openai", name="GPT-4o", org="OpenAI", color="#10B981"),
            DataRaceEntity(id="google", name="Gemini 2.5 Pro", org="Google", color="#3B82F6"),
        ]
        shots = [
            Shot(
                shot_id="1.1",
                shot_type="motion_graphic",
                motion_graphic=MotionGraphicSpec(
                    template="star_trail_race",
                    data_race=DataRaceSpec(
                        entities=entities,
                        keyframes=[DataRaceKeyframe(at_sec=0, leader_id="openai", lead_changes=0)],
                    ),
                ),
            ),
            Shot(
                shot_id="1.2",
                shot_type="motion_graphic",
                motion_graphic=MotionGraphicSpec(
                    template="star_trail_race",
                    data_race=DataRaceSpec(
                        entities=entities,
                        keyframes=[DataRaceKeyframe(at_sec=0, leader_id="google", lead_changes=0)],
                    ),
                ),
            ),
            Shot(
                shot_id="1.3",
                shot_type="motion_graphic",
                motion_graphic=MotionGraphicSpec(
                    template="star_trail_race",
                    data_race=DataRaceSpec(
                        entities=entities,
                        keyframes=[DataRaceKeyframe(at_sec=0, leader_id="openai", lead_changes=0)],
                    ),
                ),
            ),
        ]
        _normalize_data_race_continuity(shots, "vi")
        self.assertEqual(shots[0].motion_graphic.data_race.mode, "intro")
        self.assertEqual(shots[2].motion_graphic.data_race.mode, "outro")
        self.assertEqual(shots[0].motion_graphic.data_race.change_label, "Đổi ngôi")
        self.assertEqual(shots[1].motion_graphic.data_race.keyframes[0].lead_changes, 1)
        self.assertEqual(shots[1].motion_graphic.data_race.keyframes[0].event_type, "overtake")
        self.assertEqual(shots[2].motion_graphic.data_race.keyframes[0].lead_changes, 2)

    def test_available_voices_include_vieneu_local_provider(self) -> None:
        voices = get_available_voices()
        vieneu = next((v for v in voices if v["id"] == "vieneu:default"), None)
        self.assertIsNotNone(vieneu)
        self.assertEqual(vieneu["language"], "vi")
        self.assertEqual(vieneu["provider"], "vieneu")
        self.assertIn("available", vieneu)

    def test_data_race_global_keyframe_timestamps_remapped_to_local(self) -> None:
        entities = [
            DataRaceEntity(id="claude", name="Claude 3.5", org="Anthropic", color="#F97316"),
            DataRaceEntity(id="gemini", name="Gemini 2.5 Pro", org="Google", color="#3B82F6"),
        ]
        shot = Shot(
            shot_id="1.3",
            duration_sec=17.0,
            shot_type="motion_graphic",
            motion_graphic=MotionGraphicSpec(
                template="star_trail_race",
                data_race=DataRaceSpec(
                    entities=entities,
                    keyframes=[
                        DataRaceKeyframe(at_sec=15.0, leader_id="claude"),
                        DataRaceKeyframe(at_sec=19.5, leader_id="gemini"),
                        DataRaceKeyframe(at_sec=21.5, leader_id="gemini"),
                    ],
                ),
            ),
        )
        _normalize_data_race_continuity([shot], "vi")
        kfs = shot.motion_graphic.data_race.keyframes
        self.assertEqual(kfs[0].at_sec, 0.0)
        self.assertGreater(kfs[1].at_sec, 5.0)
        self.assertLessEqual(kfs[2].at_sec, 17.0)


if __name__ == "__main__":
    unittest.main()
