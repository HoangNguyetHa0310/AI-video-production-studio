from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

SceneTemplate = Literal[
    "none", "cretaceous_coast", "parallax_city_walk", "signal_network", "control_room", "orbital_system",
]


class SceneContent(BaseModel):
    accent: str = Field(default="#67D4CB", pattern=r"^#[0-9a-fA-F]{6}$")
    lighting: Literal["day", "dusk", "night"] = "night"
    speed: float = Field(default=1, ge=0.5, le=2, allow_inf_nan=False)
    count: int = Field(default=3, ge=1, le=6)
    action: Literal["steady", "opening", "closing"] = "steady"
    labels: list[str] = Field(default_factory=list, max_length=6)


class TimelineEvent(BaseModel):
    date: str = Field(min_length=1, max_length=36)
    label: str = Field(min_length=1, max_length=96)


class DataRaceEntity(BaseModel):
    id: str = Field(min_length=1, max_length=48)
    name: str = Field(min_length=1, max_length=48)
    org: str = Field(default="", max_length=48)
    color: str = Field(default="#38BDF8", pattern=r"^#[0-9a-fA-F]{6}$")


class DataRaceKeyframe(BaseModel):
    at_sec: float = Field(ge=0.0, allow_inf_nan=False)
    source_sec: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    source: str = ""
    sources: dict[str, str] = Field(default_factory=dict)
    unit: str = ""
    date_label: str = ""
    period_label: str = ""
    scores: dict[str, float] = Field(default_factory=dict)
    leader_id: str = ""
    lead_changes: int = Field(default=0, ge=0)
    event_type: Literal["none", "overtake", "stock_drop", "red_alert", "intro", "outro"] = "none"
    event_label: str = ""


class DataRaceSpec(BaseModel):
    title: str = ""
    subtitle: str = ""
    metric_label: str = "NO.1 · LEADERBOARD"
    change_label: str = "Lead changes"
    mode: Literal["race", "intro", "outro"] = "race"
    entities: list[DataRaceEntity] = Field(default_factory=list, max_length=16)
    keyframes: list[DataRaceKeyframe] = Field(default_factory=list, max_length=60)


class WordTimestamp(BaseModel):
    word: str
    start_ms: int
    end_ms: int
    source: str = ""


class MotionGraphicSpec(BaseModel):
    template: Literal[
        "naval_radar_map",
        "vintage_journal_quote",
        "data_stat_card",
        "map_focus", "timeline", "quote_card", "network",
        "explainer_card",
        "star_trail_race",
        "none",
    ] = "none"
    bg_color: str = "#081B29"
    accent_color: str = "#C93B2B"
    headline: str = ""
    subheadline: str = ""
    quote_text: str = ""
    attribution: str = ""
    telemetry_label: str = ""
    coordinates: str = ""
    stat_value: str = ""
    events: list[TimelineEvent] = Field(default_factory=list, max_length=6)
    labels: list[str] = Field(default_factory=list, max_length=6)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    data_race: Optional[DataRaceSpec] = None


class VisualBeat(BaseModel):
    """A reframing point inside a shot.

    A still illustration only has the camera rig to carry rhythm. Beats let the
    director decide where the frame should cut or settle, so a 30-second
    narration segment becomes several visual beats instead of one long zoom.
    """

    at_sec: float = 0.0
    framing: Literal["wide", "medium", "close", "extreme_close"] = "wide"
    focus_x: float = 0.5
    focus_y: float = 0.5
    cut: bool = True
    transition_sec: float = 0.9


class SubShot(BaseModel):
    """A timed visual beat/cut inside a parent shot, aligned to narration words."""

    sub_shot_id: str = Field(pattern=r"^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*$", max_length=100)
    start_sec: float = 0.0
    end_sec: float = 4.0
    visual_focus: str = ""
    art_prompt_en: str = ""
    camera_motion: str = "slow_zoom_in"
    shot_type: Literal["2d_cinematic", "motion_graphic"] = "2d_cinematic"
    image_url: Optional[str] = None
    preview_url: Optional[str] = None
    visual_source: str = ""


