export interface WordTimestamp {
  word: string;
  source?: string;
  start_ms: number;
  end_ms: number;
}

export interface VisualBeat {
  at_sec: number;
  framing?: 'wide' | 'medium' | 'close' | 'extreme_close';
  focus_x?: number;
  focus_y?: number;
  cut?: boolean;
  transition_sec?: number;
}

export interface SubShotProps {
  sub_shot_id: string;
  start_sec: number;
  end_sec: number;
  visual_focus?: string;
  art_prompt_en?: string;
  camera_motion?: string;
  shot_type?: '2d_cinematic' | 'motion_graphic';
  asset_rel_path?: string;
}

export interface DataRaceEntity {
  id: string;
  name: string;
  org: string;
  color: string;
}

export interface DataRaceKeyframe {
  at_sec: number;
  date_label: string;
  period_label: string;
  scores: Record<string, number>;
  leader_id: string;
  lead_changes: number;
  event_type?: 'none' | 'overtake' | 'stock_drop' | 'red_alert' | 'intro' | 'outro';
  event_label?: string;
}

export interface DataRaceSpec {
  title: string;
  subtitle: string;
  metric_label?: string;
  change_label?: string;
  mode?: 'race' | 'intro' | 'outro';
  entities: DataRaceEntity[];
  keyframes: DataRaceKeyframe[];
}

export interface MotionGraphicSpec {
  template:
    | 'naval_radar_map'
    | 'vintage_journal_quote'
    | 'data_stat_card'
    | 'map_focus'
    | 'timeline'
    | 'quote_card'
    | 'network'
    | 'explainer_card'
    | 'star_trail_race'
    | 'none';
  bg_color: string;
  accent_color: string;
  headline: string;
  subheadline: string;
  quote_text: string;
  attribution: string;
  telemetry_label: string;
  coordinates: string;
  stat_value: string;
  labels?: string[];
  events?: { date: string; label: string }[];
  latitude?: number | null;
  longitude?: number | null;
  data_race?: DataRaceSpec | null;
}

export interface SceneContent {
  accent?: string;
  lighting?: 'day' | 'dusk' | 'night';
  speed?: number;
  count?: number;
  action?: 'steady' | 'opening' | 'closing';
  labels?: string[];
}

export type CharacterHairStyle =
  | 'short_neat'
  | 'short_spiky'
  | 'side_part'
  | 'long_straight'
  | 'long_wavy'
  | 'ponytail'
  | 'bob'
  | 'bun'
  | 'bald';

export type CharacterAccessory =
  | 'none'
  | 'glasses'
  | 'hat'
  | 'bicorne'
  | 'scarf'
  | 'raincoat'
  | 'tie'
  | 'earrings';

export interface CharacterProfile {
  id: string;
  name: string;
  aliases?: string[];
  role?: 'protagonist' | 'supporting' | 'antagonist' | 'narrator';
  gender: 'female' | 'male' | 'neutral';
  age_group?: 'child' | 'young_adult' | 'adult' | 'elder';
  hair_style: CharacterHairStyle;
  hair_color: string;
  shirt_color: string;
  accent_color?: string;
  accessory?: CharacterAccessory;
  outfit_summary?: string;
  visual_anchor_en?: string;
  reference_image_url?: string | null;
}

export interface LineBeat {
  word_index: number;
  at_sec: number;
  world: 'minimal' | 'peak' | 'sea' | 'deep' | 'room' | 'city' | 'forest' | 'space' | 'snow' | 'map';
  subject: 'person' | 'pair' | 'ship' | 'wreck' | 'shark' | 'plane' | 'planet' | 'rocket' | 'tree' | 'sun';
  action: 'walk' | 'run' | 'swim' | 'wonder' | 'point' | 'reach' | 'wave' | 'sit' | 'celebrate' | 'sad';
  symbol: string;
  nodes: [string, Record<string, string>][];
  layout?: 'minimal_stage' | 'title_card' | 'stat_callout' | 'comparison' | 'dialogue' | 'icon_strip' | 'timeline';
  headline?: string;
  accent_word?: string;
  stat_value?: string;
  stat_label?: string;
  speech_text?: string;
  emotion?: 'neutral' | 'curious' | 'worried' | 'happy' | 'determined';
  items?: string[];
  character_ids?: string[];
}

export interface ShotProps {
  line_beats?: LineBeat[];
  character_ids?: string[];
  event_times?: Partial<Record<'approach' | 'impact' | 'propeller_plane' | 'quote' | 'underline', number>>;
  voice_url?: string | null;
  sfx_url?: string | null;
  shot_id: string;
  timing_hint: string;
  narration_vi: string;
  narration_en: string;
  visual_description_vi: string;
  shot_type: '2d_cinematic' | 'motion_graphic';
  scene_template?: 'line_art' | 'bouzuu_comic' | 'none' | 'cretaceous_coast' | 'parallax_city_walk' | 'control_room' | 'signal_network' | 'orbital_system';
  scene_content?: SceneContent;
  art_prompt_en: string;
  atmosphere_vfx:
    | 'explosion_fire'
    | 'underwater_abyss'
    | 'dawn_glare'
    | 'ocean_sharks'
    | 'sunny_ocean'
    | 'dust_motes'
    | 'none';
  camera_motion:
    | 'shake_push_in'
    | 'split_pan_down_up'
    | 'topdown_zoom_out'
    | 'closeup_pan'
    | 'birdseye_descend'
    | 'orbital_dissolve'
    | 'macro_tilt'
    | 'establishing_pan_right'
    | 'slow_zoom_in';
  duration_sec: number;
  start_sec: number;
  end_sec: number;
  asset_rel_path?: string;
  hero_rel_path?: string;
  word_timestamps: WordTimestamp[];
  beats?: VisualBeat[];
  sub_shots?: SubShotProps[];
  limit_zoom?: boolean;
  motion_graphic: MotionGraphicSpec;
}

export type StyleEngineFamily =
  | 'comic_rig_2d'
  | 'cinematic_2d'
  | 'minimal_explainer'
  | 'data_motion';

export type CaptionVisualStyle =
  | 'white_box'
  | 'dark_glass'
  | 'karaoke_pill'
  | 'minimal_clean';

export interface StyleDNA {
  engine_family?: StyleEngineFamily;
  recommended_provider?: 'bouzuu_comic' | 'line_art' | 'auto';
  visual_style_key?: string;
  caption_style?: CaptionVisualStyle;
  character_head_scale?: number;
  stroke_width?: number;
  face_fill?: string;
  ink_color?: string;
  vignette_strength?: number;
  motion_intensity?: 'calm' | 'moderate' | 'dynamic';
  atmosphere_palette?: string[];
  vision_summary_vi?: string;
}

export type CompositionStyle = {
  font_family: string;
  bg_color: string;
  text_color: string;
  accent_color: string;
  style_dna?: StyleDNA | null;
};

export interface DocumentaryCompositionProps {
  style?: CompositionStyle | null;
  characters?: CharacterProfile[];
  projectId: string;
  title: string;
  subtitle_en: string;
  aspectRatio: '16:9' | '9:16';
  subtitlesEnabled: boolean;
  totalDurationSec: number;
  shots: ShotProps[];
}
