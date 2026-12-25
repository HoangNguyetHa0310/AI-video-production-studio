"""Project-wide Character Bible extraction, cross-scene coreference, and AI prompt locking.

Ensures every character (male, female, supporting, antagonist) keeps a single locked
visual identity (gender, hairstyle, hair color, outfit colors, accessories, and English
visual anchor) across every shot and beat in the video.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable

from backend.models import CharacterProfile, Project, Shot

# Distinct Bouzuu / cinematic muted palettes so two characters never share identical outfits.
_FEMALE_PALETTES: list[tuple[str, str, str, str, str]] = [
    # (shirt_color, accent_color, hair_color, hair_style, outfit_en)
    ("#4d6578", "#d6e2ea", "#20252b", "long_straight", "muted slate-blue long-sleeve top"),
    ("#7b4d5a", "#f1d7de", "#3a2824", "ponytail", "muted burgundy cardigan"),
    ("#4d6b5d", "#d4e7dc", "#272329", "bob", "sage-green crewneck sweater"),
    ("#6b5678", "#e4d8ee", "#443227", "long_wavy", "muted plum jacket"),
    ("#7c6848", "#efe3cc", "#1d2024", "bun", "warm ochre coat"),
]

_MALE_PALETTES: list[tuple[str, str, str, str, str]] = [
    ("#5c6b57", "#d9e3d5", "#23262b", "short_neat", "olive-grey utility jacket"),
    ("#735b49", "#e8dcd0", "#3a2b22", "side_part", "dark brown collared shirt"),
    ("#3f5166", "#cdd8e6", "#1d2024", "short_spiky", "deep navy hoodie"),
    ("#5d5563", "#dedae3", "#47372d", "short_neat", "charcoal-slate blazer"),
    ("#6e4c45", "#ead7d3", "#25292e", "side_part", "rust-brown overshirt"),
]

_NEUTRAL_PALETTES: list[tuple[str, str, str, str, str]] = [
    ("#4d6578", "#cbd5e1", "#23282d", "short_neat", "muted slate-blue coat"),
    ("#6d624d", "#e3dccd", "#3a2f28", "side_part", "olive-taupe jacket"),
    ("#525d69", "#d4dce4", "#272b30", "short_neat", "dark charcoal sweater"),
]

# Common Vietnamese (exact diacritics) & international given names for reliable gender locking.
_FEMALE_NAMES = {
    "linh", "lan", "mai", "hoa", "hương", "ngọc", "trang", "thảo", "my", "nhi", "vy",
    "hà", "phương", "quỳnh", "nga", "yến", "chi", "hạnh", "dung", "nhung", "tuyết", "vân",
    "thu", "thúy", "liên", "ly", "loan", "hiền", "trâm", "trinh", "oanh", "ngân", "diệp",
    "khánh", "quyên", "uyên", "sương", "tâm", "nhã", "trúc", "như", "khuê", "mỹ", "diễm",
    "anna", "sarah", "lisa", "emma", "maria", "elena", "sophie", "emily", "lucy", "chloe",
    "claire", "alice", "mary", "kate", "olivia", "mia", "hannah", "grace", "julia", "rachel",
    "nina", "maya", "eve", "eva", "lily", "rose", "laura", "jessica", "amanda", "victoria",
}

_MALE_NAMES = {
    "minh", "hùng", "nam", "tuấn", "dũng", "huy", "long", "khoa", "quân", "đạt", "phong",
    "sơn", "hoàng", "đức", "thắng", "việt", "thành", "tùng", "hiếu", "hải", "cường", "trung",
    "kiên", "kiệt", "bình", "phúc", "lộc", "bảo", "khải", "vũ", "quang", "thịnh", "tài",
    "trí", "toàn", "nghĩa", "duy", "tân", "thiện", "nhật", "lâm", "tiến", "khôi", "hưng",
    "napoleon", "bonaparte", "cousteau", "jacques",
    "john", "david", "michael", "alex", "daniel", "james", "mark", "tom", "jack", "ryan",
    "luke", "peter", "paul", "kevin", "brian", "eric", "chris", "robert", "william", "henry",
    "thomas", "leo", "max", "ethan", "noah", "liam", "adam", "ben", "sam", "victor", "marcus",
}

# Words that look capitalized at sentence/field boundaries and are NEVER character names.
# Keep Vietnamese diacritics exact so real names like "Nam", "Chi", "An", "Thu", "Đức" are never dropped.
_NON_NAME_WORDS = {
    "cảnh", "scene", "phần", "hình", "ảnh", "lời", "dẫn", "chữ", "âm", "thanh", "góc", "máy", "nhạc",
    "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "một", "hai", "mười",
    "giờ", "sáng", "trưa", "chiều", "tối", "đêm", "ngày", "tháng", "phút", "giây",
    "trong", "ngoài", "trên", "dưới", "giữa", "trước", "sau", "khi", "lúc", "nếu", "nhưng", "rồi",
    "và", "hay", "hoặc", "với", "cho", "của", "tại", "từ", "đến", "đừng", "không", "chưa", "đã",
    "sẽ", "đang", "cũng", "vẫn", "lại", "còn", "chỉ", "mới", "cận", "phòng", "cửa", "cánh", "tay",
    "màn", "tiếng", "điện", "thoại", "người", "mắt", "nhà", "đường", "tủ", "giường", "áo", "mưa",
    "tin", "nhắn", "giọng", "lát", "nữa", "mở", "ra", "nhanh", "lên", "nó", "ở", "ai", "gửi", "quay",
    "cô", "chị", "em", "anh", "ông", "bà", "cốc", "mẹ", "bố", "cha", "bạn", "họ", "chúng", "tôi",
    "đúng", "ngay", "vào", "theo", "như", "rất", "quá", "thật", "chính", "đây", "đó", "kia", "này",
    "bỗng", "chợt", "đột", "nhiên", "nhìn", "nghe", "thấy", "bước", "chạy", "đứng", "ngồi", "nằm",
    "kịch", "bản", "video", "thời", "lượng", "ước", "tính", "nước", "biển", "tàu", "rừng", "tuyết",
    "quán", "bóng", "tập", "bác", "sĩ", "hành", "lang", "cà", "phê", "xét", "nghiệm", "mẫu", "vật",
    "hồ", "sơ", "căn", "nhân", "cuộc", "gặp", "gọi", "khách", "phố", "xe", "bàn", "ghế", "trời",
    "đất", "trường", "công", "ty", "bệnh", "viện", "cảnh", "sát", "thám", "tử", "ánh", "đèn",
    "the", "and", "but", "for", "with", "from", "into", "over", "after", "before", "when", "while",
    "then", "this", "that", "there", "here", "what", "who", "where", "why", "how", "now", "just",
    "only", "still", "very", "more", "some", "many", "all", "one", "two", "three", "four", "five",
    "night", "morning", "room", "door", "phone", "voice", "sound", "light", "dark", "rain", "screen",
    "close", "wide", "shot", "camera", "visual", "narration", "text", "title", "subtitle", "story",
    "she", "her", "him", "his", "they", "them", "their", "suddenly", "meanwhile", "later", "next",
    "uss", "indianapolis", "calypso", "pacific", "atlantic", "europe", "russia", "france", "vietnam",
    "hanoi", "saigon", "tokyo", "paris", "london", "new", "york", "openai", "google", "nvidia",
    "claude", "gemini", "gpt", "deepseek", "llama", "meta", "apple", "microsoft", "youtube", "shorts",
}

# Role-based characters when scripts refer to people by relationship/role instead of given name.
_ROLE_ARCHETYPES: list[dict[str, Any]] = [
    {
        "id": "me",
        "name": "Mẹ",
        "gender": "female",
        "age_group": "elder",
        "patterns": [
            r"\b(?:người\s+mẹ|bà\s+mẹ|mẹ\s+(?:gọi|gõ|đây|của|nói|đứng|bước|vẫn)|người\s+phụ\s+nữ\s+ướt\s+sũng|người\s+ngoài\s+cửa)\b",
            r"\b(?:mother|mom|mama)\b",
        ],
        "aliases": ["mẹ", "người mẹ", "người phụ nữ", "người phụ nữ ướt sũng", "người ngoài cửa", "mother", "mom"],
        "preferred_hair": "bun",
    },
    {
        "id": "bo",
        "name": "Bố",
        "gender": "male",
        "age_group": "elder",
        "patterns": [r"\b(?:người\s+cha|người\s+bố|bố\s+(?:gọi|nói|đứng|bước|của)|ông\s+bố)\b", r"\b(?:father|dad)\b"],
        "aliases": ["bố", "cha", "người cha", "người bố", "father", "dad"],
        "preferred_hair": "side_part",
    },
    {
        "id": "nguoi_phu_nu",
        "name": "Người phụ nữ",
        "gender": "female",
        "age_group": "adult",
        "patterns": [r"\b(?:người\s+phụ\s+nữ|cô\s+gái|thiếu\s+nữ|young\s+woman|woman\s+in)\b"],
        "aliases": ["người phụ nữ", "cô gái", "thiếu nữ", "woman", "girl"],
        "preferred_hair": "long_wavy",
    },
    {
        "id": "nguoi_dan_ong",
        "name": "Người đàn ông",
        "gender": "male",
        "age_group": "adult",
        "patterns": [r"\b(?:người\s+đàn\s+ông|chàng\s+trai|gã\s+đàn\s+ông|young\s+man|the\s+man\s+in)\b"],
        "aliases": ["người đàn ông", "chàng trai", "gã đàn ông", "man", "guy"],
        "preferred_hair": "short_neat",
    },
    {
        "id": "bac_si",
        "name": "Bác sĩ",
        "gender": "male",
        "age_group": "adult",
        "patterns": [r"\b(?:bác\s+sĩ|vị\s+bác\s+sĩ|doctor)\b"],
        "aliases": ["bác sĩ", "doctor", "dr."],
        "preferred_hair": "side_part",
        "accessory": "glasses",
    },
    {
        "id": "canh_sat",
        "name": "Cảnh sát",
        "gender": "male",
        "age_group": "adult",
        "patterns": [r"\b(?:viên\s+cảnh\s+sát|người\s+cảnh\s+sát|thám\s+tử|detective|police\s+officer)\b"],
        "aliases": ["viên cảnh sát", "người cảnh sát", "thám tử", "detective", "officer"],
        "preferred_hair": "short_neat",
        "accessory": "hat",
    },
]

_FEMALE_CONTEXT_RE = re.compile(
    r"\b(?:cô|cô\s+ấy|cô\s+gái|chị|chị\s+ấy|mẹ|bà|em\s+gái|nữ|phụ\s+nữ|nàng|vợ|con\s+gái|"
    r"she|her|hers|woman|girl|female|mother|mom|lady|wife|daughter|sister)\b",
    re.I,
)
_MALE_CONTEXT_RE = re.compile(
    r"\b(?:anh\s+ấy|anh\s+chàng|chàng\s+trai|chú|bác\s+trai|ông|bố|cha|em\s+trai|nam|đàn\s+ông|hắn|gã|chồng|con\s+trai|"
    r"he|him|his|man|boy|male|father|dad|husband|son|brother)\b",
    re.I,
)

# Color keywords in script text to honor explicit outfit color descriptions.
_COLOR_MAP: dict[str, tuple[str, str]] = {
    r"áo\s+(?:khoác\s+)?đỏ|váy\s+đỏ|red\s+(?:coat|dress|shirt|jacket)": ("#8a3636", "muted crimson-red outfit"),
    r"áo\s+(?:khoác\s+)?đen|đồ\s+đen|black\s+(?:coat|suit|shirt|jacket)": ("#282e33", "dark charcoal-black jacket"),
    r"áo\s+(?:khoác\s+)?trắng|váy\s+trắng|white\s+(?:coat|dress|shirt)": ("#aeb8bc", "off-white shirt"),
    r"áo\s+(?:khoác\s+)?vàng|áo\s+mưa\s+vàng|yellow\s+(?:raincoat|coat|jacket)": ("#8f7a38", "muted ochre-yellow coat"),
    r"áo\s+(?:khoác\s+)?xanh\s+lá|green\s+(?:coat|shirt|jacket)": ("#3e6451", "muted forest-green jacket"),
    r"áo\s+(?:khoác\s+)?xanh|blue\s+(?:coat|shirt|jacket)": ("#425e78", "muted slate-blue jacket"),
    r"áo\s+(?:khoác\s+)?nâu|brown\s+(?:coat|jacket)": ("#6b5240", "dark brown coat"),
    r"áo\s+(?:khoác\s+)?tím|purple\s+(?:coat|dress)": ("#5d4b6e", "muted plum outfit"),
}


def _slugify(name: str) -> str:
    norm = unicodedata.normalize("NFKD", name or "")
    ascii_str = "".join(ch for ch in norm if not unicodedata.combining(ch))
    ascii_str = ascii_str.replace("đ", "d").replace("Đ", "D")
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_str.lower()).strip("_")
    return slug[:48] or "char"


def _strip_meta_notes(raw_input: str) -> str:
    """Remove trailing meta-advice lines (e.g. 'Nếu dùng để dựng video bằng AI...') so they don't skew counts."""
    lines = []
    for line in (raw_input or "").splitlines():
        if re.match(r"^\s*(?:nếu\s+dùng\s+để\s+dựng|lưu\s+ý\s+khi\s+dựng|note\s+for\s+ai)", line, re.I):
            break
        lines.append(line)
    return "\n".join(lines)