class StyleDNA(BaseModel):
    """Deep visual grammar extracted from a reference template video."""

    engine_family: Literal["comic_rig_2d", "cinematic_2d", "minimal_explainer", "data_motion"] = "comic_rig_2d"
    recommended_provider: Literal["bouzuu_comic", "line_art", "auto"] = "bouzuu_comic"
    visual_style_key: str = "bouzuu_comic_2d"
    caption_style: Literal["white_box", "dark_glass", "karaoke_pill", "minimal_clean"] = "white_box"
    character_head_scale: float = Field(default=1.0, ge=0.7, le=1.35, allow_inf_nan=False)
    stroke_width: float = Field(default=8.5, ge=2.0, le=14.0, allow_inf_nan=False)
    face_fill: str = Field(default="#ECEFED", pattern=r"^#[0-9a-fA-F]{6}$")
    ink_color: str = Field(default="#111416", pattern=r"^#[0-9a-fA-F]{6}$")
    vignette_strength: float = Field(default=0.65, ge=0.0, le=0.95, allow_inf_nan=False)
    motion_intensity: Literal["calm", "moderate", "dynamic"] = "moderate"
    atmosphere_palette: list[str] = Field(default_factory=list, max_length=6)
    reference_frames: list[str] = Field(default_factory=list, max_length=4)
    vision_summary_vi: str = ""


class StylePreset(BaseModel):
    """Locked visual & pacing blueprint extracted from a reference video or custom spec."""

    id: str
    name: str
    description: str = ""
    visual_mode: Literal["motion_graphic_ui", "2d_documentary", "data_race", "hybrid"] = "hybrid"
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    bg_color: str = "#0B1220"
    text_color: str = "#F8FAFC"
    accent_color: str = "#3B82F6"
    font_family: str = "Inter, sans-serif"
    min_cut_sec: float = Field(default=2.0, ge=0.8, le=6.0)
    max_cut_sec: float = Field(default=7.5, ge=2.0, le=15.0)
    camera_style: Literal["spring_ui", "cinematic_parallax", "hybrid"] = "hybrid"
    music_mood: Literal["tech_explainer", "dark_documentary", "dramatic", "upbeat"] = "dark_documentary"
    voice_id: str = "en-US-ChristopherNeural"
    trim_silence: bool = True
    style_bible_suffix: str = ""
    source_video: str = ""
    locked: bool = True
    measurements: dict[str, float] = Field(default_factory=dict)
    style_dna: StyleDNA = Field(default_factory=StyleDNA)
    created_at: str = ""


ShotCamera = Literal[
    "shake_push_in",
    "split_pan_down_up",
    "topdown_zoom_out",
    "closeup_pan",
    "birdseye_descend",
    "orbital_dissolve",
    "macro_tilt",
    "establishing_pan_right",
    "slow_zoom_in",
]


ShotAtmosphere = Literal[
    "explosion_fire",
    "underwater_abyss",
    "dawn_glare",
    "ocean_sharks",
    "sunny_ocean",
    "dust_motes",
    "none",
]


