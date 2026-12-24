import type { CharacterProfile, LineBeat, ShotProps } from './types';

const DEFAULT_FEMALE: CharacterProfile = {
  id: 'protagonist_f',
  name: 'Protagonist',
  role: 'protagonist',
  gender: 'female',
  age_group: 'young_adult',
  hair_style: 'long_straight',
  hair_color: '#20252b',
  shirt_color: '#4d6578',
  accent_color: '#d6e2ea',
  accessory: 'none',
};

const DEFAULT_MALE: CharacterProfile = {
  id: 'protagonist_m',
  name: 'Protagonist',
  role: 'protagonist',
  gender: 'male',
  age_group: 'adult',
  hair_style: 'short_neat',
  hair_color: '#23282d',
  shirt_color: '#5c6b57',
  accent_color: '#d9e3d5',
  accessory: 'none',
};

const DEFAULT_SECONDARY: CharacterProfile = {
  id: 'supporting_1',
  name: 'Supporting',
  role: 'supporting',
  gender: 'male',
  age_group: 'adult',
  hair_style: 'side_part',
  hair_color: '#3a2b22',
  shirt_color: '#735b49',
  accent_color: '#e8dcd0',
  accessory: 'none',
};

const FEMALE_RE = /\b(linh|lan|mai|hoa|hương|ngọc|trang|thảo|nhi|vy|hà|phương|quỳnh|yến|hạnh|nhung|tuyết|cô|chị|mẹ|em gái|nữ|cô gái|phụ nữ|anna|sarah|lisa|emma|maria|elena|she|her|woman|girl|mother|mom)\b/i;
const MALE_RE = /\b(minh|hùng|nam|tuấn|dũng|huy|long|khoa|quân|đạt|phong|sơn|hoàng|đức|thắng|việt|tùng|hiếu|anh ấy|chàng trai|đàn ông|bố|cha|ông|john|david|michael|alex|daniel|james|he|him|his|man|boy|father|dad)\b/i;

/**
 * Fallback cast inference across ALL shots in a project (never per-shot!) when rendering
 * legacy projects created before the Character Bible existed.
 */
export function inferProjectFallbackCast(shots: ShotProps[]): CharacterProfile[] {
  const combined = shots
    .map((s) => `${s.visual_description_vi || ''} ${s.narration_vi || ''} ${s.narration_en || ''}`)
    .join(' ');
  const hasFemale = FEMALE_RE.test(combined);
  const hasMale = MALE_RE.test(combined);
  const bicorne = /napoleon|đại quân|hoàng đế|emperor|bonaparte/i.test(combined);

  if (hasFemale && hasMale) {
    return [
      { ...DEFAULT_FEMALE },
      { ...DEFAULT_MALE, id: 'supporting_m', role: 'supporting', accessory: bicorne ? 'bicorne' : 'none' },
    ];
  }
  if (hasFemale) {
    return [
      { ...DEFAULT_FEMALE },
      { ...DEFAULT_SECONDARY, gender: 'female', hair_style: 'bun', shirt_color: '#7b4d5a', accent_color: '#f1d7de' },
    ];
  }
  return [
    { ...DEFAULT_MALE, accessory: bicorne ? 'bicorne' : 'none' },
    { ...DEFAULT_SECONDARY },
  ];
}

/**
 * Resolve the locked character(s) appearing in the current shot/beat.
 * Always pulls from the project-wide `characters` registry so an actor never
 * changes gender, hairstyle, or outfit between scenes.
 */
export function resolveActiveCharacters(
  characters: CharacterProfile[] | undefined,
  shot: ShotProps,
  beat?: LineBeat | null,
): CharacterProfile[] {
  const cast = characters && characters.length ? characters : inferProjectFallbackCast([shot]);
  const byId = new Map(cast.map((c) => [c.id, c]));

  const ids = (beat?.character_ids && beat.character_ids.length
    ? beat.character_ids
    : shot.character_ids && shot.character_ids.length
      ? shot.character_ids
      : []);

  const resolved: CharacterProfile[] = [];
  for (const id of ids) {
    const found = byId.get(id);
    if (found && !resolved.some((c) => c.id === found.id)) {
      resolved.push(found);
    }
  }

  if (!resolved.length) {
    const protag = cast.find((c) => c.role === 'protagonist') || cast[0];
    if (protag) resolved.push(protag);
  }

  return resolved;
}

/**
 * Pick a distinct companion character for 2-person dialogue/pair layouts when
 * only 1 character ID was explicitly assigned.
 */
export function resolveSecondaryCharacter(
  characters: CharacterProfile[] | undefined,
  primary: CharacterProfile,
): CharacterProfile {
  const cast = characters || [];
  const other = cast.find((c) => c.id !== primary.id);
  if (other) return other;
  return primary.gender === 'female' ? DEFAULT_MALE : DEFAULT_SECONDARY;
}