def _extract_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?…\n])\s+", text or "") if s.strip()]


def _infer_gender_from_evidence(name: str, contexts: list[str], explicit_gender: str = "") -> str:
    if explicit_gender in ("female", "male"):
        return explicit_gender
    low = name.strip().lower()
    ascii_low = _slugify(low)
    parts = [p for p in re.split(r"\s+", low) if p]
    ascii_parts = [p for p in ascii_low.split("_") if p]

    # Strong title prefix check ("Cô Lan", "Chị Hoa", "Anh Minh", "Ông Nam", "Ms. Sarah", "Mr. John")
    if parts and parts[0] in {"cô", "chị", "bà", "mẹ", "nữ", "ms", "ms.", "mrs", "mrs.", "miss"}:
        return "female"
    if parts and parts[0] in {"anh", "ông", "chú", "bố", "cha", "nam", "mr", "mr."}:
        return "male"

    female_score = 0
    male_score = 0

    last_token = parts[-1] if parts else low
    if last_token in _FEMALE_NAMES:
        female_score += 3
    if last_token in _MALE_NAMES:
        male_score += 3

    for ctx in contexts:
        # Look closely around mentions of this character name first
        pat = re.compile(rf"(?:^|\W){re.escape(name)}(?:$|\W)", re.I)
        for m in pat.finditer(ctx):
            window = ctx[max(0, m.start() - 42) : min(len(ctx), m.end() + 75)]
            # Ignore direct quotes spoken ABOUT another person when judging the subject
            clean_win = re.sub(r'["“][^"”]*["”]', " ", window)
            if _FEMALE_CONTEXT_RE.search(clean_win):
                female_score += 2
            if _MALE_CONTEXT_RE.search(clean_win):
                male_score += 2
            # Direct title immediately before name: "cô Linh", "anh Minh"
            before = ctx[max(0, m.start() - 12) : m.start()].lower()
            if re.search(r"\b(?:cô|chị|bà|em\s+gái|nàng)\s*$", before):
                female_score += 4
            if re.search(r"\b(?:anh|ông|chú|chàng|hắn|gã)\s*$", before):
                male_score += 4

    if female_score > male_score and female_score >= 2:
        return "female"
    if male_score > female_score and male_score >= 2:
        return "male"
    if female_score > 0 and male_score == 0:
        return "female"
    if male_score > 0 and female_score == 0:
        return "male"
    return "neutral"