class CharacterProfile(BaseModel):
    """Locked visual identity for a recurring character across every shot in a project."""

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=80)
    aliases: list[str] = Field(default_factory=list, max_length=12)
    role: Literal["protagonist", "supporting", "antagonist", "narrator"] = "supporting"
    gender: Literal["female", "male", "neutral"] = "neutral"
    age_group: Literal["child", "young_adult", "adult", "elder"] = "adult"
    hair_style: Literal[
        "short_neat",
        "short_spiky",
        "side_part",
        "long_straight",
        "long_wavy",
        "ponytail",
        "bob",
        "bun",
        "bald",
    ] = "short_neat"
    hair_color: str = Field(default="#23282d", pattern=r"^#[0-9a-fA-F]{6}$")
    shirt_color: str = Field(default="#4d6578", pattern=r"^#[0-9a-fA-F]{6}$")
    accent_color: str = Field(default="#cbd5e1", pattern=r"^#[0-9a-fA-F]{6}$")
    accessory: Literal["none", "glasses", "hat", "bicorne", "scarf", "raincoat", "tie", "earrings"] = "none"
    outfit_summary: str = Field(default="", max_length=160)
    visual_anchor_en: str = Field(default="", max_length=320)
    reference_image_url: Optional[str] = None


class LineBeat(BaseModel):
    word_index: int = Field(ge=0)
    world: Literal["minimal", "peak", "space", "city", "forest", "sea", "deep", "room", "snow", "map"] = "minimal"
    action: Literal["wonder", "walk", "run", "point", "reach", "celebrate", "sad", "wave", "sit", "swim"] = "point"
    subject: Literal["person", "pair", "ship", "wreck", "shark", "plane", "planet", "rocket", "tree", "sun"] = "person"
    symbol: str = Field(default="", max_length=60)
    layout: Literal[
        "minimal_stage", "title_card", "stat_callout", "comparison", "dialogue", "icon_strip", "timeline"
    ] = "minimal_stage"
    headline: str = Field(default="", max_length=120)
    accent_word: str = Field(default="", max_length=60)
    stat_value: str = Field(default="", max_length=40)
    stat_label: str = Field(default="", max_length=80)
    speech_text: str = Field(default="", max_length=120)
    emotion: Literal["neutral", "curious", "worried", "happy", "determined"] = "neutral"
    items: list[str] = Field(default_factory=list, max_length=4)
    character_ids: list[str] = Field(default_factory=list, max_length=4)


class Shot(BaseModel):
    shot_id: str
    timing_hint: str = ""
    narration_vi: str = ""
    narration_en: str = ""
    visual_description_vi: str = ""
    shot_type: Literal["2d_cinematic", "motion_graphic"] = "2d_cinematic"
    scene_template: SceneTemplate | Literal["line_art", "bouzuu_comic"] = "none"
    line_beats: list[LineBeat] = Field(default_factory=list)
    character_ids: list[str] = Field(default_factory=list, max_length=6)
    scene_content: SceneContent = Field(default_factory=SceneContent)
    review_notes: list[str] = Field(default_factory=list)
    art_prompt_en: str = ""
    atmosphere_vfx: ShotAtmosphere = "none"
    camera_motion: ShotCamera = "slow_zoom_in"
    camera_description_vi: str = ""
    sfx_description_vi: str = ""
    sfx_tags: list[str] = Field(default_factory=list)
    # Verbatim phrases selected by the director, never guessed absolute seconds.
    cue_phrases: dict[str, str] = Field(default_factory=dict)
    cut_phrases: list[str] = Field(default_factory=list)
    image_queries: list[str] = Field(default_factory=list)
    motion_graphic: MotionGraphicSpec = Field(default_factory=MotionGraphicSpec)
    beats: list[VisualBeat] = Field(default_factory=list)
    sub_shots: list[SubShot] = Field(default_factory=list)

    # Computed media & timeline fields
    duration_sec: float = 10.0
    start_sec: float = 0.0
    end_sec: float = 10.0
    voice_url: Optional[str] = None
    sfx_url: Optional[str] = None
    image_url: Optional[str] = None
    preview_url: Optional[str] = None
    hero_video_url: Optional[str] = None
    hero_enabled: bool = False
    visual_source: str = ""
    visual_warning: str = ""
    word_timestamps: list[WordTimestamp] = Field(default_factory=list)
    status: Literal["draft", "generating", "ready", "error"] = "draft"
    error_message: str | None = ""
    # Human-in-the-loop review state. Locked shots are never regenerated implicitly.
    review_status: Literal["draft", "review", "approved", "locked"] = "draft"
    generation_attempt: int = 0
    asset_manifest: dict[str, str] = Field(default_factory=dict)


