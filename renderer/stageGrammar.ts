import type { LineBeat } from './types';

export type StageEnvironment =
  | 'phone_listen'
  | 'phone_ring'
  | 'door_knock'
  | 'peephole'
  | 'closet_ajar'
  | 'hand_shoulder'
  | 'rain_room'
  | 'hallway'
  | 'hospital'
  | 'laboratory'
  | 'office'
  | 'classroom'
  | 'police_board'
  | 'cafe_diner'
  | 'street_night'
  | 'ocean_deck'
  | 'snow_mountain'
  | 'forest_mist'
  | 'strategy_map'
  | 'living_room';

export function detectStageEnvironment(
  visualBlob: string,
  fullBlob: string,
  world: LineBeat['world'],
  safeOverride = false,
): StageEnvironment {
  const combined = `${visualBlob} ${fullBlob}`;
  if (!safeOverride) {
    if (/bàn tay|đặt lên vai|sát tai|đừng quay lại|hand.*shoulder/.test(combined)) return 'hand_shoulder';
    if (/tủ quần áo|tủ kín|hé mở|quay đầu lại|wardrobe|closet/.test(combined)) return 'closet_ajar';
    if (/mắt thần|ngoài hành lang.*ướt sũng|peephole/.test(visualBlob)) return 'peephole';
  }

  // Genre-spanning stage detection (prioritizing explicit visual descriptions)
  if (/bệnh viện|phòng bệnh|giường bệnh|cấp cứu|nhịp tim|y tá|phòng mổ|hospital|clinic|icu|patient/.test(combined)) {
    return 'hospital';
  }
  if (/phòng thí nghiệm|xét nghiệm|ống nghiệm|kính hiển vi|mẫu vật|laboratory|lab\b|microscope/.test(combined)) {
    return 'laboratory';
  }
  if (/đồn cảnh sát|thẩm vấn|manh mối|hồ sơ vụ án|tòa án|interrogation|detective|evidence|clue|police/.test(combined)) {
    return 'police_board';
  }
  if (/quán cà phê|tiệm cà phê|nhà hàng|bàn góc|tách cà phê|cafe|coffee|diner|restaurant/.test(combined)) {
    return 'cafe_diner';
  }
  if (/văn phòng|phòng họp|công ty|màn hình máy tính|laptop|doanh nghiệp|chứng khoán|office|meeting|startup|corporate/.test(combined)) {
    return 'office';
  }
  if (/lớp học|trường học|thư viện|kệ sách|giảng đường|classroom|library|school|bookshelf/.test(combined)) {
    return 'classroom';
  }

  if (/lùi lại|bịt.*miệng|khuôn mặt/.test(visualBlob)) {
    if (/áp điện thoại|vào tai/.test(visualBlob)) return 'phone_listen';
    if (/hành lang|hallway|corridor/.test(visualBlob)) return 'hallway';
    if (/đèn đường|ngoài phố|street/.test(visualBlob)) return 'street_night';
    return 'rain_room';
  }

  if (!safeOverride && /cánh cửa|tay nắm cửa|gõ cửa|tiếng gõ|door|knock/.test(visualBlob) && !/điện thoại|tủ|quán/.test(visualBlob)) {
    return 'door_knock';
  }
  if (/áp điện thoại|vào tai|nghe máy|giọng.*thì thào/.test(combined)) return 'phone_listen';
  if (/hành lang|dãy phòng|hallway|corridor/.test(combined)) return 'hallway';
  if (/đèn đường|con phố|vỉa hè|ngã tư|street|alley|sidewalk|downtown/.test(combined) || world === 'city') {
    return 'street_night';
  }
  if (/đại dương|boong tàu|con tàu|sóng biển|ngoài khơi|ocean|ship|deck|sea\b|waves/.test(combined) || world === 'sea' || world === 'deep') {
    return 'ocean_deck';
  }
  if (/tuyết|băng giá|mùa đông|núi tuyết|snow|blizzard|winter/.test(combined) || world === 'snow' || world === 'peak') {
    return 'snow_mountain';
  }
  if (/khu rừng|rừng sâu|cây thông|forest|woods|jungle/.test(combined) || world === 'forest') {
    return 'forest_mist';
  }
  if (/bản đồ|chiến dịch|biên giới|lục địa|tọa độ|map\b|border|continent/.test(combined) || world === 'map') {
    return 'strategy_map';
  }
  if (/phòng trọ|giường|đêm mưa|cửa sổ mưa|bedroom/.test(visualBlob)) return 'rain_room';
  if (/điện thoại rung|cuộc gọi đến|mẹ đang gọi|màn hình điện thoại|phone ring/.test(combined)) return 'phone_ring';
  if (!safeOverride && /cánh cửa|tay nắm cửa|tiếng gõ|tiếng đập|cốc\.|đập dồn dập/.test(combined)) return 'door_knock';

  return 'living_room';
}