def _infer_traits(name: str, gender: str, contexts: list[str], preferred_hair: str = "", default_acc: str = "none") -> dict[str, Any]:
    blob = " ".join(contexts).lower()
    # Extract tight local clauses right around `name` (up to 52 chars after name) so traits of Character A
    # never bleed into Character B when both appear in the same sentence!
    pat = re.compile(rf"(?:^|\W){re.escape(name)}(?:$|\W)", re.I)
    local_windows: list[str] = []
    for c in contexts:
        for m in pat.finditer(c):
            # Stop before another clause / opposing character marker like "ngồi đối diện", "cùng với", "còn "
            tail = c[m.start() : min(len(c), m.end() + 58)]
            tail = re.split(r"\b(?:ngồi\s+đối\s+diện|đối\s+diện|cùng\s+với|bên\s+cạnh|còn\s+|trong\s+khi)\b", tail, maxsplit=1, flags=re.I)[0]
            head = c[max(0, m.start() - 18) : m.start()]
            local_windows.append(f"{head} {tail}")
    own_blob = " ".join(local_windows).lower().strip() or blob

    age_group = "adult"
    if re.search(r"\b(?:cậu\s+bé|cô\s+bé|đứa\s+trẻ|học\s+sinh|child|kid|boy|girl)\b", own_blob):
        age_group = "child"
    elif re.search(r"\b(?:ông\s+lão|bà\s+lão|mẹ|bố|cha|già|trung\s+niên|elder|mother|father|old\s+man|old\s+woman)\b", own_blob):
        age_group = "elder"
    elif re.search(r"\b(?:sinh\s+viên|cô\s+gái\s+trẻ|chàng\s+trai|phòng\s+trọ|young|20s|twenties)\b", own_blob):
        age_group = "young_adult"

    accessory = default_acc
    if re.search(r"\b(?:napoleon|bonaparte|hoàng\s+đế|emperor)\b", own_blob):
        accessory = "bicorne"
    elif re.search(r"\b(?:áo\s+mưa|ướt\s+sũng|raincoat)\b", own_blob):
        accessory = "raincoat"
    elif re.search(r"\b(?:đeo\s+kính|kính\s+cận|mắt\s+kính|glasses|spectacles)\b", own_blob):
        accessory = "glasses"
    elif re.search(r"\b(?:khăn\s+quàng|khăn\s+choàng|scarf)\b", own_blob):
        accessory = "scarf"
    elif re.search(r"\b(?:cà\s+vạt|vest|suit|tie|business)\b", own_blob):
        accessory = "tie"
    elif re.search(r"\b(?:đội\s+mũ|mũ\s+lưỡi|mũ\s+phớt|hat|cap)\b", own_blob):
        accessory = "hat"
    elif gender == "female" and re.search(r"\b(?:bông\s+tai|khuyên\s+tai|earrings?)\b", own_blob):
        accessory = "earrings"

    hair_style = preferred_hair
    if re.search(r"\b(?:đuôi\s+ngựa|buộc\s+tóc|cột\s+tóc|ponytail)\b", own_blob):
        hair_style = "ponytail"
    elif re.search(r"\b(?:tóc\s+búi|búi\s+tóc|hair\s+bun)\b", own_blob):
        hair_style = "bun"
    elif re.search(r"\b(?:tóc\s+xoăn|tóc\s+gợn|wavy\s+hair|curly\s+hair)\b", own_blob):
        hair_style = "long_wavy" if gender == "female" else "short_spiky"
    elif re.search(r"\b(?:tóc\s+ngắn|tóc\s+bob|short\s+hair|bob\s+hair)\b", own_blob):
        hair_style = "bob" if gender == "female" else "short_neat"
    elif re.search(r"\b(?:tóc\s+dài|tóc\s+ướt|long\s+hair)\b", own_blob):
        hair_style = "long_straight"
    elif re.search(r"\b(?:đầu\s+trọc|hói|bald)\b", own_blob):
        hair_style = "bald"

    shirt_override = ""
    outfit_override = ""
    for pattern, (hex_color, outfit_label) in _COLOR_MAP.items():
        if re.search(pattern, own_blob, re.I):
            shirt_override = hex_color
            outfit_override = outfit_label
            break

    return {
        "age_group": age_group,
        "accessory": accessory,
        "hair_style": hair_style,
        "shirt_override": shirt_override,
        "outfit_override": outfit_override,
    }