class SeoMetadata(BaseModel):
    youtube_title: str = ""
    youtube_description: str = ""
    tiktok_caption: str = ""
    facebook_caption: str = ""
    hashtags: list[str] = Field(default_factory=list)
    chapters: list[str] = Field(default_factory=list)


class Project(BaseModel):
    id: str
    title: str
    subtitle_en: str = ""
    input_mode: Literal["script", "idea"] = "script"
    raw_input: str = ""
    # Structural notes produced from a reference video. This never contains
    # copied frames, audio, or a transcript from the reference.
    reference_brief: str = ""
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    language: str = "en"
    voice_id: str = "en-US-ChristopherNeural"
    visual_style: str = "dark_historical_2d"
    style_preset_id: str = ""
    style_snapshot: StylePreset | None = None
    continuity: str = ""
    characters: list[CharacterProfile] = Field(default_factory=list)
    duration_adjusted: bool = False
    qa_events: list[dict] = Field(default_factory=list)
    target_duration_sec: Optional[int] = None
    thumbnail_url: Optional[str] = None
    visual_provider: Literal["auto", "gemini", "openai", "ai_image", "svg_2d", "mflux", "library", "archive", "line_art", "bouzuu_comic", "pollinations"] = "auto"
    subtitles_enabled: bool = True
    status: Literal[
        "created",
        "parsing",
        "ready_to_generate",
        "generating_assets",
        "assets_ready",
        "rendering",
        "completed",
        "needs_review",
        "error",
    ] = "created"
    progress_percent: int = 0
    progress_message: str = ""
    total_duration_sec: float = 0.0
    shots: list[Shot] = Field(default_factory=list)
    seo: SeoMetadata = Field(default_factory=SeoMetadata)
    outputs: dict[str, str] = Field(default_factory=dict)
    pipeline_stage: str = "created"
    stage_history: list[dict[str, str]] = Field(default_factory=list)
    visual_notice: str = ""
    quality_checks: dict[str, str | bool] = Field(default_factory=dict)
    manifest_version: int = 1
    created_at: str = ""
    updated_at: str = ""


class CreateProjectRequest(BaseModel):
    raw_input: str
    reference_brief: str = Field(default="", max_length=12000)
    input_mode: Literal["script", "idea"] = "script"
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    language: str = "auto"
    voice_id: str = "auto"
    visual_style: str = "dark_historical_2d"
    style_preset_id: str = ""
    target_duration_sec: Optional[int] = Field(default=None, ge=30, le=1800)
    visual_provider: Literal["auto", "gemini", "openai", "ai_image", "svg_2d", "mflux", "library", "archive", "line_art", "bouzuu_comic", "pollinations"] = "line_art"
    subtitles_enabled: bool = True
    auto_run_full_pipeline: bool = True


class UpdateShotRequest(BaseModel):
    narration_en: Optional[str] = None
    narration_vi: Optional[str] = None
    art_prompt_en: Optional[str] = None
    shot_type: Optional[Literal["2d_cinematic", "motion_graphic"]] = None
    scene_template: SceneTemplate | None = None
    scene_content: SceneContent | None = None
    camera_motion: ShotCamera | None = None
    atmosphere_vfx: ShotAtmosphere | None = None
    sfx_tags: Optional[list[str]] = None


class ReviewShotRequest(BaseModel):
    approved: Optional[bool] = None
    locked: Optional[bool] = None


class HeroVideoRequest(BaseModel):
    enabled: bool
    confirm_cost: bool = False


class RenderRequest(BaseModel):
    aspect_ratio: Optional[Literal["16:9", "9:16"]] = None
    subtitles_enabled: Optional[bool] = None