def _build_visual_anchor_en(char: CharacterProfile) -> str:
    age_words = {
        "child": "young child",
        "young_adult": "young",
        "adult": "adult",
        "elder": "middle-aged",
    }.get(char.age_group, "adult")
    gender_word = {"female": "woman", "male": "man", "neutral": "person"}.get(char.gender, "person")
    if char.age_group == "child":
        gender_word = {"female": "girl", "male": "boy", "neutral": "child"}.get(char.gender, "child")

    hair_words = {
        "long_straight": "long straight dark hair past shoulders",
        "long_wavy": "long wavy dark hair",
        "ponytail": "dark hair tied back in a neat ponytail",
        "bob": "chin-length dark bob hair with bangs",
        "bun": "dark hair tied in a neat bun",
        "short_neat": "neat short dark hair",
        "short_spiky": "short textured dark hair",
        "side_part": "short side-parted dark hair",
        "bald": "clean shaved bald head",
    }.get(char.hair_style, "neat dark hair")

    acc_words = {
        "glasses": ", wearing thin dark-rimmed glasses",
        "raincoat": ", wearing a dark hooded raincoat",
        "scarf": ", wearing a muted scarf around the neck",
        "tie": ", wearing a dark collared shirt and tie",
        "hat": ", wearing a classic dark brimmed hat",
        "bicorne": ", wearing a historical dark bicorne hat",
        "earrings": ", wearing small subtle earrings",
        "none": "",
    }.get(char.accessory, "")

    outfit = char.outfit_summary or f"wearing muted {char.shirt_color} clothing"
    return (
        f"{char.name} ({age_words} {gender_word}, {hair_words}, {outfit}{acc_words}; "
        f"keep exact same gender, face, hairstyle, and outfit in every scene)"
    )


_HUMAN_ACTION_RE = re.compile(
    r"\b(?:nói|hỏi|đáp|bước|nhìn|cười|khóc|ngồi|nằm|quay|chạy|đứng|gọi|thì\s+thào|lùi\s+lại|mặc|đeo|"
    r"said|asked|replied|walked|looked|smiled|cried|sat|stood|ran|called|whispered|wore|opened|froze)\b",
    re.I,
)


def _find_proper_name_candidates(shots: list[Shot], raw_input: str) -> dict[str, int]:
    """Detect recurring human given names from narration + visual directions (excluding motion graphics)."""
    counts: dict[str, int] = {}
    human_evidenced: set[str] = set()
    texts: list[str] = []
    for shot in shots:
        if shot.shot_type == "motion_graphic":
            continue
        if shot.visual_description_vi:
            texts.append(shot.visual_description_vi)
        if shot.narration_vi:
            texts.append(shot.narration_vi)
        if shot.narration_en and shot.narration_en != shot.narration_vi:
            texts.append(shot.narration_en)
    if not texts and raw_input:
        texts.append(_strip_meta_notes(raw_input))

    # Pattern 1: Title + Capitalized Name (e.g., "Cô Lan", "Anh Minh", "Bác sĩ Hùng", "Dr. Elena")
    titled_re = re.compile(
        r"\b(?:cô|chị|anh|ông|bà|chú|bác|em|bác\s+sĩ|thầy|mr\.?|ms\.?|mrs\.?|dr\.?)\s+"
        r"([A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠ-Ỹ][a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]{1,16})\b"
    )
    # Pattern 2: Mid-sentence capitalized single word OR known name anywhere
    cap_word_re = re.compile(
        r"(?<![.!?:…\n\"“])\s+([A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠ-Ỹ][a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]{1,16})\b"
    )
    any_cap_re = re.compile(
        r"\b([A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠ-Ỹ][a-zàáâãèéêìíòóôõùúăđĩũơưạ-ỹ]{1,16})\b"
    )

    for text in texts:
        for m in titled_re.finditer(text):
            w = m.group(1)
            if w.lower() not in _NON_NAME_WORDS:
                counts[w] = counts.get(w, 0) + 3
                human_evidenced.add(w.casefold())
        for m in cap_word_re.finditer(text):
            w = m.group(1)
            if w.lower() not in _NON_NAME_WORDS:
                counts[w] = counts.get(w, 0) + 1
                win = text[max(0, m.start() - 25) : min(len(text), m.end() + 45)]
                if _HUMAN_ACTION_RE.search(win) or _FEMALE_CONTEXT_RE.search(win) or _MALE_CONTEXT_RE.search(win):
                    human_evidenced.add(w.casefold())
        for m in any_cap_re.finditer(text):
            w = m.group(1)
            low = w.lower()
            if low in _NON_NAME_WORDS:
                continue
            if low in _FEMALE_NAMES or low in _MALE_NAMES:
                counts[w] = counts.get(w, 0) + 2
                human_evidenced.add(w.casefold())

    # Keep candidates that appear convincingly (>= 2 weighted score) AND have human evidence.
    merged: dict[str, tuple[str, int]] = {}
    for word, score in counts.items():
        if score < 2 or word.casefold() not in human_evidenced:
            continue
        key = word.casefold()
        if key not in merged or score > merged[key][1]:
            merged[key] = (word, score)
    return {orig: sc for orig, sc in merged.values()}


def _allocate_profile(
    *,
    char_id: str,
    name: str,
    aliases: list[str],
    gender: str,
    role: str,
    contexts: list[str],
    gender_counters: dict[str, int],
    preferred_hair: str = "",
    default_acc: str = "none",
    overrides: dict[str, Any] | None = None,
) -> CharacterProfile:
    overrides = overrides or {}
    traits = _infer_traits(name, gender, contexts, preferred_hair=preferred_hair, default_acc=default_acc)
    idx = gender_counters.get(gender, 0)
    gender_counters[gender] = idx + 1

    pool = _FEMALE_PALETTES if gender == "female" else (_MALE_PALETTES if gender == "male" else _NEUTRAL_PALETTES)
    shirt_color, accent_color, hair_color, default_hair, default_outfit = pool[idx % len(pool)]

    hair_style = overrides.get("hair_style") or traits["hair_style"] or default_hair
    valid_hair = {
        "short_neat", "short_spiky", "side_part", "long_straight", "long_wavy", "ponytail", "bob", "bun", "bald"
    }
    if hair_style not in valid_hair:
        hair_style = default_hair

    # Keep male/female silhouettes unmistakably distinct unless explicitly overridden.
    if gender == "female" and hair_style in ("short_neat", "short_spiky", "side_part") and not overrides.get("hair_style"):
        hair_style = default_hair
    if gender == "male" and hair_style in ("long_straight", "long_wavy", "ponytail", "bun") and not overrides.get("hair_style"):
        hair_style = default_hair

    hex_re = re.compile(r"^#[0-9a-fA-F]{6}$")
    final_shirt = overrides.get("shirt_color") if hex_re.match(str(overrides.get("shirt_color") or "")) else (
        traits["shirt_override"] or shirt_color
    )
    final_hair_color = overrides.get("hair_color") if hex_re.match(str(overrides.get("hair_color") or "")) else hair_color
    final_accent = overrides.get("accent_color") if hex_re.match(str(overrides.get("accent_color") or "")) else accent_color

    valid_acc = {"none", "glasses", "hat", "bicorne", "scarf", "raincoat", "tie", "earrings"}
    final_acc = overrides.get("accessory") if overrides.get("accessory") in valid_acc else traits["accessory"]
    valid_age = {"child", "young_adult", "adult", "elder"}
    final_age = overrides.get("age_group") if overrides.get("age_group") in valid_age else traits["age_group"]
    valid_role = {"protagonist", "supporting", "antagonist", "narrator"}
    final_role = role if role in valid_role else "supporting"

    clean_aliases = []
    seen = set()
    for a in [name, *aliases]:
        s = str(a or "").strip()
        if s and s.casefold() not in seen:
            seen.add(s.casefold())
            clean_aliases.append(s)

    profile = CharacterProfile(
        id=char_id,
        name=name,
        aliases=clean_aliases[:12],
        role=final_role,  # type: ignore[arg-type]
        gender=gender if gender in ("female", "male", "neutral") else "neutral",  # type: ignore[arg-type]
        age_group=final_age,  # type: ignore[arg-type]
        hair_style=hair_style,  # type: ignore[arg-type]
        hair_color=final_hair_color,
        shirt_color=final_shirt,
        accent_color=final_accent,
        accessory=final_acc,  # type: ignore[arg-type]
        outfit_summary=str(overrides.get("outfit_summary") or traits["outfit_override"] or default_outfit)[:160],
        visual_anchor_en=str(overrides.get("visual_anchor_en") or "")[:320],
        reference_image_url=overrides.get("reference_image_url"),
    )
    if not profile.visual_anchor_en:
        profile.visual_anchor_en = _build_visual_anchor_en(profile)[:320]
    return profile


def extract_character_bible(
    shots: list[Shot],
    raw_input: str = "",
    llm_characters: list[dict[str, Any]] | None = None,
) -> list[CharacterProfile]:
    """Build a deterministic, deduplicated, project-wide cast list with locked appearances."""
    clean_raw = _strip_meta_notes(raw_input)
    all_contexts: list[str] = []
    for shot in shots:
        if shot.shot_type == "motion_graphic":
            continue
        for field in (shot.visual_description_vi, shot.narration_vi, shot.narration_en):
            if field:
                all_contexts.extend(_extract_sentences(field))
    if not all_contexts and clean_raw:
        all_contexts.extend(_extract_sentences(clean_raw))
    full_blob = "\n".join(all_contexts)

    characters: list[CharacterProfile] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    gender_counters: dict[str, int] = {"female": 0, "male": 0, "neutral": 0}

    # 1. Merge LLM-supplied structured characters first (if present)
    for idx, raw_char in enumerate(llm_characters or []):
        if not isinstance(raw_char, dict):
            continue
        name = str(raw_char.get("name") or "").strip()
        if not name:
            continue
        cid = _slugify(str(raw_char.get("id") or name))
        if cid in seen_ids or name.casefold() in seen_names:
            continue
        explicit_g = str(raw_char.get("gender") or "").strip().lower()
        gender = _infer_gender_from_evidence(name, all_contexts, explicit_gender=explicit_g)
        role = str(raw_char.get("role") or ("protagonist" if idx == 0 else "supporting")).strip().lower()
        aliases = [str(a) for a in (raw_char.get("aliases") or []) if isinstance(a, str)]
        prof = _allocate_profile(
            char_id=cid,
            name=name,
            aliases=aliases,
            gender=gender,
            role=role,
            contexts=all_contexts,
            gender_counters=gender_counters,
            overrides=raw_char,
        )
        characters.append(prof)
        seen_ids.add(cid)
        seen_names.add(name.casefold())

    # 2. Detect recurring proper names across the entire script
    name_scores = _find_proper_name_candidates(shots, clean_raw)
    ordered_names = sorted(name_scores.items(), key=lambda item: (-item[1], full_blob.lower().find(item[0].lower())))
    for name, _score in ordered_names[:8]:
        cid = _slugify(name)
        if cid in seen_ids or name.casefold() in seen_names:
            continue
        gender = _infer_gender_from_evidence(name, all_contexts)
        role = "protagonist" if not characters else "supporting"
        prof = _allocate_profile(
            char_id=cid,
            name=name,
            aliases=[name],
            gender=gender,
            role=role,
            contexts=all_contexts,
            gender_counters=gender_counters,
        )
        characters.append(prof)
        seen_ids.add(cid)
        seen_names.add(name.casefold())

    # 3. Detect distinct role-based characters (e.g. Mẹ / Bố / Bác sĩ / Người đàn ông) if not already represented
    for arch in _ROLE_ARCHETYPES:
        if arch["id"] in seen_ids:
            continue
        if any(re.search(pat, full_blob, re.I) for pat in arch["patterns"]):
            # If the role title directly precedes an already-extracted named character (e.g. "Bác sĩ Hùng", "Dr. Elena"),
            # attach the role as an alias to that character instead of creating a duplicate person.
            if arch["id"] in ("bac_si", "canh_sat"):
                linked_owner = None
                for existing in characters:
                    role_name_pat = "|".join(re.escape(a) for a in arch["aliases"])
                    if re.search(rf"\b(?:{role_name_pat})\s+{re.escape(existing.name)}\b", full_blob, re.I):
                        linked_owner = existing
                        break
                if linked_owner is not None:
                    for alias in (f"{arch['name']} {linked_owner.name}",):
                        if alias.casefold() not in {a.casefold() for a in linked_owner.aliases}:
                            linked_owner.aliases.append(alias)
                    if linked_owner.accessory == "none" and arch.get("accessory"):
                        linked_owner.accessory = arch["accessory"]
                    continue
            # Skip generic "người phụ nữ" if we already created "me" who owns the rainy-woman alias,
            # or if a named female already exists and the generic phrase only refers to her.
            if arch["id"] == "nguoi_phu_nu" and "me" in seen_ids:
                continue
            if arch["id"] == "nguoi_phu_nu" and any(c.gender == "female" for c in characters):
                # Only add as separate character if narration contrasts them (e.g., "một người phụ nữ")
                if not re.search(r"\bmột\s+(?:người\s+phụ\s+nữ|cô\s+gái)\b", full_blob, re.I):
                    continue
            if arch["id"] == "nguoi_dan_ong" and any(c.gender == "male" for c in characters):
                if not re.search(r"\bmột\s+(?:người\s+đàn\s+ông|chàng\s+trai)\b", full_blob, re.I):
                    continue
            role = "protagonist" if not characters else "supporting"
            prof = _allocate_profile(
                char_id=arch["id"],
                name=arch["name"],
                aliases=arch["aliases"],
                gender=arch["gender"],
                role=role,
                contexts=all_contexts,
                gender_counters=gender_counters,
                preferred_hair=arch.get("preferred_hair", ""),
                default_acc=arch.get("accessory", "none"),
                overrides={"age_group": arch["age_group"]},
            )
            characters.append(prof)
            seen_ids.add(arch["id"])
            seen_names.add(arch["name"].casefold())

    # 4. Guarantee at least one locked protagonist when the script has human pronouns/subjects
    if not characters and re.search(
        r"\b(?:cô|anh|chị|tôi|họ|người|she|he|they|person|woman|man|girl|boy)\b",
        full_blob,
        re.I,
    ):
        female_hits = len(_FEMALE_CONTEXT_RE.findall(full_blob))
        male_hits = len(_MALE_CONTEXT_RE.findall(full_blob))
        default_gender = "female" if female_hits > male_hits else ("male" if male_hits > female_hits else "neutral")
        characters.append(
            _allocate_profile(
                char_id="protagonist",
                name="Nhân vật chính",
                aliases=[],
                gender=default_gender,
                role="protagonist",
                contexts=all_contexts,
                gender_counters=gender_counters,
            )
        )

    # Ensure exactly one protagonist if we have characters
    if characters and not any(c.role == "protagonist" for c in characters):
        characters[0].role = "protagonist"

    return characters


def _match_characters_in_text(text: str, characters: list[CharacterProfile]) -> list[str]:
    """Return character IDs mentioned in `text`, ordered by first occurrence."""
    if not text or not characters:
        return []
    hits: list[tuple[int, int, str]] = []
    # Strip quoted speech from a secondary check? No — we keep full text but score outside-quote mentions earlier.
    outside_quotes = re.sub(r'["“][^"”]*["”]', " ", text)
    for char in characters:
        best_pos: int | None = None
        best_priority = 2
        terms = [char.name, *char.aliases]
        for term in terms:
            clean = term.strip()
            if not clean:
                continue
            pat = re.compile(rf"(?<!\w){re.escape(clean)}(?!\w)", re.I)
            m_out = pat.search(outside_quotes)
            if m_out:
                if best_priority > 0 or best_pos is None or m_out.start() < best_pos:
                    best_priority = 0
                    best_pos = m_out.start()
                continue
            m_any = pat.search(text)
            if m_any and best_priority > 0:
                if best_priority > 1 or best_pos is None or m_any.start() < best_pos:
                    best_priority = 1
                    best_pos = m_any.start()
        if best_pos is not None:
            hits.append((best_priority, best_pos, char.id))

    hits.sort(key=lambda item: (item[0], item[1]))
    ordered: list[str] = []
    for _, _, cid in hits:
        if cid not in ordered:
            ordered.append(cid)
    return ordered


def _resolve_pronoun_fallback(
    text: str,
    characters: list[CharacterProfile],
    last_by_gender: dict[str, str],
    last_any: str,
) -> list[str]:
    """Resolve gender pronouns ('cô'/'she' -> active female, 'anh'/'he' -> active male) across scenes."""
    if not characters:
        return []
    by_id = {c.id: c for c in characters}
    female_chars = [c.id for c in characters if c.gender == "female"]
    male_chars = [c.id for c in characters if c.gender == "male"]

    resolved: list[str] = []
    clean = re.sub(r'["“][^"”]*["”]', " ", text or "")
    has_female_pron = bool(re.search(r"\b(?:cô|cô\s+ấy|chị|chị\s+ấy|nàng|she|her)\b", clean, re.I))
    has_male_pron = bool(re.search(r"\b(?:anh|anh\s+ấy|hắn|gã|chàng|he|him|his)\b", clean, re.I))
    has_pair_cue = bool(re.search(r"\b(?:hai\s+người|cả\s+hai|đôi\s+bạn|đối\s+diện|cùng\s+nhau|both\s+of\s+them|together)\b", clean, re.I))

    if has_female_pron:
        fid = last_by_gender.get("female") or (female_chars[0] if female_chars else "")
        if fid and fid in by_id and fid not in resolved:
            resolved.append(fid)
    if has_male_pron:
        mid = last_by_gender.get("male") or (male_chars[0] if male_chars else "")
        if mid and mid in by_id and mid not in resolved:
            resolved.append(mid)
    if has_pair_cue and len(resolved) < 2:
        for c in characters:
            if c.id not in resolved:
                resolved.append(c.id)
                if len(resolved) >= 2:
                    break
    if not resolved and last_any and last_any in by_id:
        resolved.append(last_any)
    if not resolved:
        protag = next((c.id for c in characters if c.role == "protagonist"), characters[0].id)
        resolved.append(protag)
    return resolved


def assign_characters_to_shots(characters: list[CharacterProfile], shots: list[Shot]) -> None:
    """Assign locked `character_ids` to every shot and every LineBeat using cross-scene coreference."""
    if not characters:
        return
    by_id = {c.id: c for c in characters}
    protag_id = next((c.id for c in characters if c.role == "protagonist"), characters[0].id)
    last_by_gender: dict[str, str] = {}
    for c in characters:
        if c.gender in ("female", "male") and c.gender not in last_by_gender:
            last_by_gender[c.gender] = c.id
    last_any = protag_id

    for shot in shots:
        if shot.shot_type == "motion_graphic":
            shot.character_ids = []
            continue
        # 1. Visual description has highest priority because it states who is physically on screen.
        visual_hits = _match_characters_in_text(shot.visual_description_vi, characters)
        # Filter out people only named inside a screen/caller-ID quote (e.g., 'cuộc gọi đến từ "Mẹ"').
        vis_no_quotes = re.sub(r'["“][^"”]*["”]', " ", shot.visual_description_vi or "")
        visual_direct = _match_characters_in_text(vis_no_quotes, characters)
        if visual_direct:
            visual_hits = visual_direct

        narration_blob = f"{shot.narration_vi} {shot.narration_en}".strip()
        narration_no_quotes = re.sub(r'["“][^"”]*["”]', " ", narration_blob)
        narr_hits = _match_characters_in_text(narration_no_quotes, characters)

        # Keep existing valid LLM-assigned character_ids if no stronger visual/narration hit contradicts them
        existing_valid = [cid for cid in shot.character_ids if cid in by_id]

        chosen: list[str] = []
        if visual_hits:
            chosen = visual_hits[:3]
        elif existing_valid:
            chosen = existing_valid[:3]
        elif narr_hits:
            chosen = narr_hits[:3]
        else:
            chosen = _resolve_pronoun_fallback(
                f"{shot.visual_description_vi} {narration_blob}",
                characters,
                last_by_gender,
                last_any,
            )

        # If the protagonist is physically in the scene alongside someone explicitly "outside the door/hallway",
        # keep the protagonist as primary [0] so the camera tracks them inside the room.
        if (
            len(chosen) >= 2
            and protag_id in chosen
            and chosen[0] != protag_id
            and re.search(r"ngoài\s+(?:cửa|hành\s+lang)|outside\s+the\s+door", shot.visual_description_vi or "", re.I)
        ):
            chosen = [protag_id, *[cid for cid in chosen if cid != protag_id]]

        # Preserve protagonist prominence when the visual explicitly centers them alongside another character.
        shot.character_ids = chosen[:4]
        if chosen:
            lead = by_id[chosen[0]]
            last_any = lead.id
            if lead.gender in ("female", "male"):
                last_by_gender[lead.gender] = lead.id
            for extra_id in chosen[1:]:
                extra = by_id[extra_id]
                if extra.gender in ("female", "male"):
                    last_by_gender[extra.gender] = extra.id

        # 2. Assign per-beat character_ids so beats inside the same shot can shift focus cleanly.
        if shot.line_beats:
            spoken = (shot.narration_vi or shot.narration_en or "").split()
            for idx, beat in enumerate(shot.line_beats):
                start_w = beat.word_index
                end_w = shot.line_beats[idx + 1].word_index if idx + 1 < len(shot.line_beats) else len(spoken)
                beat_phrase = " ".join(spoken[start_w:end_w]) if spoken else ""
                beat_text = f"{beat_phrase} {beat.headline} {beat.speech_text}".strip()
                beat_hits = _match_characters_in_text(re.sub(r'["“][^"”]*["”]', " ", beat_text), characters)
                if beat_hits:
                    # Keep shot's visual lead if beat only mentions someone in narration while shot visual focuses protagonist
                    if visual_direct and visual_direct[0] not in beat_hits and len(beat_hits) == 1:
                        beat.character_ids = [visual_direct[0], beat_hits[0]][:2] if beat.layout == "dialogue" else visual_direct[:2]
                    else:
                        beat.character_ids = beat_hits[:3]
                else:
                    beat.character_ids = list(shot.character_ids[:3])


def build_continuity_summary(characters: list[CharacterProfile], existing_continuity: str = "") -> str:
    """Build a compact English character Bible string for `project.continuity`."""
    if not characters:
        return existing_continuity
    lines = [f"- {c.visual_anchor_en}" for c in characters[:6] if c.visual_anchor_en]
    cast_block = "CHARACTER BIBLE (LOCKED ACROSS ALL SCENES): " + " | ".join(lines)
    if existing_continuity and "CHARACTER BIBLE" not in existing_continuity:
        combined = f"{cast_block}. {existing_continuity}"
    else:
        combined = cast_block
    return combined[:1200]


def ensure_project_characters(
    project: Project,
    llm_characters: list[dict[str, Any]] | None = None,
    *,
    force_rebuild: bool = False,
) -> list[CharacterProfile]:
    """Ensure `project.characters`, `shot.character_ids`, `beat.character_ids`, and `project.continuity` are populated."""
    if force_rebuild or not project.characters:
        project.characters = extract_character_bible(
            project.shots,
            raw_input=project.raw_input,
            llm_characters=llm_characters,
        )
    elif llm_characters:
        # Merge any newly supplied LLM characters without losing already-locked IDs.
        existing_ids = {c.id for c in project.characters}
        extra = extract_character_bible(project.shots, raw_input=project.raw_input, llm_characters=llm_characters)
        for char in extra:
            if char.id not in existing_ids:
                project.characters.append(char)
                existing_ids.add(char.id)

    if project.characters:
        assign_characters_to_shots(project.characters, project.shots)
        project.continuity = build_continuity_summary(project.characters, project.continuity)
    return project.characters


def build_shot_character_prompt(project: Project, shot: Shot, base_prompt: str) -> str:
    """Inject a strict, shot-specific CHARACTER LOCK block for ONLY the characters appearing in this shot."""
    if not project.characters:
        return base_prompt
    by_id = {c.id: c for c in project.characters}
    active = [by_id[cid] for cid in shot.character_ids if cid in by_id]
    if not active:
        return base_prompt

    if len(active) == 1:
        c = active[0]
        gender_lock = (
            "Solo female character — MUST stay female with exact same face, hair, and outfit."
            if c.gender == "female"
            else (
                "Solo male character — MUST stay male with exact same face, hair, and outfit."
                if c.gender == "male"
                else "Keep exact same character identity, hairstyle, and outfit."
            )
        )
        lock = f"CHARACTER LOCK: {c.visual_anchor_en}. {gender_lock}"
    else:
        parts = [f"({i}) {c.visual_anchor_en}" for i, c in enumerate(active[:3], 1)]
        lock = (
            f"MULTI-CHARACTER LOCK ({len(active[:3])} distinct characters, NEVER merge or swap their genders/outfits): "
            + "; ".join(parts)
            + "."
        )

    cleaned = (base_prompt or "").strip()
    if lock[:30] in cleaned:
        return cleaned
    return f"{lock} SCENE: {cleaned}" if cleaned else lock


def compact_character_hint(project: Project, shot: Shot) -> str:
    """Short character lock string (<=180 chars) for URL-constrained providers like Pollinations Flux."""
    if not project.characters:
        return ""
    by_id = {c.id: c for c in project.characters}
    active = [by_id[cid] for cid in shot.character_ids if cid in by_id]
    if not active:
        return ""
    snippets = []
    for c in active[:2]:
        g = "woman" if c.gender == "female" else ("man" if c.gender == "male" else "person")
        hair = c.hair_style.replace("_", " ")
        snippets.append(f"{c.name} ({g}, {hair}, {c.outfit_summary})")
    return "Consistent character: " + " and ".join(snippets) + ". "
