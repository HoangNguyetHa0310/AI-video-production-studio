const el = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });
const statusLabels = {
  created: 'Đang khởi tạo', parsing: 'Đang chia cảnh', ready_to_generate: 'Đã chia cảnh',
  generating_assets: 'Đang tạo hình và thu âm', assets_ready: 'Sẵn sàng xuất video',
  rendering: 'Đang xuất video', completed: 'Hoàn tất', needs_review: 'Cần kiểm tra', error: 'Có lỗi',
};
const reviewLabels = { draft: 'Bản nháp', review: 'Chờ duyệt', approved: 'Đã duyệt', locked: 'Đã khóa' };
const qualityLabels = {
  file_ok: 'Tệp xuất MP4', subtitles_ok: 'Phụ đề SRT', video_ok: 'Luồng hình ảnh',
  audio_ok: 'Luồng âm thanh', dimensions_ok: 'Độ phân giải 1080p', duration_ok: 'Khớp thời lượng',
  self_qa_ok: 'Quét toàn bộ khung hình', thumbnail_ok: 'Ảnh bìa 1280 × 720',
  editorial_ok: 'Kiểm duyệt nhịp & cảnh',
};
const syncProviderCards = () => {
  const select = document.getElementById('providerSelect');
  if (!select) return;
  const val = select.value;
  document.querySelectorAll('[data-provider-card]').forEach((card) => {
    const key = card.dataset.providerCard;
    const active = key === val || (key === 'archive' && val === 'library') || (key === 'auto' && ['gemini', 'openai', 'mflux'].includes(val));
    card.classList.toggle('is-active', active);
    card.setAttribute('aria-pressed', active ? 'true' : 'false');
  });
};
document.querySelectorAll('[data-provider-card]').forEach((card) => {
  card.addEventListener('click', () => {
    const select = document.getElementById('providerSelect');
    if (!select) return;
    select.value = card.dataset.providerCard;
    select.dispatchEvent(new Event('change', { bubbles: true }));
    syncProviderCards();
  });
});
document.getElementById('providerSelect')?.addEventListener('change', syncProviderCards);
syncProviderCards();

const visualModeLabels = {
  data_race: 'Star-Trail Race',
  motion_graphic_ui: 'Explainer UI',
  '2d_documentary': '2D Documentary',
  hybrid: 'Hybrid',
};
const presetCopy = {
  clean_explainer_ui: ['Giải thích trực quan', 'Dùng thẻ thông tin và từ khóa để diễn giải một chủ đề.'],
  star_trail_race: ['Cuộc đua dữ liệu', 'So sánh điểm số và theo dõi thứ hạng thay đổi theo thời gian.'],
  dark_documentary_2d: ['Phim tài liệu 2D', 'Kể chuyện qua tranh minh họa, chuyển động máy và đồ họa.'],
};
const presetName = preset => presetCopy[preset.id]?.[0] || preset.name;
const busyStatuses = new Set(['created', 'parsing', 'generating_assets', 'rendering']);
const state = {
  hasFal: false, projectId: '', project: null, projects: [], pollTimer: null,
  referenceBrief: '', referenceRequest: null, previewRatio: '', shotSnapshot: '',
  shotDrafts: new Map(), actionPending: false, routeVersion: 0,
  initializedRatio: false, preview: null, stylePresets: [], templateVideos: [], selectedPresetId: 'dark_documentary_2d',
};

async function api(path, { method = 'GET', body, signal } = {}) {
  const multipart = body instanceof FormData;
  const response = await fetch(path, {
    method, signal,
    headers: body && !multipart ? { 'Content-Type': 'application/json' } : undefined,
    body: multipart || !body ? body : JSON.stringify(body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join('. ') : detail || 'Không kết nối được với studio. Hãy thử lại.');
  }
  return data;
}

function feedback(id, message, kind = '') {
  const box = el(id);
  if (!box) return;
  box.textContent = message;
  box.dataset.kind = kind;
  box.hidden = !message;
}

function toast(message, kind = 'success') {
  CineUI.notify(message, kind);
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[char]));
}

function mediaPath(value) {
  if (typeof value !== 'string' || !value.startsWith('/media/')) return '';
  const url = new URL(value, location.origin);
  return url.origin === location.origin && url.pathname.startsWith('/media/') ? url.pathname + url.search : '';
}

function icon(name) {
  return `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`;
}

/* ── Style Presets & Video Templates ──────────────────────────────────────── */
function updateActivePresetBadge() {
  const badge = el('activePresetBadge');
  if (!badge) return;
  const preset = state.projectId ? state.project?.style_snapshot : state.stylePresets.find(p => p.id === state.selectedPresetId);
  if (preset) {
    const provider = state.projectId ? state.project?.visual_provider : el('providerSelect').value;
    badge.textContent = ['line_art', 'bouzuu_comic'].includes(provider) && !['motion_graphic_ui', 'data_race'].includes(preset.visual_mode)
      ? 'Hoạt hình nét vẽ 2D' : presetName(preset);
    badge.hidden = false;
  } else {
    badge.hidden = true;
  }
}

function renderTemplateVideos() {
  const list = el('templateVideoList');
  const count = el('templateVideoCount');
  if (!list || !count) return;
  count.textContent = number.format(state.templateVideos.length);
  if (!state.templateVideos.length) {
    list.innerHTML = '<p class="library-empty">Bỏ file .mp4 vào <code>video-template/</code> để phân tích phong cách.</p>';
    return;
  }
  list.innerHTML = state.templateVideos.map((item) => `
    <div class="template-video-item">
      <span class="template-video-name">${escapeHtml(item.filename)}</span>
      <div class="template-video-meta">
        <span>${number.format(item.size_mb)} MB</span>
        <button type="button" class="button button-small button-soft" data-extract="${escapeHtml(item.filename)}">Phân tích</button>
      </div>
    </div>`).join('');
}

function renderStylePresets() {
  const grid = el('stylePresetGrid');
  if (!grid) return;
  if (!state.stylePresets.length) {
    grid.innerHTML = '<p class="library-empty">Chưa có Style Preset nào.</p>';
    return;
  }
  if (!state.stylePresets.some((p) => p.id === state.selectedPresetId)) {
    state.selectedPresetId = state.stylePresets[0].id;
  }
  grid.innerHTML = state.stylePresets.map((preset) => {
    const selected = preset.id === state.selectedPresetId;
    const modeLabel = preset.locked ? visualModeLabels[preset.visual_mode] || preset.visual_mode : 'Chưa khóa';
    return `
      <button type="button" class="preset-card" role="radio" aria-checked="${selected}" data-preset="${escapeHtml(preset.id)}">
        <div class="preset-art" data-mode="${escapeHtml(preset.visual_mode)}" aria-hidden="true"><span></span>${icon('check')}</div>
        <div class="preset-card-top">
          <span class="preset-swatches" aria-hidden="true">
            <span class="swatch" style="background:${escapeHtml(preset.bg_color)}"></span>
            <span class="swatch" style="background:${escapeHtml(preset.accent_color)}"></span>
            <span class="swatch" style="background:${escapeHtml(preset.text_color)}"></span>
          </span>
          <span class="preset-mode-badge">${escapeHtml(modeLabel)}</span>
        </div>
        <strong>${escapeHtml(presetName(preset))}</strong>
        <p>${escapeHtml(presetCopy[preset.id]?.[1] || preset.description || 'Mẫu phong cách của bạn.')}</p>
        <div class="preset-card-foot">
          <span>Nhịp ${number.format(preset.min_cut_sec)}–${number.format(preset.max_cut_sec)}s</span>
          <span>${escapeHtml(preset.aspect_ratio)}</span>
        </div>
      </button>`;
  }).join('');
  const selected = grid.querySelector('[aria-checked="true"]');
  if (selected && grid.scrollWidth > grid.clientWidth) {
    grid.scrollLeft += selected.getBoundingClientRect().left - grid.getBoundingClientRect().left - 3;
  }
  updateDrawingMode();
  el('raceTableHint').hidden = !state.stylePresets.some(p => p.id === state.selectedPresetId && p.visual_mode === 'data_race');
}

function selectPreset(presetId) {
  state.selectedPresetId = presetId;
  const preset = state.stylePresets.find((p) => p.id === presetId);
  if (preset) {
    const form = el('productionForm');
    if (form?.elements?.aspectRatio) form.elements.aspectRatio.value = preset.aspect_ratio || '16:9';
  }
  renderStylePresets();
}

async function refreshStylePresets() {
  try {
    const data = await api('/api/style-presets');
    state.stylePresets = data.presets || [];
    state.templateVideos = data.template_videos || [];
    renderTemplateVideos();
    if (!state.initializedRatio && state.stylePresets.length) {
      selectPreset(state.selectedPresetId);
      state.initializedRatio = true;
    } else renderStylePresets();
  } catch (error) {
    toast(error.message, 'error');
  }
}

async function extractPresetFromTemplate(filename, button) {
  button.disabled = true;
  const originalText = button.textContent;
  button.textContent = 'Đang phân tích…';
  try {
    const preset = await api('/api/style-presets/extract', {
      method: 'POST',
      body: { filename },
    });
    toast(preset.locked ? `Đã nhận diện ${visualModeLabels[preset.visual_mode]}` :
      'Mẫu chưa đủ rõ. Chọn kiểu dựng bên dưới hoặc tiếp tục với chế độ kết hợp.');
    await refreshStylePresets();
    selectPreset(preset.id);
    if (state.projectId) location.hash = '';
    if (compactScreen.matches) showSidebar(false);
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    button.disabled = false;
    button.textContent = originalText;
  }
}

/* ── Create Form ──────────────────────────────────────────────────────────── */
function updateDrawingMode() {
  const mode = el('providerSelect').value;
  const line = mode === 'line_art' || mode === 'bouzuu_comic';
  const preset = state.stylePresets.find(p => p.id === state.selectedPresetId);
  const graphic = ['data_race', 'motion_graphic_ui'].includes(preset?.visual_mode);
  el('lineExample').hidden = el('lineHint').hidden = !line || graphic;
  el('optionsTitle').textContent = graphic ? presetName(preset) : line ? 'Hoạt hình nét vẽ 2D' : 'Thiết lập video';
  el('styleSelect').closest('label').hidden = line;
  el('sourceNotice').hidden = !['library', 'archive'].includes(mode);
  setText('sourceNotice', 'Chế độ tư liệu cần ảnh phù hợp và duyệt ảnh trước khi xuất.');
  updateActivePresetBadge();
}

function updateEditor() {
  const idea = el('productionForm').elements.inputMode.value === 'idea';
  document.querySelector('.duration-picker').hidden = !idea;
  el('lineHint').textContent = idea ? 'Studio sẽ viết lời và dựng theo thời lượng bạn chọn.' : 'Giọng đọc và thời lượng theo kịch bản.';
  el('rawInputLabel').textContent = idea ? 'Nội dung ý tưởng' : 'Nội dung kịch bản';
  el('rawInput').placeholder = idea
    ? 'Ví dụ: Video 3 phút phân tích 4 năm cạnh tranh AI (2022–2026) với 16 lần đổi ngôi số 1 giữa OpenAI, Anthropic, Google và DeepSeek...'
    : 'Dán lời bình vào đây…\n\nVí dụ\nVì sao ngôi sao trên đỉnh núi vẫn sáng? Anh bước qua rừng thông. Khi bình minh lên, anh giơ tay chào mặt trời.';
  el('inputHint').textContent = idea
    ? 'Studio sẽ chia cảnh theo thời lượng bạn chọn.'
    : 'Mặc định Studio đọc nguyên lời bình của bạn.';
  el('inputCount').textContent = `${number.format(el('rawInput').value.length)} ký tự`;
}

async function loadRaceSample() {
  const previous = el('rawInput').value;
  if (previous.trim() && !await CineUI.ask({
    title: 'Thay nội dung đang viết?', action: 'Dùng mẫu',
    description: 'Nội dung trong ô nhập sẽ được thay bằng mẫu Cuộc đua AI (Star-Trail).',
  })) return;
  selectPreset('star_trail_race');
  const form = el('productionForm');
  form.elements.inputMode.value = 'idea';
  if (form.elements.targetDuration) form.elements.targetDuration.value = '120';
  el('rawInput').value =
    'Video 2 phút về 4 năm cạnh tranh AI (2022–2026): 16 lần đổi ngôi số 1 trên bảng xếp hạng giữa OpenAI (ChatGPT, GPT-4, GPT-4o, o1), Anthropic (Claude 3 Opus, Claude 3.5 Sonnet, Claude Opus 4.6), Google (Gemini 2.5 Pro, Gemini 3 Pro), DeepSeek-R1 (gây cú sốc Nvidia bốc hơi 590 tỷ USD, -17%), xAI (Grok 3) và Meta (Llama 3).';
  el('rawInput').dispatchEvent(new Event('input'));
  el('rawInput').focus();
}

async function loadSample() {
  const button = el('loadSampleBtn');
  const previous = el('rawInput').value;
  if (previous.trim() && !await CineUI.ask({
    title: 'Thay nội dung đang viết?', action: 'Dùng mẫu',
    description: 'Nội dung trong ô nhập sẽ được thay bằng kịch bản mẫu.',
  })) return;
  button.disabled = true;
  try {
    const data = await api('/api/sample-script');
    if (el('rawInput').value !== previous) return;
    selectPreset('dark_documentary_2d');
    el('productionForm').elements.inputMode.value = 'script';
    el('rawInput').value = data.content || '';
    el('rawInput').dispatchEvent(new Event('input'));
    el('rawInput').focus();
  } catch (error) {
    feedback('productionError', error.message, 'error');
  } finally {
    button.disabled = false;
  }
}

function resetReference() {
  state.referenceRequest?.abort();
  state.referenceRequest = null;
  state.referenceBrief = '';
  el('analyzeReferenceBtn').disabled = false;
  el('referenceBriefBox').textContent = '';
  el('referenceBriefBox').hidden = true;
  el('clearReferenceBtn').hidden = true;
  feedback('referenceStatus', '');
}

async function analyzeReference() {
  const file = el('referenceFile').files[0];
  if (!file || !el('referenceRightsCheck').checked) {
    feedback('referenceStatus', file ? 'Hãy xác nhận quyền sử dụng tệp.' : 'Hãy chọn tệp video để phân tích.', 'error');
    el(file ? 'referenceRightsCheck' : 'referenceFile').focus();
    return;
  }
  if (!el('referenceUrl').checkValidity()) {
    feedback('referenceStatus', 'Nhập một link YouTube hoặc TikTok hợp lệ.', 'error');
    el('referenceUrl').focus();
    return;
  }

  resetReference();
  const request = new AbortController();
  state.referenceRequest = request;
  el('analyzeReferenceBtn').disabled = true;
  feedback('referenceStatus', 'Đang đo nhịp cắt…');
  const body = new FormData();
  body.append('source_url', el('referenceUrl').value.trim());
  body.append('rights_confirmed', 'true');
  body.append('video_file', file);
  try {
    const data = await api('/api/reference-analysis', { method: 'POST', body, signal: request.signal });
    if (state.referenceRequest !== request) return;
    state.referenceBrief = data.reference_brief || '';
    feedback('referenceStatus', `Đã phân tích ${number.format(data.scene_count)} cảnh. Kết quả sẽ được dùng làm nhịp tham khảo.`);
    el('referenceBriefBox').textContent = state.referenceBrief;
    el('referenceBriefBox').hidden = !state.referenceBrief;
    el('clearReferenceBtn').hidden = false;
  } catch (error) {
    if (state.referenceRequest === request) feedback('referenceStatus', error.message, 'error');
  } finally {
    if (state.referenceRequest === request) {
      state.referenceRequest = null;
      el('analyzeReferenceBtn').disabled = false;
    }
  }
}

async function startProduction(event) {
  event.preventDefault();
  const form = el('productionForm');
  const raw = el('rawInput').value.trim();
  if (!raw) {
    feedback('productionError', 'Nhập kịch bản hoặc ý tưởng trước khi sản xuất.', 'error');
    el('rawInput').setAttribute('aria-invalid', 'true');
    el('rawInput').focus();
    return;
  }
  if (state.referenceRequest) {
    feedback('productionError', 'Video tham chiếu đang được phân tích. Hãy đợi kết quả trước khi sản xuất.', 'error');
    return;
  }
  const button = el('startProductionBtn');
  if (button.disabled) return;
  const label = button.querySelector('span');
  button.disabled = true;
  label.textContent = 'Đang khởi tạo…';
  feedback('productionError', '');
  const targetDur = Number(form.elements.targetDuration?.value || 0) || null;
  try {
    const project = await api('/api/projects', {
      method: 'POST',
      body: {
        raw_input: raw,
        reference_brief: state.referenceBrief,
        input_mode: form.elements.inputMode.value,
        aspect_ratio: form.elements.aspectRatio.value,
        language: el('languageSelect')?.value || 'en',
        voice_id: el('voiceSelect').value,
        visual_style: el('styleSelect').value,
        style_preset_id: state.selectedPresetId || '',
        target_duration_sec: form.elements.inputMode.value === 'idea' ? targetDur : null,
        visual_provider: el('providerSelect').value,
        subtitles_enabled: el('subtitlesCheck').checked,
        auto_run_full_pipeline: true,
      },
    });
    el('referencePanel').open = false;
    resetReference();
    // A previous advanced or paid mode must never be carried into the next script.
    form.reset();
    selectPreset('dark_documentary_2d');
    populateVoicesForLanguage(el('languageSelect').value);
    el('createSettings').open = false;
    updateEditor();
    location.hash = projectLink(project.id);
    void refreshProjects();
  } catch (error) {
    feedback('productionError', error.message, 'error');
  } finally {
    button.disabled = false;
    label.textContent = 'Sản xuất video';
  }
}

/* ── Routing & Project Library ────────────────────────────────────────────── */
function projectLink(id) { return `#project/${encodeURIComponent(id)}`; }
function projectPath(id) { return `/api/projects/${encodeURIComponent(id)}`; }

function renderProjectLibrary() {
  if (!state.selectedProjects) state.selectedProjects = new Set();
  const validIds = new Set(state.projects.map(p => p.id));
  for (const id of [...state.selectedProjects]) {
    if (!validIds.has(id)) state.selectedProjects.delete(id);
  }
  const normalize = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replaceAll('đ', 'd');
  const term = normalize(el('projectSearch').value.trim());
  const projects = state.projects.filter(p => normalize(p.title).includes(term));
  el('projectCount').textContent = number.format(projects.length);

  const selectable = projects.filter(p => !busyStatuses.has(p.status));
  const selectedInView = selectable.filter(p => state.selectedProjects.has(p.id));
  const selectAllEl = el('selectAllProjects');
  if (selectAllEl) {
    selectAllEl.checked = selectable.length > 0 && selectedInView.length === selectable.length;
    selectAllEl.indeterminate = selectedInView.length > 0 && selectedInView.length < selectable.length;
    selectAllEl.disabled = selectable.length === 0;
  }
  const bulkBtn = el('deleteSelectedProjectsBtn');
  if (bulkBtn) {
    const count = state.selectedProjects.size;
    bulkBtn.hidden = count === 0;
    const countEl = el('selectedProjectCount');
    if (countEl) countEl.textContent = String(count);
  }

  if (!projects.length) {
    el('projectList').innerHTML = term ? '<p class="library-empty">Không tìm thấy dự án.</p>' : '<p class="library-empty">Video bạn tạo sẽ xuất hiện ở đây.</p>';
    return;
  }
  el('projectList').innerHTML = projects.map((project) => {
    const busy = busyStatuses.has(project.status);
    const checked = state.selectedProjects.has(project.id);
    return `
    <div class="project-row${checked ? ' is-selected' : ''}">
      <input type="checkbox" class="project-select-cb" data-select-project="${escapeHtml(project.id)}" ${checked ? 'checked' : ''} ${busy ? 'disabled' : ''} aria-label="Chọn dự án ${escapeHtml(project.title)}">
      <a class="project-item project-link" href="${projectLink(project.id)}" ${project.id === state.projectId ? 'aria-current="page"' : ''}>
        <span class="project-item-title" title="${escapeHtml(project.title)}">${escapeHtml(project.title)}</span>
        <span class="project-item-meta">
          <span class="status-chip" data-status="${escapeHtml(project.status)}"></span>
          ${escapeHtml(project.aspect_ratio)} · ${escapeHtml(statusLabels[project.status] || project.status)}
        </span>
      </a>
      <button type="button" class="project-action-btn" data-rename-project="${escapeHtml(project.id)}" title="Đổi tên dự án" aria-label="Đổi tên dự án ${escapeHtml(project.title)}">
        ${icon('edit')}
      </button>
      <button type="button" class="project-delete-btn" data-delete-project="${escapeHtml(project.id)}" ${busy ? 'disabled title="Đợi dự án xử lý xong để xóa"' : 'title="Xóa dự án này"'} aria-label="Xóa dự án ${escapeHtml(project.title)}">
        ${icon('trash')}
      </button>
    </div>`;
  }).join('');
}

async function renameProject(projectId) {
  const proj = state.projects.find((p) => p.id === projectId);
  if (!proj) return;
  const nextTitle = window.prompt('Nhập tên mới cho dự án:', proj.title || '');
  if (nextTitle === null) return;
  const trimmed = nextTitle.trim();
  if (!trimmed || trimmed === proj.title) return;
  try {
    await api(projectPath(projectId), { method: 'PATCH', body: { title: trimmed } });
    if (state.project && state.project.id === projectId) {
      state.project.title = trimmed;
      setText('projectTitle', trimmed);
    }
    toast(`Đã đổi tên thành "${trimmed}".`);
    await refreshProjects();
  } catch (error) {
    toast(error.message || 'Không thể đổi tên dự án.', 'error');
  }
}

async function deleteSelectedProjects() {
  if (!state.selectedProjects || !state.selectedProjects.size) return;
  const ids = [...state.selectedProjects].filter((id) => {
    const p = state.projects.find((x) => x.id === id);
    return p && !busyStatuses.has(p.status);
  });
  if (!ids.length) return;
  if (!await CineUI.ask({
    title: `Xóa ${ids.length} dự án đã chọn?`,
    subject: `${ids.length} dự án`,
    danger: true,
    action: `Xóa ${ids.length} dự án`,
    description: 'Toàn bộ kịch bản, tài nguyên và bản xuất của các dự án đã chọn sẽ bị xóa vĩnh viễn.',
  })) return;
  let deleted = 0;
  for (const id of ids) {
    try {
      await api(projectPath(id), { method: 'DELETE' });
      state.selectedProjects.delete(id);
      if (state.projectId === id) location.hash = '';
      deleted += 1;
    } catch (error) {
      toast(error.message || `Không thể xóa dự án ${id}.`, 'error');
    }
  }
  if (deleted) toast(`Đã xóa ${deleted} dự án.`);
  await refreshProjects();
}

async function deleteProject(projectId) {
  const proj = state.projects.find((p) => p.id === projectId);
  const label = proj?.title || projectId;
  if (!proj || busyStatuses.has(proj.status)) return;
  if (!await CineUI.ask({
    title: 'Xóa dự án?', subject: label, danger: true, action: 'Xóa dự án',
    description: 'Kịch bản, tài nguyên và các bản xuất trong dự án này sẽ bị xóa vĩnh viễn. Bạn không thể hoàn tác.',
  })) return;
  try {
    await api(projectPath(projectId), { method: 'DELETE' });
    toast(`Đã xóa dự án "${label}".`);
    if (state.projectId === projectId) {
      location.hash = '';
    }
    await refreshProjects();
  } catch (error) {
    toast(error.message || 'Không thể xóa dự án.', 'error');
  }
}

async function refreshProjects() {
  try {
    state.projects = await api('/api/projects');
    syncLibraryStatus();
    renderProjectLibrary();
  } catch (error) {
    el('projectList').textContent = error.message;
  }
}

function closePreview() {
  if (state.preview) {
    state.preview.close();
    markPosition(el('videoContainer').querySelector('video')?.currentTime || 0);
  }
  state.preview = null;
  el('livePanel').hidden = true;
  el('videoContainer').hidden = false;
  el('previewLive').setAttribute('aria-pressed', 'false');
  setText('previewLive', 'Xem bản nháp');
}

async function togglePreview() {
  if (state.preview) return closePreview();
  const version = state.routeVersion;
  el('previewLive').disabled = true;
  try {
    const [{ openPreview }, props] = await Promise.all([
      import('/static/preview.bundle.js'),
      api(`/api/projects/${encodeURIComponent(state.projectId)}/preview`),
    ]);
    if (version !== state.routeVersion) return;
    el('videoContainer').querySelector('video')?.pause();
    el('videoContainer').hidden = true;
    el('livePanel').hidden = false;
    state.preview = openPreview(el('livePlayer'), props, markPosition);
    markPosition(0);
    el('previewLive').setAttribute('aria-pressed', 'true');
    setText('previewLive', 'Đóng bản nháp');
  } catch (error) {
    closePreview();
    toast(`Chưa mở được bản nháp. ${error.message}`, 'error');
  } finally {
    syncProjectButtons();
  }
}

async function openRoute({ focus = false } = {}) {
  closePreview();
  if (CineUI.dialogOpen()) CineUI.dismiss();
  el('exportMenu').open = false;
  if (compactScreen.matches) showSidebar(false);
  switchTab('scenes');
  const match = location.hash.match(/^#project\/([\w-]+)$/);
  const id = match?.[1] || '';
  const version = ++state.routeVersion;
  clearTimeout(state.pollTimer);
  state.projectId = id;
  state.project = null;
  updateActivePresetBadge();
  state.previewRatio = '';
  state.shotSnapshot = '';
  el('createView').hidden = Boolean(id);
  el('projectView').hidden = !id;
  el('currentViewLabel').textContent = id ? 'Dự án' : 'Tạo video';
  if (id) el('newProjectBtn').removeAttribute('aria-current');
  else el('newProjectBtn').setAttribute('aria-current', 'page');
  if (state.projects.length) renderProjectLibrary();
  if (focus) {
    window.scrollTo(0, 0);
    el(id ? 'projTitle' : 'createTitle').focus();
  }
  if (!id) { renderStylePresets(); return; }
  el('visualNotice').hidden = true;
  el('reviewNotice').hidden = true;
  for (const target of ['sceneList', 'timelineTrack', 'qaChecklist']) {
    el(target).replaceChildren();
    delete el(target).dataset.markup;
  }
  el('timelineClock').textContent = '00:00';
  el('timelineSummary').textContent = '';
  el('projTitle').textContent = 'Đang mở dự án…';
  el('projMeta').textContent = '';
  el('progressBox').hidden = true;
  el('shotsGrid').replaceChildren();
  el('videoContainer').replaceChildren();
  delete el('videoContainer').dataset.view;
  for (const target of ['downloadBar', 'previewFormats']) {
    updateMarkup(el(target), '');
    el(target).hidden = true;
  }
  for (const target of ['ytSeoBox', 'socialSeoBox']) setText(target, '');
  el('thumbPreviewBox').hidden = true;
  el('copyYtBtn').disabled = true;
  el('copySocialBtn').disabled = true;
  syncProjectButtons();
  await refreshProject(id, version);
}

async function refreshProject(id, version) {
  try {
    const project = await api(projectPath(id));
    if (version !== state.routeVersion) return;
    const previousStatus = state.project?.status;
    state.project = project;
    renderProject(project);
    if (busyStatuses.has(project.status)) {
      state.pollTimer = setTimeout(() => refreshProject(id, version), 2500);
    } else if (previousStatus && previousStatus !== project.status) {
      if (project.status === 'error') {
        toast(project.progress_message || 'Có lỗi xảy ra khi xử lý video.', 'error');
      } else if (busyStatuses.has(previousStatus) && project.status === 'completed') {
        toast('Đã xuất video. Bạn có thể tải bản MP4.');
      } else if (busyStatuses.has(previousStatus) && project.status === 'needs_review') {
        toast('Bản xuất có lưu ý. Mở Kiểm duyệt để xem chi tiết.', 'info');
      }
      void refreshProjects();
    }
  } catch (error) {
    if (version !== state.routeVersion) return;
    if (!state.project) el('projTitle').textContent = 'Không mở được dự án';
    toast(error.message, 'error');
    if (busyStatuses.has(state.project?.status)) state.pollTimer = setTimeout(() => refreshProject(id, version), 5000);
  }
}

function setText(id, value) {
  const node = el(id);
  if (node && node.textContent !== value) node.textContent = value;
}

function updateStageStepper(project) {
  const steps = el('stageStepper')?.querySelectorAll('.stage-step') || [];
  const pct = project.progress_percent || 0;
  const order = ['parse', 'voice', 'visual', 'audio', 'render'];
  const activeIdx =
    project.status === 'completed' ? 5
      : pct >= 80 ? 4
      : pct >= 70 ? 3
      : pct >= 40 ? 2
      : pct >= 18 ? 1
      : 0;
  steps.forEach((step, idx) => {
    step.classList.toggle('done', idx < activeIdx);
    step.classList.toggle('active', idx === activeIdx && project.status !== 'completed');
    step.dataset.stage = order[idx];
  });
}

function timecode(seconds) {
  const value = Math.max(0, Math.floor(seconds || 0));
  return [Math.floor(value / 60), value % 60].map(n => String(n).padStart(2, '0')).join(':');
}

function shotImage(shot) {
  return mediaPath(shot.preview_url) || templatePreviews[shot.scene_template]?.src || mediaPath(shot.image_url);
}

function markPosition(seconds) {
  setText('timelineClock', timecode(seconds));
  const shots = state.project?.shots || [];
  const current = seconds > 0 ? shots.findLast(shot => (shot.start_sec || 0) <= seconds) : shots[0];
  for (const button of document.querySelectorAll('[data-seek]')) {
    const selected = button.dataset.seek === current?.shot_id;
    if (selected === button.hasAttribute('aria-current')) continue;
    if (selected) button.setAttribute('aria-current', 'true');
    else button.removeAttribute('aria-current');
    if (selected && button.closest('#sceneList') && !el('tabScenes').hidden) {
      const list = el('tabScenes');
      const rect = button.getBoundingClientRect();
      const bounds = list.getBoundingClientRect();
      if (rect.top < bounds.top || rect.bottom > bounds.bottom) {
        list.scrollTop += rect.top - bounds.top - 16;
      }
    }
    if (selected && button.closest('#timelineTrack')) {
      const track = el('timelineTrack');
      const rect = button.getBoundingClientRect();
      const bounds = track.getBoundingClientRect();
      if (rect.left < bounds.left || rect.right > bounds.right) {
        track.scrollLeft += rect.left - bounds.left;
      }
    }
  }
}

function renderTimeline(project) {
  const shots = project.shots;
  const total = project.total_duration_sec || shots.reduce((a, s) => a + (s.duration_sec || 0), 0);
  setText('timelineSummary', timecode(total) + ' · ' + shots.length + ' cảnh');
  const cards = [], blocks = [];
  for (const shot of shots) {
    const id = escapeHtml(shot.shot_id);
    const start = timecode(shot.start_sec);
    const duration = number.format(shot.duration_sec || 0) + 's';
    const image = shotImage(shot);
    const thumb = image ? `<img loading="lazy" src="${escapeHtml(image)}" alt="">` :
      icon(shot.shot_type === 'motion_graphic' ? 'sparkles' : 'film');
    const warning = shot.review_notes?.length || shot.visual_warning;
    const dot = warning ? '<span class="qa-dot" title="Có lưu ý" aria-label="Có lưu ý"></span>' : '';
    const line = escapeHtml(spokenText(project, shot) || shot.visual_description_vi);
    cards.push(`<div class="scene-row">
      <button class="scene-seek" data-seek="${id}" aria-label="Xem cảnh ${id} từ ${start}">
        <span class="scene-thumb">${thumb}<small>${start}</small></span>
        <span class="scene-info"><strong>Cảnh ${id} ${dot}<small>${duration}</small></strong><span>${line}</span></span>
      </button>
      <button class="button button-plain icon-button edit-scene" data-jump="${id}" aria-label="Sửa cảnh ${id}" title="Sửa cảnh">${icon('edit')}</button>
    </div>`);
    blocks.push(`<button type="button" class="timeline-block" data-seek="${id}" title="${start} · ${line}"
      aria-label="Tua đến cảnh ${id}, ${start}" style="flex-grow:${Number(shot.duration_sec) || 1}">
      ${thumb}<span>${id} ${dot}</span><small>${duration}</small>
    </button>`);
  }
  const empty = '<p class="library-empty">Đang chờ kịch bản phân cảnh.</p>';
  updateMarkup(el('timelineTrack'), blocks.join('') || empty);
  updateMarkup(el('sceneList'), cards.join('') || empty);
  markPosition(el('videoContainer').querySelector('video')?.currentTime || 0);
}

function switchTab(name) {
  for (const tab of document.querySelectorAll('.inspector-tabs .tab-btn')) {
    const active = tab.dataset.tab === name;
    tab.classList.toggle('active', active);
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    el(tab.getAttribute('aria-controls')).hidden = !active;
  }
}

const compactScreen = matchMedia('(max-width: 960px)');
function showSidebar(visible) {
  const drawer = compactScreen.matches && visible;
  const hadFocus = el('sidebar').contains(document.activeElement);
  document.body.classList.toggle('nav-open', drawer);
  document.body.classList.toggle('nav-collapsed', !compactScreen.matches && !visible);
  el('toggleSidebar').setAttribute('aria-expanded', String(visible));
  el('sidebar').inert = !visible;
  el('navScrim').hidden = !drawer;
  document.querySelector('.workspace-shell').inert = drawer;
  if (drawer) el('closeSidebar').focus();
  else if (hadFocus) el('toggleSidebar').focus();
}

function initWorkspace() {
  showSidebar(!compactScreen.matches);
  compactScreen.addEventListener('change', () => showSidebar(!compactScreen.matches));
  el('toggleSidebar').onclick = () => showSidebar(el('toggleSidebar').getAttribute('aria-expanded') !== 'true');
  el('closeSidebar').onclick = el('navScrim').onclick = () => showSidebar(false);
  el('sidebar').addEventListener('click', event => {
    if (compactScreen.matches && event.target.closest('a')) showSidebar(false);
  });
  el('toggleTemplates').onclick = () => {
    const list = el('templateVideoList');
    list.hidden = !list.hidden;
    el('toggleTemplates').setAttribute('aria-expanded', String(!list.hidden));
  };
  el('projectSearch').oninput = renderProjectLibrary;
  el('reviewNotice').onclick = () => {
    switchTab('qa');
    el('qaTab').focus({preventScroll: true});
    el('qaTab').scrollIntoView({block: 'nearest'});
  };
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || CineUI.dialogOpen() || el('settingsModal').open) return;
    if (compactScreen.matches && document.body.classList.contains('nav-open')) showSidebar(false);
    el('exportMenu').open = false;
  });
  document.addEventListener('click', event => {
    if (!event.target.closest('#exportMenu summary')) el('exportMenu').open = false;
  });
  const tabs = document.querySelector('.inspector-tabs');
  tabs.addEventListener('click', event => {
    const tab = event.target.closest('[data-tab]');
    if (tab) switchTab(tab.dataset.tab);
  });
  tabs.addEventListener('keydown', event => {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    const buttons = [...tabs.children];
    const tab = buttons[(buttons.indexOf(event.target) + (event.key === 'ArrowRight' ? 1 : -1) + buttons.length) % buttons.length];
    switchTab(tab.dataset.tab);
    tab.focus();
  });
}

function renderQaChecklist(project) {
  const box = el('qaChecklist');
  if (!box) return;
  const qc = project.quality_checks || {};
  const rows = [];
  if (project.target_duration_sec && 'duration_warning' in qc) {
    const diffOk = !qc.duration_warning;
    rows.push(`
      <div class="qa-row">
        <span>Thời lượng (${number.format(project.total_duration_sec || 0)}s / mục tiêu ${project.target_duration_sec}s)</span>
        <span class="qa-badge ${diffOk ? 'ok' : 'warn'}">${diffOk ? 'Đạt' : 'Lệch'}</span>
      </div>`);
  }
  for (const [key, label] of Object.entries(qualityLabels)) {
    if (key in qc) {
      const ok = qc[key] === true;
      rows.push(`
        <div class="qa-row">
          <span>${escapeHtml(label)}</span>
          <span class="qa-badge ${ok ? 'ok' : 'warn'}">${ok ? 'Đạt' : 'Cần xem'}</span>
        </div>`);
    }
  }
  if (qc.visual_sources) {
    rows.push(`<div class="qa-row"><span>Nguồn hình ảnh</span><span>${escapeHtml(qc.visual_sources)}</span></div>`);
  }
  if (qc.music_bpm && Number(qc.music_bpm) > 0) {
    rows.push(`<div class="qa-row"><span>Nhịp nhạc (Beat-Sync)</span><span class="qa-badge ok">${escapeHtml(qc.music_bpm)} BPM · ${escapeHtml(qc.beats_snapped || '0')} điểm cắt</span></div>`);
  }
  if (qc.music_track) rows.push(`<p class="shot-meta">Nhạc nền · ${escapeHtml(qc.music_track)}</p>`);
  if (qc.music_credit) rows.push(`<p class="shot-meta">Ghi công · ${escapeHtml(qc.music_credit)}</p>`);
  if (qc.scan_summary) rows.push(`<p class="shot-warning">${escapeHtml(qc.scan_summary)}</p>`);
  for (const event of project.qa_events || []) {
    rows.push(`<button class="button button-small" type="button" data-jump="${escapeHtml(event.shot_id)}" data-second="${Number(event.at_sec)}">
      ${escapeHtml(event.label)} · ${number.format(event.at_sec)}s · Cảnh ${escapeHtml(event.shot_id)}</button>`);
  }
  if (qc.prerender_qa_ok) {
    const preScore = qc.prerender_qa_score ? `${qc.prerender_qa_score}/100` : 'Đạt';
    const preOk = !qc.prerender_qa_score || Number(qc.prerender_qa_score) >= 75;
    rows.push(`<div class="qa-row"><span>Kiểm tra trước khi xuất (Pre-QA)</span><span class="qa-badge ${preOk ? 'ok' : 'warn'}">${escapeHtml(preScore)}</span></div>`);
  }
  if (qc.prerender_healed_shots) {
    rows.push(`<div class="qa-row"><span>Đã tự chỉnh trước khi xuất</span><span class="qa-badge ok">Cảnh ${escapeHtml(qc.prerender_healed_shots)}</span></div>`);
  }
  if (qc.prerender_qa_summary) {
    rows.push(`<p class="shot-meta">${escapeHtml(qc.prerender_qa_summary)}</p>`);
  }
  if (!qc.vision_checked) {
    rows.push(`<div class="qa-row"><span>Vision Self-QA (MP4)</span><span class="qa-badge warn">${qc.vision_state === 'error' ? 'Lỗi kiểm tra' : 'Chưa chạy'}</span></div>`);
  } else if (qc.vision_qa_score !== '') {
    const scoreNum = Number(qc.vision_qa_score);
    rows.push(`<div class="qa-row"><span>Vision Self-QA (MP4)</span><span class="qa-badge ${scoreNum >= 75 ? 'ok' : 'warn'}">${escapeHtml(qc.vision_qa_score)}/100</span></div>`);
  }
  if (qc.vision_qa_summary) {
    rows.push(`<p class="shot-meta">${escapeHtml(qc.vision_qa_summary)}</p>`);
  }
  for (const [title, ids] of [['Vision đề xuất sửa', qc.vision_retry_shots], ['Cảnh có lưu ý', qc.review_shots]]) {
    if (!ids) continue;
    rows.push(`<div class="qa-row"><span>${title}</span><div class="button-row">${ids.split(',').map(raw => {
      const id = escapeHtml(raw.trim());
      return `<button type="button" class="button button-small" data-jump="${id}">${id}</button>`;
    }).join('')}</div></div>`);
  }
  if (qc.duration_warning) {
    rows.push(`<p class="shot-warning">${escapeHtml(qc.duration_warning)}</p>`);
  }
  const preSheetUrl = mediaPath(project.outputs?.prerender_storyboard_sheet);
  if (preSheetUrl) {
    rows.push(`<div class="thumb-preview-box" style="margin-top:8px"><div class="publish-heading"><h3>Bảng Storyboard Pre-QA</h3></div><img src="${escapeHtml(preSheetUrl)}" alt="Bảng Storyboard kiểm tra trước khi xuất" loading="lazy"></div>`);
  }
  const sheetUrl = mediaPath(project.outputs?.qa_contact_sheet);
  if (sheetUrl) {
    rows.push(`<div class="thumb-preview-box" style="margin-top:8px"><div class="publish-heading"><h3>Contact Sheet QA</h3></div><img src="${escapeHtml(sheetUrl)}" alt="Contact sheet kiểm duyệt khung hình" loading="lazy"></div>`);
  }
  updateMarkup(box, rows.join('') || '<p class="library-empty">Báo cáo sẽ xuất hiện sau khi xuất phim.</p>');
}

function syncLibraryStatus() {
  const current = state.projects.find(p => p.id === state.projectId);
  if (current && state.project) {
    current.status = state.project.status;
    current.title = state.project.title;
  }
}

function renderProject(project) {
  updateActivePresetBadge();
  const current = state.projects.find(p => p.id === project.id);
  if (current && (current.status !== project.status || current.title !== project.title)) {
    syncLibraryStatus();
    renderProjectLibrary();
  }
  const busy = busyStatuses.has(project.status);
  setText('projTitle', project.title || 'Dự án video');
  const metaParts = [
    `${number.format(project.shots.length)} cảnh`,
    `${number.format(project.total_duration_sec || 0)} giây`,
    project.aspect_ratio,
  ];
  metaParts.push(project.language === 'vi' ? 'Tiếng Việt' : 'Tiếng Anh');
  if (project.status === 'completed') metaParts.push('Đã xuất');
  if (project.target_duration_sec) metaParts.push(`Mục tiêu: ${project.target_duration_sec}s`);
  setText('projMeta', metaParts.join(' · '));

  const review = project.quality_checks?.review_shots;
  const notice = project.quality_checks?.artwork_ok === false ? project.progress_message : project.visual_notice;
  setText('visualNotice', notice || '');
  el('visualNotice').hidden = !notice;
  el('reviewNotice').hidden = project.status !== 'needs_review';
  setText('reviewNotice', review ? 'Cần xem lại ' + review.split(',').length + ' cảnh  →' : 'Xem kết quả kiểm duyệt  →');
  el('progressBox').hidden = ['completed', 'needs_review'].includes(project.status);
  el('progressBox').dataset.status = project.status;
  setText('progressStatusTitle', statusLabels[project.status] || 'Tiến độ sản xuất');
  setText('progressPercentText', `${project.progress_percent || 0}%`);
  el('projectProgress').value = project.progress_percent || 0;
  updateStageStepper(project);

  const failures = Object.entries(qualityLabels).filter(([key]) => project.quality_checks?.[key] === false);
  const qualityMessage = project.status === 'error' && failures.length
    ? `Cần kiểm tra lại ${failures.map(([, label]) => label).join(', ')}.`
    : '';
  setText('progressMessageText', [project.progress_message, qualityMessage].filter(Boolean).join(' '));
  el('retryFailedBtn').hidden = project.status !== 'error';
  el('resumeProjectBtn').hidden = !['error', 'ready_to_generate', 'assets_ready'].includes(project.status)
    && !(project.status === 'needs_review' && project.shots.some(shot => shot.asset_manifest?.pending));
  el('resumeProjectBtn').textContent = 'Tiếp tục sản xuất';
  el('resumeProjectBtn').classList.add('button-soft');
  el('resumeProjectBtn').classList.remove('button-primary');

  renderPlayer(project.outputs || {}, busy);
  renderTimeline(project);
  renderQaChecklist(project);
  renderCastAndQuickStoryboard(project);

  // Thumbnail preview
  const thumbUrl = mediaPath(project.thumbnail_url || project.outputs?.thumbnail);
  if (thumbUrl) {
    if (el('thumbPreviewImg').getAttribute('src') !== thumbUrl) el('thumbPreviewImg').src = thumbUrl;
    el('downloadThumbLink').href = thumbUrl;
    el('thumbPreviewBox').hidden = false;
  } else {
    el('thumbPreviewBox').hidden = true;
  }

  const seo = project.seo || {};
  const credits = [...new Set(project.shots.flatMap(s => Object.entries(s.asset_manifest || {})
    .filter(([k, v]) => /^credit_\d+$/.test(k) && v.includes('https://')).map(([, v]) => v)))];
  setText('ytSeoBox', [seo.youtube_title, seo.youtube_description, ...credits, project.quality_checks?.music_credit, seo.chapters?.join('\n')].filter(Boolean).join('\n\n') || 'Nội dung sẽ hiện khi kịch bản đã được chia cảnh.');
  setText('socialSeoBox', [
    seo.tiktok_caption && `TikTok / Shorts\n${seo.tiktok_caption}`,
    seo.facebook_caption && `Facebook Reels\n${seo.facebook_caption}`,
    seo.hashtags?.join(' '),
  ].filter(Boolean).join('\n\n') || 'Nội dung sẽ hiện khi kịch bản đã được chia cảnh.');
  el('copyYtBtn').disabled = !seo.youtube_title;
  el('copySocialBtn').disabled = !seo.tiktok_caption && !seo.facebook_caption;

  const snapshot = JSON.stringify([project.id, project.shots, busy, state.hasFal]);
  if (state.shotSnapshot !== snapshot) {
    if (state.preview) closePreview();
    state.shotSnapshot = snapshot;
    renderShots(project);
  }
  syncProjectButtons();
}

const exportFiles = {
  '16:9': ['Tải MP4 16:9', 'video_16x9.mp4'],
  '9:16': ['Tải MP4 9:16', 'shorts_9x16.mp4'],
  srt: ['Tải phụ đề SRT', 'subtitles_en.srt'],
  thumbnail: ['Tải ảnh bìa', 'thumbnail_1280x720.jpg'],
};

function renderPlayer(outputs, busy) {
  const ratios = ['16:9', '9:16'].filter((ratio) => mediaPath(outputs[ratio]));
  if (!ratios.includes(state.previewRatio)) {
    const preferred = state.project?.aspect_ratio;
    state.previewRatio = ratios.includes(preferred) ? preferred : ratios[0] || '';
  }
  const toolbar = el('previewFormats');
  updateMarkup(toolbar, ratios.map((ratio) => `<button type="button" class="button button-small ${ratio === state.previewRatio ? 'button-soft' : ''}" data-ratio="${ratio}" aria-pressed="${ratio === state.previewRatio}">${ratio}</button>`).join(''));
  toolbar.hidden = ratios.length < 2;
  const url = mediaPath(outputs[state.previewRatio]);
  const player = el('videoContainer');
  player.classList.toggle('is-vertical', state.previewRatio === '9:16');
  const still = state.project?.shots.map(shotImage).find(Boolean);
  const key = url || JSON.stringify([state.project?.status, still]);
  if (player.dataset.view !== key) {
    player.dataset.view = key;
    const placeholder = busy ? statusLabels[state.project?.status] : 'Xem bản nháp hoặc xuất video để phát phim.';

    player.innerHTML = url
      ? `<video controls playsinline preload="metadata" src="${escapeHtml(url)}" aria-label="Video đã xuất"></video>`
      : `<div class="video-empty">${still ? `<img src="${escapeHtml(still)}" alt="">` : ''}
        <span>${icon('film')}${escapeHtml(placeholder)}</span></div>`;
    const video = player.querySelector('video');
    if (video && still) video.poster = still;
    if (video) video.ontimeupdate = () => {
      if (!state.preview && video.isConnected) markPosition(video.currentTime);
    };
  }
  const downloads = Object.entries(exportFiles).flatMap(([type, [label, filename]]) => {
    const path = mediaPath(outputs[type]);
    return path ? [`<a class="button button-small" href="${escapeHtml(path)}" download="${filename}">${icon('download')}${label}</a>`] : [];
  });
  const bar = el('downloadBar');
  updateMarkup(bar, downloads.join(''));
  bar.hidden = !downloads.length;
}

function updateMarkup(node, markup) {
  if (node.dataset.markup !== markup) {
    node.innerHTML = markup;
    node.dataset.markup = markup;
  }
}

function shotDraftKey(projectId, shotId) { return `${projectId}/${shotId}`; }

const templateOptions = {
  none: 'Ảnh minh họa',
  control_room: 'Phòng điều hành',
  signal_network: 'Mạng liên kết',
  orbital_system: 'Hệ quỹ đạo',
  parallax_city_walk: 'Phố đêm 2D phân lớp',
  cretaceous_coast: 'Bờ biển 3D khủng long',
};

const templatePreviews = {
  control_room: { src: '/static/control_room-preview.jpg', alt: 'Người vận hành trước bảng điều khiển', caption: 'Hoạt hình 2D · Phòng điều hành' },
  signal_network: { src: '/static/signal_network-preview.jpg', alt: 'Các nút gửi tín hiệu qua mạng', caption: 'Hoạt hình 2D · Mạng liên kết' },
  orbital_system: { src: '/static/orbital_system-preview.jpg', alt: 'Các thiên thể chuyển động theo quỹ đạo', caption: 'Hoạt hình 2D · Hệ quỹ đạo' },
  parallax_city_walk: { src: '/static/parallax-city-walk-preview.jpg', alt: 'Người đi bộ trên vỉa hè thành phố về đêm với các lớp cảnh nền chuyển động', caption: 'Hoạt hình 2D · Phố đêm phân lớp' },
  cretaceous_coast: { src: '/static/cretaceous-coast-preview.jpg', alt: 'Hai khủng long chạy trên bờ biển trong cảnh 3D', caption: 'Hoạt hình 3D · Bờ biển kỷ Phấn Trắng' },
};

function describeBeats(beats) {
  const labels = { wide: 'toàn cảnh', medium: 'trung cảnh', close: 'cận cảnh', extreme_close: 'đặc tả' };
  return beats.map((beat) => {
    const seconds = number.format(beat.at_sec);
    return `${seconds}s · ${beat.cut ? 'Cắt' : 'Chuyển dần'} sang ${labels[beat.framing] || labels.wide}`;
  }).join(' / ');
}

const spokenField = project => project.language?.startsWith('vi') ? 'narration_vi' : 'narration_en';
const spokenText = (project, shot) => shot?.[spokenField(project)] || shot?.narration_en || shot?.narration_vi || '';

function renderCastAndQuickStoryboard(project) {
  const castBox = el('castStripBox');
  if (castBox) {
    const chars = project.characters || [];
    if (!chars.length) {
      castBox.hidden = true;
      updateMarkup(castBox, '');
    } else {
      const genderVi = { female: 'Nữ', male: 'Nam', neutral: 'Nhân vật' };
      const hairVi = {
        long_straight: 'Tóc dài thẳng', long_wavy: 'Tóc dài xoăn', ponytail: 'Tóc đuôi ngựa',
        bob: 'Tóc ngắn bob', bun: 'Tóc búi', short_neat: 'Tóc ngắn gọn',
        short_spiky: 'Tóc dựng', side_part: 'Tóc rẽ ngôi', bald: 'Đầu trọc',
      };
      const accVi = {
        glasses: ' · Kính', raincoat: ' · Áo mưa', scarf: ' · Khăn', tie: ' · Cà vạt',
        hat: ' · Mũ', bicorne: ' · Mũ 2 sừng', earrings: ' · Khuyên tai', none: '',
      };
      const pills = chars.map((c) => `
        <span class="cast-pill" title="Khóa ngoại hình xuyên suốt mọi cảnh">
          <span class="cast-swatch" style="background:${escapeHtml(c.shirt_color || '#4d6578')};border-color:${escapeHtml(c.hair_color || '#23282d')}"></span>
          <strong>${escapeHtml(c.name)}</strong>
          <small>${escapeHtml(genderVi[c.gender] || 'Nhân vật')} · ${escapeHtml(hairVi[c.hair_style] || c.hair_style || '')}${escapeHtml(accVi[c.accessory || 'none'] || '')}</small>
        </span>`).join('');
      castBox.hidden = false;
      updateMarkup(castBox, `<div class="cast-strip-head"><strong>Nhân vật đã khóa đồng nhất (${chars.length})</strong><small>Giữ nguyên giới tính, kiểu tóc &amp; màu áo qua mọi khung cảnh</small></div><div class="cast-strip">${pills}</div>`);
    }
  }

  const sbBox = el('storyboardQuickBox');
  if (sbBox) {
    const shotsWithImg = (project.shots || []).filter((s) => Boolean(shotImage(s)));
    if (!shotsWithImg.length) {
      sbBox.hidden = true;
      updateMarkup(sbBox, '');
    } else {
      const vertical = project.aspect_ratio === '9:16';
      const tiles = project.shots.map((shot) => {
        const img = shotImage(shot);
        const sid = escapeHtml(shot.shot_id);
        const caption = escapeHtml((shot.visual_description_vi || spokenText(project, shot)).slice(0, 64));
        return `<button type="button" class="sb-quick-tile ${vertical ? 'is-vertical' : ''}" data-jump="${sid}" title="Nhảy tới chỉnh cảnh ${sid}">
          <div class="sb-quick-thumb">${img ? `<img loading="lazy" src="${escapeHtml(img)}" alt="Cảnh ${sid}">` : `<span>Cảnh ${sid}</span>`}
            <span class="sb-quick-badge">Cảnh ${sid} · ${number.format(shot.duration_sec || 0)}s</span>
          </div>
          <span class="sb-quick-caption">${caption}</span>
        </button>`;
      }).join('');
      const summary = project.quality_checks?.prerender_qa_summary || 'Bấm vào từng ô để sửa nhanh cảnh đó trước khi xuất MP4.';
      sbBox.hidden = false;
      updateMarkup(sbBox, `<div class="cast-strip-head"><strong>Lưới Storyboard xem nhanh (${shotsWithImg.length}/${project.shots.length} cảnh)</strong><small>${escapeHtml(summary)}</small></div><div class="sb-quick-grid">${tiles}</div>`);
    }
  }
}

function renderShots(project) {
  const vi = spokenField(project) === 'narration_vi';
  const grid = el('shotsGrid');
  const active = grid.contains(document.activeElement) ? document.activeElement : null;
  const activeId = active?.id;
  const selection = active?.tagName === 'TEXTAREA' && [active.selectionStart, active.selectionEnd];
  const openDetails = new Set([...grid.querySelectorAll('.shot-card:has(details[open])')].map((card) => card.dataset.shot));
  grid.innerHTML = project.shots.map((shot) => {
    const id = escapeHtml(shot.shot_id);
    const motion = shot.shot_type === 'motion_graphic';
    const template = shot.scene_template || 'none';
    const line = template === 'line_art' || template === 'bouzuu_comic';
    const templatePreview = templatePreviews[template];
    const beats = !line && !motion && !templatePreview ? shot.beats || [] : [];
    const subShots = shot.sub_shots || [];
    const image = mediaPath(shot.preview_url || shot.image_url);
    const voice = mediaPath(shot.voice_url);
    const notes = new Set(shot.review_notes || []);
    if (shot.word_timestamps?.some(w => ['estimated', 'phrase_estimate'].includes(w.source))) {
      notes.add('Phụ đề theo cụm lời. Mốc từng từ là ước lượng.');
    }
    if (shot.visual_warning && !templatePreview) notes.add(shot.visual_warning);
    const hero = !templatePreview && !motion && mediaPath(shot.hero_video_url);
    const locked = shot.review_status === 'locked';
    if (shot.error_message) notes.add(shot.error_message);
    if (shot.asset_manifest?.pending) notes.add('Cảnh vừa sửa cần cập nhật tài nguyên trước khi xuất.');
    const approved = shot.review_status === 'approved';
    const draft = state.shotDrafts.get(shotDraftKey(project.id, shot.shot_id));
    const motionLabel = shot.motion_graphic?.template === 'star_trail_race'
      ? 'Star-Trail Data Race'
      : shot.motion_graphic?.template === 'explainer_card'
      ? 'Explainer UI Card'
      : 'Đồ họa chuyển động';

    return `
      <article class="panel shot-card" data-shot="${id}">
        <div class="shot-thumb">${templatePreview
          ? `<img src="${templatePreview.src}" width="640" height="360" loading="lazy" alt="${templatePreview.alt}">`
          : !motion && image
          ? `<img src="${escapeHtml(image)}" width="640" height="320" loading="lazy" alt="Minh họa cảnh ${id}">`
          : `<span>${motion ? motionLabel : line ? 'Hoạt hình nét vẽ 2D' : 'Chưa có ảnh minh họa'}</span>`}</div>
        <div class="shot-body">
          <div class="shot-heading"><h3>Cảnh ${id}</h3><span class="shot-meta">${number.format(shot.duration_sec || 0)} giây · ${line && !locked ? 'Hoạt hình 2D' : reviewLabels[shot.review_status] || reviewLabels.draft}</span></div>
          ${templatePreview ? `<p class="shot-meta">${escapeHtml(templatePreview.caption)}</p>` : ''}
          ${template === 'signal_network' && shot.scene_content?.labels?.length
            ? `<p class="shot-meta">${escapeHtml(shot.scene_content.labels.join(' · '))}</p>` : ''}
          ${subShots.length ? `<div class="subshot-pills">${subShots.map((s) => `<span class="subshot-pill">${escapeHtml(s.sub_shot_id)} (${number.format(s.start_sec)}–${number.format(s.end_sec)}s)</span>`).join('')}</div>` : ''}
          ${!line && !motion && !templatePreview ? (subShots.length ? subShots : [shot]).map((part, i) => `
            <div class="art-choice" data-index="${i}">
              ${mediaPath(part.image_url) ? `<img loading="lazy" alt="Ảnh ${i+1}" src="${escapeHtml(mediaPath(part.image_url))}">` : ''}
              <div><small>Ảnh ${i+1} · ${escapeHtml(shot.asset_manifest?.['credit_'+i] || part.visual_source || 'Chưa có tư liệu')}</small>
              ${locked ? '' : `<input aria-label="Từ khóa ảnh ${i+1} cảnh ${id}" name="query" maxlength="100" placeholder="Từ khóa chủ thể" value="${escapeHtml(shot.image_queries?.[i] || '')}">
              <div class="button-row">
                <button type="button" class="button button-small" data-action="local">Tìm trên máy</button>
                <button type="button" class="button button-small" data-action="archive" title="Gửi từ khóa tới Openverse nếu không có ảnh trên máy">Tìm Openverse</button>
                <button type="button" class="button button-small button-soft" data-action="choose">Chọn ảnh</button>
                <input hidden name="image" type="file" accept="image/png,image/jpeg,image/webp" data-action="upload">
              </div>`}
              </div>
            </div>`).join('') : ''}
          <label class="field" for="narration-${id}">Lời bình tiếng ${vi ? 'Việt' : 'Anh'}
            <textarea id="narration-${id}" name="narration" rows="3" lang="${vi ? 'vi' : 'en'}" ${locked ? 'data-locked disabled' : ''}>${escapeHtml(draft ?? spokenText(project, shot))}</textarea>
          </label>
          <details ${openDetails.has(shot.shot_id) ? 'open' : ''}><summary>Lời bình, âm thanh${beats.length ? ` và ${beats.length} nhịp máy` : ''}</summary>
            ${beats.length ? `<p>${escapeHtml(describeBeats(beats))}</p>` : ''}
            ${!vi && shot.narration_vi ? `<p>${escapeHtml(shot.narration_vi)}</p>` : ''}
            ${shot.word_timestamps?.[0]?.source ? `<p>Mốc từ · ${escapeHtml(shot.word_timestamps[0].source)}</p>` : ''}
            ${shot.sfx_tags?.length ? `<p>${escapeHtml(shot.sfx_tags.join(', '))}</p>` : ''}
          </details>
          ${[...notes].map((note) => `<p class="shot-warning">${escapeHtml(note)}</p>`).join('')}
          ${hero && shot.hero_enabled ? `<video controls muted playsinline preload="metadata" style="width:100%" src="${escapeHtml(hero)}"></video>` : ''}
          ${voice ? `<audio controls preload="none" src="${escapeHtml(voice)}" aria-label="Nghe lời bình cảnh ${id}"></audio>` : ''}
          ${motion || line ? '' : `<label class="field" for="template-${id}">Nguồn hình
            <select id="template-${id}" name="template" data-action="template" ${locked ? 'data-locked disabled' : ''}>
              ${['none', ...Object.keys(templatePreviews)].map((value) => `<option value="${value}" ${template === value ? 'selected' : ''}>${templateOptions[value]}</option>`).join('')}
            </select>
          </label>`}
          <div class="button-row">
            <button id="shot-save-${id}" type="button" class="button button-small button-soft" data-action="save" ${locked ? 'data-locked disabled' : ''}>Lưu lời bình</button>
            ${locked || line ? '' : `<button id="shot-review-${id}" type="button" class="button button-small" data-action="review" aria-pressed="${approved}">${approved ? 'Bỏ duyệt' : 'Duyệt cảnh'}</button>`}
            <button id="shot-lock-${id}" type="button" class="button button-small" data-action="lock" ${!locked && (shot.asset_manifest?.pending || shot.status !== 'ready') ? 'data-locked disabled title="Cập nhật tài nguyên trước khi khóa"' : ''}>${locked ? 'Mở khóa' : 'Khóa cảnh'}</button>
            ${!line && !motion && !locked && !templatePreview ? `<button id="shot-visual-${id}" type="button" class="button button-small" data-action="visual">${['library','archive'].includes(project.visual_provider) ? 'Tìm lại ảnh' : 'Tạo lại ảnh'}</button>` : ''}
            <button id="shot-still-${id}" type="button" class="button button-small" data-action="still">Xem 1 Frame</button>
            ${!line && !locked && image && !motion && !templatePreview && (state.hasFal || hero)
              ? `<button type="button" class="button button-small" data-action="hero">${shot.hero_enabled ? 'Tắt clip điểm nhấn' : hero ? 'Dùng lại clip' : 'Tạo clip 5 giây · Có phí'}</button>` : ''}
            ${locked ? '' : `<button id="shot-audio-${id}" type="button" class="button button-small" data-action="audio">Thu âm lại</button>`}
          </div>
        </div>
      </article>`;
  }).join('') || '<p class="library-empty">Các cảnh sẽ xuất hiện khi studio đã chia kịch bản.</p>';
  const replacement = activeId && el(activeId);
  if (replacement) {
    replacement.focus({ preventScroll: true });
    if (selection) replacement.setSelectionRange(...selection);
  }
}

function syncProjectButtons() {
  const inactive = state.actionPending || !state.project || busyStatuses.has(state.project.status);
  el('previewLive').disabled = inactive || !state.project?.shots.length;
  el('render16x9Btn').disabled = inactive || !state.project?.shots.length ||
    state.project.shots.some(shot => shot.asset_manifest?.pending);
  el('render9x16Btn').disabled = el('render16x9Btn').disabled;
  el('exportHint').hidden = !el('render16x9Btn').disabled;
  setText('exportHint', inactive ? 'Đang xử lý, vui lòng đợi.' : 'Cập nhật tài nguyên trước khi xuất.');
  if (el('generateThumbBtn')) el('generateThumbBtn').disabled = inactive || !state.project;
  if (el('runPrerenderQaBtn')) el('runPrerenderQaBtn').disabled = inactive || !state.project?.shots?.length;
  if (el('runVisionQaBtn')) el('runVisionQaBtn').disabled = inactive || !state.project?.outputs?.[state.project.aspect_ratio];
  el('retryFailedBtn').disabled = inactive;
  el('resumeProjectBtn').disabled = inactive;
  for (const control of el('shotsGrid').querySelectorAll('button, select[name="template"]')) {
    control.disabled = inactive || control.hasAttribute('data-locked');
  }
}

async function projectAction(operation) {
  if (state.actionPending || !state.project || busyStatuses.has(state.project.status)) return;
  const { projectId, routeVersion } = state;
  state.actionPending = true;
  syncProjectButtons();
  try {
    const message = await operation(projectPath(projectId), projectId);
    if (message === null) return;
    if (state.routeVersion !== routeVersion) return;
    clearTimeout(state.pollTimer);
    await refreshProject(projectId, routeVersion);
    if (message) toast(message);
    void refreshProjects();
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    state.actionPending = false;
    syncProjectButtons();
  }
}

function handleShot(button) {
  const shotId = button.closest('[data-shot]').dataset.shot;
  const action = button.dataset.action;
  const choice = button.closest('.art-choice');
  if (action === 'choose') {
    choice.querySelector('[name=image]').click();
    return;
  }
  void projectAction(async (project, projectId) => {
    const path = `${project}/shots/${encodeURIComponent(shotId)}`;
    const shot = state.project.shots.find((item) => item.shot_id === shotId);
    if (choice) {
      const body = new FormData();
      if (action === 'upload') {
        if (!button.files?.length) return null;
        body.append('file', button.files[0]);
        button.value = '';
      } else {
        const query = choice.querySelector('[name=query]').value.trim();
        if (!query) throw new Error('Nhập từ khóa tìm ảnh.');
        body.append('query', query);
        body.append('online', String(action === 'archive'));
      }
      await api(`${path}/art/${choice.dataset.index}`, {method:'POST', body});
      return 'Đã thay ảnh. Giọng đọc và các đoạn khác được giữ nguyên.';
    }
    if (action === 'save') {
      const draftKey = shotDraftKey(projectId, shotId);
      const text = el(`narration-${shotId}`).value;
      await api(path, { method: 'PUT', body: { [spokenField(state.project)]: text } });
      if (state.shotDrafts.get(draftKey) === text) state.shotDrafts.delete(draftKey);
      return 'Đã lưu lời bình. Chọn Thu âm lại để cập nhật giọng đọc.';
    }
    if (action === 'review' || action === 'lock') {
      const body = action === 'review' ? { approved: shot.review_status !== 'approved' } : { locked: shot.review_status !== 'locked' };
      await api(`${path}/review`, { method: 'POST', body });
      return 'Đã cập nhật trạng thái cảnh.';
    }
    if (action === 'template') {
      const scene_template = button.value;
      const previous = shot.scene_template || 'none';
      if (scene_template === previous) return '';
      try {
        const body = { scene_template };
        if (scene_template === 'signal_network') {
          const labels = await CineUI.ask({
            title: 'Nhãn mạng liên kết', labels: shot.scene_content?.labels || [],
            description: 'Nhập 2–6 nhãn từ lời bình, cách nhau bằng dấu phẩy.', action: 'Áp dụng',
          });
          if (labels === null) {
            button.value = previous;
            return null;
          }
          const items = labels.split(',').map(item => item.trim()).filter(Boolean);
          body.scene_content = { ...shot.scene_content, labels: items };
        }
        await api(path, { method: 'PUT', body });
      } catch (error) {
        button.value = previous;
        throw error;
      }
      return 'Đã đổi nguồn hình cho cảnh. Chọn Xuất video để áp dụng vào bản phim.';
    }
    if (action === 'hero') {
      const enabled = !shot.hero_enabled;
      const confirm_cost = enabled && !shot.hero_video_url;
      if (confirm_cost && !await CineUI.ask({
        title: 'Tạo clip có tính phí?', action: 'Đồng ý trả phí và tạo clip',
        description: 'Studio sẽ gửi ảnh và mô tả cảnh đến fal.ai để tạo clip Wan 5 giây. Phí sẽ được tính vào tài khoản fal.ai của bạn.',
      })) return null;
      if (confirm_cost) toast('Đang tạo clip. Vui lòng đợi kết quả trước khi thử lại.', 'info');
      await api(`${path}/hero-video`, { method: 'POST', body: { enabled, confirm_cost } });
      return enabled ? 'Đã bật clip cho đầu cảnh. Xuất lại để cập nhật phim.' : 'Đã chuyển lại ảnh minh họa.';
    }
    if (action === 'still') {
      toast('Đang trích khung hình cho cảnh ' + shotId + '…', 'info');
      await api(`${path}/preview-still`, { method: 'POST' });
      return `Đã cập nhật ảnh xem trước 1 frame cho cảnh ${shotId}.`;
    }
    if (action === 'audio' && state.shotDrafts.has(shotDraftKey(projectId, shotId))) {
      return 'Hãy lưu lời bình đã chỉnh sửa trước khi thu âm lại.';
    }
    await api(`${path}/regenerate?target=${action}`, { method: 'POST' });
    return action === 'audio' ? 'Đã thu âm lại lời bình.' : 'Đã tạo lại ảnh.';
  });
}

function populateVoicesForLanguage(lang) {
  const allVoices = state.allVoices || [];
  if (!allVoices.length) return;
  const select = el('voiceSelect');
  const prevValue = select.value;
  const filtered = allVoices.filter((v) => !v.language || v.language === lang);
  const list = lang === 'auto' ? [] : filtered;
  select.replaceChildren(new Option('Tự chọn theo ngôn ngữ', 'auto'), ...list.map((voice) => {
    const base = voice.label.split(' — ')[0];
    const suffix = voice.available === false ? ' (cần cài)' : '';
    const option = new Option(`${base}${suffix}`, voice.id);
    option.disabled = voice.available === false;
    return option;
  }));
  if (list.some((v) => v.id === prevValue && v.available !== false)) {
    select.value = prevValue;
  }
}

async function checkConnection() {
  try {
    const { llm, voices, languages, mflux } = await api('/api/health');
    state.hasFal = Boolean(llm?.fal_configured);
    updateDrawingMode();
    const mfluxOption = el('providerSelect').querySelector('[value="mflux"]');
    mfluxOption.disabled = !mflux?.configured || (!mflux.weights_detected && !mflux.generated);
    mfluxOption.textContent = 'MFLUX · Chỉ tạo ảnh trên Mac · ' + (mflux?.generated ? 'Đã sinh thử' :
      mflux?.weights_detected ? 'Có tệp mô hình' : mflux?.configured ? 'Thiếu trọng số' : 'Chưa cài CLI');
    if (state.project) renderProject(state.project);
    el('llmStatusPill').dataset.state = llm?.online ? 'online' : 'offline';
    const local = llm?.provider === 'ollama';
    const name = local ? `Ollama · ${llm.model}` : llm?.model || 'AI';
    setText('llmStatusText', llm?.online ? name : (local && llm.error) || `${name} chưa kết nối`);
    el('providerSelect').querySelector('[value="svg_2d"]').textContent = `Bản phác thảo · ${name}`;
    el('quotaLink').hidden = !llm?.quota_check_url;
    if (llm?.quota_check_url?.startsWith('https://')) el('quotaLink').href = llm.quota_check_url;
    if (languages?.length && el('languageSelect')) {
      const langSel = el('languageSelect');
      const curLang = langSel.value;
      langSel.replaceChildren(new Option('Tự nhận diện tiếng Việt hoặc tiếng Anh', 'auto'), ...languages.map((l) => new Option(l.label, l.code)));
      if (languages.some((l) => l.code === curLang)) langSel.value = curLang;
    }
    if (voices?.length) {
      state.allVoices = voices;
      populateVoicesForLanguage(el('languageSelect')?.value || 'en');
    }
  } catch {
    el('llmStatusPill').dataset.state = 'offline';
    setText('llmStatusText', 'Studio mất kết nối');
  }
}

function showProviderSettings() {
  const local = el('cfgProvider').value === 'ollama';
  for (const id of ['cfgBaseUrl', 'cfgModel']) el(id).closest('label').hidden = local;
  el('cfgLocalModel').closest('label').hidden = !local;
}

async function openSettings() {
  const dialog = el('settingsModal');
  el('settingsFields').disabled = true;
  el('saveSettingsBtn').disabled = true;
  feedback('settingsStatus', 'Đang tải cài đặt…');
  dialog.showModal();
  try {
    const settings = await api('/api/settings');
    el('cfgProvider').value = settings.LLM_PROVIDER || 'ollama';
    el('cfgLocalModel').value = settings.OLLAMA_MODEL || 'qwen3:4b';
    showProviderSettings();
    el('cfgBaseUrl').value = settings.NHUBCODE_BASE_URL || '';
    el('cfgModel').value = settings.NHUBCODE_MODEL || '';
    for (const [id, hasKey] of [
      ['cfgGeminiKey', settings.has_gemini_key],
      ['cfgOpenAiKey', settings.has_openai_key],
      ['cfgFalKey', settings.has_fal_key],
    ]) {
      if (!el(id)) continue;
      el(id).value = '';
      el(id).placeholder = hasKey ? 'Để trống để dùng khóa hiện tại' : 'Nhập khóa API';
    }
    el('settingsFields').disabled = !settings.allow_runtime_settings;
    el('saveSettingsBtn').disabled = !settings.allow_runtime_settings;
    feedback('settingsStatus', settings.allow_runtime_settings ? '' : 'Chế độ chỉ đọc. Có thể đổi LLM_PROVIDER và OLLAMA_MODEL trong .env.');
  } catch (error) {
    feedback('settingsStatus', error.message, 'error');
  }
}

async function saveSettings(event) {
  event.preventDefault();
  const button = el('saveSettingsBtn');
  button.disabled = true;
  feedback('settingsStatus', 'Đang lưu cài đặt…');
  try {
    await api('/api/settings', {
      method: 'POST',
      body: {
        LLM_PROVIDER: el('cfgProvider').value,
        OLLAMA_MODEL: el('cfgLocalModel').value.trim(),
        NHUBCODE_BASE_URL: el('cfgBaseUrl').value.trim(),
        NHUBCODE_MODEL: el('cfgModel').value.trim(),
        GEMINI_API_KEY: el('cfgGeminiKey').value.trim() || '***KEEP***',
        OPENAI_API_KEY: el('cfgOpenAiKey')?.value.trim() || '***KEEP***',
        FAL_KEY: el('cfgFalKey').value.trim() || '***KEEP***',
      },
    });
    el('settingsModal').close();
    toast('Đã lưu cài đặt API.');
    void checkConnection();
  } catch (error) {
    feedback('settingsStatus', error.message, 'error');
  } finally {
    button.disabled = false;
  }
}

function init() {
  initWorkspace();
  el('cfgProvider').addEventListener('change', showProviderSettings);
  const form = el('productionForm');
  document.querySelector('.skip-link').addEventListener('click', (event) => {
    event.preventDefault();
    el('workspace').focus();
  });
  form.addEventListener('submit', startProduction);
  form.addEventListener('change', (event) => {
    if (event.target.name === 'inputMode') updateEditor();
    if (event.target.name === 'aspectRatio') state.initializedRatio = true;
    if (['referenceFile', 'referenceRights'].includes(event.target.name)) resetReference();
  });
  el('rawInput').addEventListener('input', () => {
    updateEditor();
    el('rawInput').removeAttribute('aria-invalid');
    feedback('productionError', '');
  });
  el('loadSampleBtn').addEventListener('click', loadSample);
  el('loadRaceSampleBtn')?.addEventListener('click', loadRaceSample);
  el('refreshPresetsBtn')?.addEventListener('click', refreshStylePresets);

  el('stylePresetGrid')?.addEventListener('click', (event) => {
    const card = event.target.closest('[data-preset]');
    if (card) selectPreset(card.dataset.preset);
  });
  el('templateVideoList')?.addEventListener('click', (event) => {
    const btn = event.target.closest('[data-extract]');
    if (btn) void extractPresetFromTemplate(btn.dataset.extract, btn);
  });

  el('referenceUrl').addEventListener('input', resetReference);
  el('referencePanel').addEventListener('keydown', (event) => {
    if (event.target.id === 'referenceUrl' && event.key === 'Enter') {
      event.preventDefault();
      if (!state.referenceRequest) void analyzeReference();
    }
  });
  el('analyzeReferenceBtn').addEventListener('click', analyzeReference);
  el('clearReferenceBtn').addEventListener('click', () => {
    resetReference();
    el('analyzeReferenceBtn').focus();
  });

  el('previewLive').addEventListener('click', togglePreview);
  el('previewFormats').addEventListener('click', (event) => {
    const button = event.target.closest('[data-ratio]');
    if (button && state.project) {
      closePreview();
      state.previewRatio = button.dataset.ratio;
      renderPlayer(state.project.outputs || {}, busyStatuses.has(state.project.status));
      el('previewFormats').querySelector('[aria-pressed="true"]')?.focus();
    }
  });

  document.addEventListener('click', (event) => {
    const block = event.target.closest('[data-seek], [data-jump]');
    if (!block) return;
    const id = block.dataset.seek || block.dataset.jump;
    const shot = state.project?.shots.find(s => s.shot_id === id);
    if (!shot) return;
    const second = Number(block.dataset.second ?? shot.start_sec ?? 0);
    const video = el('videoContainer').querySelector('video');
    if (state.preview) state.preview.seek(second);
    else if (video) video.currentTime = second;
    markPosition(second);
    if (block.dataset.seek && (state.preview || video)) {
      if (compactScreen.matches) el('previewTitle').scrollIntoView({block: 'nearest'});
      return;
    }
    const card = el('shotsGrid').querySelector(`[data-shot="${CSS.escape(id)}"]`);
    if (card) {
      card.scrollIntoView({ behavior: 'smooth', block: 'center' });
      card.classList.add('highlight');
      setTimeout(() => card.classList.remove('highlight'), 1800);
    }
  });

  el('generateThumbBtn')?.addEventListener('click', () => projectAction(async (path) => {
    await api(`${path}/thumbnail`, { method: 'POST' });
    return 'Đã tạo ảnh bìa YouTube 1280×720.';
  }));
  el('runPrerenderQaBtn')?.addEventListener('click', () => projectAction(async (path) => {
    toast('Đang chụp khung hình toàn bộ các cảnh & chạy kiểm duyệt trước khi xuất…', 'info');
    const res = await api(`${path}/prerender-qa`, { method: 'POST' });
    return res.report?.summary || 'Đã cập nhật lưới Storyboard và hoàn tất kiểm tra trước khi xuất.';
  }));
  el('runVisionQaBtn')?.addEventListener('click', () => projectAction(async (path) => {
    const res = await api(`${path}/vision-qa`, { method: 'POST' });
    if (!res.report.vision_checked) return res.report.vision_summary || 'Chưa chạy Vision.';
    const score = res.report.vision_score;
    return `Đã hoàn tất Vision Self-QA (${score}/100).`;
  }));

  for (const ratio of ['16:9', '9:16']) {
    el(`render${ratio.replace(':', 'x')}Btn`).addEventListener('click', () => projectAction(async (path) => {
      state.previewRatio = ratio;
      await api(`${path}/render`, { method: 'POST', body: { aspect_ratio: ratio } });
      return `Đang xuất video khung hình ${ratio}...`;
    }));
  }

  el('projectList')?.addEventListener('click', (event) => {
    const renameBtn = event.target.closest('button[data-rename-project]');
    if (renameBtn) {
      event.preventDefault();
      event.stopPropagation();
      renameProject(renameBtn.dataset.renameProject);
      return;
    }
    const btn = event.target.closest('button[data-delete-project]');
    if (!btn) return;
    event.preventDefault();
    event.stopPropagation();
    deleteProject(btn.dataset.deleteProject);
  });

  el('projectList')?.addEventListener('change', (event) => {
    const cb = event.target.closest('input[data-select-project]');
    if (!cb) return;
    if (!state.selectedProjects) state.selectedProjects = new Set();
    if (cb.checked) state.selectedProjects.add(cb.dataset.selectProject);
    else state.selectedProjects.delete(cb.dataset.selectProject);
    renderProjectLibrary();
  });

  el('selectAllProjects')?.addEventListener('change', (event) => {
    if (!state.selectedProjects) state.selectedProjects = new Set();
    const normalize = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replaceAll('đ', 'd');
    const term = normalize(el('projectSearch').value.trim());
    const visible = state.projects.filter(p => normalize(p.title).includes(term) && !busyStatuses.has(p.status));
    if (event.target.checked) {
      visible.forEach(p => state.selectedProjects.add(p.id));
    } else {
      visible.forEach(p => state.selectedProjects.delete(p.id));
    }
    renderProjectLibrary();
  });

  el('deleteSelectedProjectsBtn')?.addEventListener('click', deleteSelectedProjects);

  el('uploadTemplateBtn')?.addEventListener('click', () => {
    el('templateUploadInput')?.click();
  });

  el('templateUploadInput')?.addEventListener('change', async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    const btn = el('uploadTemplateBtn');
    const prevHtml = btn.innerHTML;
    btn.disabled = true;
    btn.textContent = 'Đang tải…';
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await fetch('/api/templates/upload', { method: 'POST', body: form });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || `Tải lên thất bại (${res.status})`);
      el('toggleTemplates').setAttribute('aria-expanded', 'true');
      el('templateVideoList').hidden = false;
      toast(`Đã tải lên video mẫu ${data.filename} (${data.size_mb} MB). Bấm "Phân tích" để tạo mẫu.`);
      await loadStylePresets();
    } catch (error) {
      toast(error.message || 'Lỗi tải video mẫu.', 'error');
    } finally {
      btn.disabled = false;
      btn.innerHTML = prevHtml;
      event.target.value = '';
    }
  });
  el('providerSelect').addEventListener('change', updateDrawingMode);
  el('languageSelect')?.addEventListener('change', (e) => {
    populateVoicesForLanguage(e.target.value);
  });
  el('retryFailedBtn').addEventListener('click', () => projectAction(async (path) => {
    await api(`${path}/resume`, { method: 'POST' });
    return 'Đang thử lại các cảnh lỗi...';
  }));
  el('resumeProjectBtn').addEventListener('click', () => projectAction(async (path) => {
    await api(`${path}/resume`, { method: 'POST' });
    return 'Đang tiếp tục sản xuất...';
  }));

  el('shotsGrid').addEventListener('input', (event) => {
    const shotId = event.target.closest('[data-shot]')?.dataset.shot;
    if (shotId && event.target.name === 'narration') {
      const key = shotDraftKey(state.projectId, shotId);
      const original = spokenText(state.project, state.project.shots.find((shot) => shot.shot_id === shotId));
      if (event.target.value === original) state.shotDrafts.delete(key);
      else state.shotDrafts.set(key, event.target.value);
    }
  });
  el('shotsGrid').addEventListener('change', (event) => {
    if (['template', 'image'].includes(event.target.name)) handleShot(event.target);
  });
  el('shotsGrid').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-action]');
    if (button) handleShot(button);
  });

  for (const [button, source] of [['copyYtBtn', 'ytSeoBox'], ['copySocialBtn', 'socialSeoBox']]) {
    el(button).addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(el(source).textContent);
        toast('Đã sao chép nội dung.');
      } catch {
        toast('Không thể sao chép tự động. Hãy chọn và sao chép nội dung trong ô.', 'error');
      }
    });
  }

  el('openSettingsBtn').addEventListener('click', openSettings);
  el('closeSettingsBtn').addEventListener('click', () => el('settingsModal').close());
  el('settingsForm').addEventListener('submit', saveSettings);
  window.addEventListener('hashchange', () => openRoute({ focus: true }));

  updateEditor();
  void refreshStylePresets();
  void openRoute();
  void refreshProjects();
  void checkConnection();
}

if (window.CineUI) {
  init();
} else {
  el('workspace').textContent = 'Thiếu gói giao diện. Chạy npm ci và npm run build:preview trong thư mục dự án, rồi tải lại trang.';
}

// Style Gallery live preview switcher (v15)
(() => {
  const STYLE_PREVIEWS = {
    bouzuu_comic: {
      caption: 'Hoạt hình 2D Comic kiểu Bouzuu · Nhân vật đầu tròn viền đen dày, nền xám trầm, phụ đề hộp trắng (0 USD).',
      provider: 'bouzuu_comic',
      visualStyle: 'bouzuu_comic_2d',
      presetId: 'dark_documentary_2d',
      html: `<svg viewBox="0 0 640 360" xmlns="http://www.w3.org/2000/svg">
        <rect width="640" height="360" fill="#4f595c"/>
        <rect x="34" y="18" width="260" height="288" fill="#9ea8a9" stroke="#111416" stroke-width="4"/>
        <line x1="164" y1="18" x2="164" y2="306" stroke="#111416" stroke-width="4"/>
        <rect x="430" y="28" width="76" height="100" fill="#7c8587" stroke="#111416" stroke-width="3"/>
        <rect x="456" y="245" width="184" height="115" fill="#2c3336" stroke="#111416" stroke-width="4"/>
        <g transform="translate(390 218)">
          <path d="M-26 24 L-48 88 M26 24 L52 72" stroke="#111416" stroke-width="6" stroke-linecap="round"/>
          <path d="M-28 20 Q-28 4 0 4 Q28 4 28 20 L34 106 H-34 Z" fill="#7c6e4b" stroke="#111416" stroke-width="4"/>
          <g transform="translate(0 -32)">
            <ellipse rx="38" ry="35" fill="#ecefed" stroke="#111416" stroke-width="4"/>
            <path d="M-36 -10 Q-30 -38 0 -38 Q30 -38 36 -10 Q18 -18 0 -14 Q-18 -18 -36 -10 Z" fill="#4b392c" stroke="#111416" stroke-width="3.5"/>
            <circle cx="-14" cy="-2" r="3.5" fill="#111416"/><circle cx="14" cy="-2" r="3.5" fill="#111416"/>
            <path d="M-22 -12 L-6 -8 M22 -12 L6 -8" stroke="#111416" stroke-width="3" stroke-linecap="round"/>
            <path d="M-1 0 L-4 9 L3 9" fill="none" stroke="#111416" stroke-width="2.5"/>
            <path d="M-7 19 L7 18" stroke="#111416" stroke-width="2.8" stroke-linecap="round"/>
          </g>
        </g>
        <g transform="translate(192 246) scale(1.22)">
          <path d="M-28 20 Q-28 4 0 4 Q28 4 28 20 L34 106 H-34 Z" fill="#4d6578" stroke="#111416" stroke-width="4"/>
          <ellipse cy="-32" rx="38" ry="35" fill="#ecefed" stroke="#111416" stroke-width="4"/>
          <path d="M-39 -36 Q-40 -70 0 -70 Q40 -70 39 -36 Q24 -22 0 -26 Q-24 -22 -39 -36 Z" fill="#2c3338" stroke="#111416" stroke-width="4"/>
        </g>
        <rect x="175" y="308" width="290" height="34" rx="4" fill="#ffffff" stroke="#111416" stroke-width="2"/>
        <text x="320" y="330" text-anchor="middle" fill="#111416" font-family="Inter,sans-serif" font-size="15" font-weight="700">khuôn mặt không chút huyết sắc.</text>
      </svg>`,
    },
    line_art: {
      caption: 'Hoạt hình nét vẽ 2D tối giản · Nhân vật Stickman nét trắng trên nền tối, chữ nhấn & biểu đồ (0 USD).',
      provider: 'line_art',
      visualStyle: 'dark_historical_2d',
      presetId: 'dark_documentary_2d',
      html: `<img src="/static/line-art-preview.jpg" alt="Mẫu Hoạt hình nét vẽ 2D tối giản">`,
    },
    star_trail_race: {
      caption: 'Đua dữ liệu Star Trail · Vệt sáng đua thứ hạng theo thời gian, HUD NO.1 & hiệu ứng vượt ngôi (0 USD).',
      provider: 'line_art',
      visualStyle: 'dark_historical_2d',
      presetId: 'star_trail_race',
      html: `<svg viewBox="0 0 640 360" xmlns="http://www.w3.org/2000/svg">
        <rect width="640" height="360" fill="#060913"/>
        <path d="M40 270 Q200 250 320 180 T580 90" fill="none" stroke="#38bdf8" stroke-width="5" stroke-linecap="round"/>
        <path d="M40 210 Q220 220 340 205 T580 155" fill="none" stroke="#a855f7" stroke-width="4" stroke-linecap="round" opacity="0.85"/>
        <path d="M40 150 Q210 140 330 230 T580 235" fill="none" stroke="#f97316" stroke-width="4" stroke-linecap="round" opacity="0.8"/>
        <circle cx="580" cy="90" r="8" fill="#ffffff"/>
        <rect x="28" y="24" width="168" height="44" rx="8" fill="rgba(15,23,42,0.85)" stroke="rgba(56,189,248,0.5)"/>
        <text x="44" y="51" fill="#38bdf8" font-family="Inter,sans-serif" font-size="16" font-weight="800">NO.1 · 2026</text>
      </svg>`,
    },
  };

  function applyStyleChoice(choice) {
    const cfg = STYLE_PREVIEWS[choice] || STYLE_PREVIEWS.bouzuu_comic;
    const visual = document.getElementById('stylePreviewVisual');
    const caption = document.getElementById('stylePreviewCaption');
    if (visual) visual.innerHTML = cfg.html;
    if (caption) caption.textContent = cfg.caption;
    document.querySelectorAll('#styleGalleryTabs .style-tab').forEach((btn) => {
      const active = btn.dataset.styleChoice === choice;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', String(active));
    });
    const provSel = document.getElementById('providerSelect');
    if (provSel && provSel.value !== cfg.provider) {
      provSel.value = cfg.provider;
      provSel.dispatchEvent(new Event('change', { bubbles: true }));
    }
    const styleSel = document.getElementById('styleSelect');
    if (styleSel && cfg.visualStyle) {
      styleSel.value = cfg.visualStyle;
    }
    if (typeof state !== 'undefined' && cfg.presetId) {
      state.selectedPresetId = cfg.presetId;
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    const tabs = document.getElementById('styleGalleryTabs');
    if (!tabs) return;
    tabs.addEventListener('click', (e) => {
      const btn = e.target.closest('.style-tab[data-style-choice]');
      if (!btn) return;
      applyStyleChoice(btn.dataset.styleChoice);
    });
    applyStyleChoice('bouzuu_comic');
  });
})();

// Scalable Style Selector + Learn Style from Template Video (v15.1)
(() => {
  const BUILTIN_STYLES = {
    bouzuu_comic: {
      caption: 'Hoạt hình 2D Comic kiểu Bouzuu · Nhân vật đầu tròn viền đen dày, nền xám trầm, phụ đề hộp trắng (0 USD).',
      provider: 'bouzuu_comic',
      visualStyle: 'bouzuu_comic_2d',
      presetId: 'dark_documentary_2d',
    },
    line_art: {
      caption: 'Hoạt hình nét vẽ 2D tối giản · Nhân vật Stickman nét trắng trên nền tối, chữ nhấn & biểu đồ (0 USD).',
      provider: 'line_art',
      visualStyle: 'dark_historical_2d',
      presetId: 'dark_documentary_2d',
      html: `<img src="/static/line-art-preview.jpg" alt="Mẫu Hoạt hình nét vẽ 2D tối giản">`,
    },
    star_trail_race: {
      caption: 'Đua dữ liệu Star Trail · Vệt sáng đua thứ hạng theo thời gian, HUD NO.1 & hiệu ứng vượt ngôi (0 USD).',
      provider: 'line_art',
      visualStyle: 'dark_historical_2d',
      presetId: 'star_trail_race',
    },
  };

  let customPresets = [];

  async function syncCustomStyles(selectId = '') {
    try {
      const data = await api('/api/style-presets');
      const builtins = new Set(['dark_documentary_2d', 'star_trail_race', 'tech_explainer_ui', 'clean_explainer_ui', 'bouzuu_comic_2d']);
      customPresets = (data.presets || []).filter((p) => !builtins.has(p.id));
      const group = document.getElementById('customStyleGroup');
      if (group) {
        group.innerHTML = customPresets.length
          ? customPresets.map((p) => `<option value="preset:${escapeHtml(p.id)}">${escapeHtml(p.name)}</option>`).join('')
          : '<option value="" disabled>(Chưa có style tự học nào)</option>';
      }
      const vidSel = document.getElementById('styleExistingVideoSelect');
      if (vidSel) {
        const vids = data.template_videos || [];
        vidSel.innerHTML = '<option value="">-- Hoặc tải video mới bên dưới --</option>' +
          vids.map((v) => `<option value="${escapeHtml(v.filename)}">${escapeHtml(v.filename)} (${v.size_mb} MB)</option>`).join('');
      }
      const sel = document.getElementById('styleGallerySelect');
      if (selectId && sel) {
        sel.value = selectId;
        renderSelectedStyle(selectId);
      }
    } catch (_) {}
  }

  function renderSelectedStyle(val) {
    const visual = document.getElementById('stylePreviewVisual');
    const caption = document.getElementById('stylePreviewCaption');
    if (val && val.startsWith('preset:')) {
      const pid = val.slice(7);
      const preset = customPresets.find((p) => p.id === pid);
      const label = preset?.name || document.querySelector(`#styleGallerySelect option[value="${CSS.escape(val)}"]`)?.textContent || pid;
      const imgUrl = `/api/style-presets/${encodeURIComponent(pid)}/preview?v=${Date.now()}`;
      if (visual) {
        visual.innerHTML = `<img src="${imgUrl}" alt="${escapeHtml(label)}">`;
      }
      const dna = preset?.style_dna;
      if (dna) {
        const provSel = document.getElementById('providerSelect');
        if (provSel && dna.recommended_provider && provSel.value !== dna.recommended_provider) {
          provSel.value = dna.recommended_provider;
          provSel.dispatchEvent(new Event('change', { bubbles: true }));
        }
        const styleSel = document.getElementById('styleSelect');
        if (styleSel && dna.visual_style_key) {
          styleSel.value = dna.visual_style_key;
        }
      }
      const form = document.getElementById('productionForm');
      if (preset?.aspect_ratio && form?.elements?.aspectRatio && !state.initializedRatio) {
        form.elements.aspectRatio.value = preset.aspect_ratio;
      }
      if (caption) {
        const dnaNote = dna?.vision_summary_vi || '';
        caption.textContent = preset
          ? `${preset.name} · ${dnaNote || `Học từ ${preset.source_video || 'video mẫu'}`} (nhịp ${preset.min_cut_sec}–${preset.max_cut_sec}s).`
          : `${label} · Style từ Kho Style.`;
      }
      if (typeof state !== 'undefined') state.selectedPresetId = pid;
      return;
    }
    const cfg = BUILTIN_STYLES[val] || BUILTIN_STYLES.bouzuu_comic;
    const provSel = document.getElementById('providerSelect');
    if (provSel && provSel.value !== cfg.provider) {
      provSel.value = cfg.provider;
      provSel.dispatchEvent(new Event('change', { bubbles: true }));
    }
    const styleSel = document.getElementById('styleSelect');
    if (styleSel && cfg.visualStyle) styleSel.value = cfg.visualStyle;
    if (typeof state !== 'undefined' && cfg.presetId) state.selectedPresetId = cfg.presetId;
    if (val === 'bouzuu_comic' && visual) {
      visual.innerHTML = `<svg viewBox="0 0 640 360" xmlns="http://www.w3.org/2000/svg">
        <rect width="640" height="360" fill="#4f595c"/>
        <rect x="34" y="18" width="260" height="288" fill="#9ea8a9" stroke="#111416" stroke-width="4"/>
        <line x1="164" y1="18" x2="164" y2="306" stroke="#111416" stroke-width="4"/>
        <rect x="430" y="28" width="76" height="100" fill="#7c8587" stroke="#111416" stroke-width="3"/>
        <rect x="456" y="245" width="184" height="115" fill="#2c3336" stroke="#111416" stroke-width="4"/>
        <g transform="translate(390 218)">
          <path d="M-26 24 L-48 88 M26 24 L52 72" stroke="#111416" stroke-width="6" stroke-linecap="round"/>
          <path d="M-28 20 Q-28 4 0 4 Q28 4 28 20 L34 106 H-34 Z" fill="#7c6e4b" stroke="#111416" stroke-width="4"/>
          <g transform="translate(0 -32)">
            <ellipse rx="38" ry="35" fill="#ecefed" stroke="#111416" stroke-width="4"/>
            <path d="M-36 -10 Q-30 -38 0 -38 Q30 -38 36 -10 Q18 -18 0 -14 Q-18 -18 -36 -10 Z" fill="#4b392c" stroke="#111416" stroke-width="3.5"/>
            <circle cx="-14" cy="-2" r="3.5" fill="#111416"/><circle cx="14" cy="-2" r="3.5" fill="#111416"/>
            <path d="M-22 -12 L-6 -8 M22 -12 L6 -8" stroke="#111416" stroke-width="3" stroke-linecap="round"/>
            <path d="M-1 0 L-4 9 L3 9" fill="none" stroke="#111416" stroke-width="2.5"/>
            <path d="M-7 19 L7 18" stroke="#111416" stroke-width="2.8" stroke-linecap="round"/>
          </g>
        </g>
        <g transform="translate(192 246) scale(1.22)">
          <path d="M-28 20 Q-28 4 0 4 Q28 4 28 20 L34 106 H-34 Z" fill="#4d6578" stroke="#111416" stroke-width="4"/>
          <ellipse cy="-32" rx="38" ry="35" fill="#ecefed" stroke="#111416" stroke-width="4"/>
          <path d="M-39 -36 Q-40 -70 0 -70 Q40 -70 39 -36 Q24 -22 0 -26 Q-24 -22 -39 -36 Z" fill="#2c3338" stroke="#111416" stroke-width="4"/>
        </g>
        <rect x="175" y="308" width="290" height="34" rx="4" fill="#ffffff" stroke="#111416" stroke-width="2"/>
        <text x="320" y="330" text-anchor="middle" fill="#111416" font-family="Inter,sans-serif" font-size="15" font-weight="700">khuôn mặt không chút huyết sắc.</text>
      </svg>`;
    } else if (val === 'star_trail_race' && visual) {
      visual.innerHTML = `<img src="/api/style-presets/star_trail_race/preview" alt="Đua dữ liệu Star Trail">`;
    } else if (val === 'line_art' && visual) {
      visual.innerHTML = cfg.html;
    }
    if (caption) caption.textContent = cfg.caption;
  }

  document.addEventListener('DOMContentLoaded', () => {
    const sel = document.getElementById('styleGallerySelect');
    const openBtn = document.getElementById('openStyleExtractorBtn');
    const cancelBtn = document.getElementById('cancelExtractStyleBtn');
    const box = document.getElementById('styleExtractorBox');
    const runBtn = document.getElementById('runExtractStyleBtn');

    if (sel) {
      sel.addEventListener('change', () => renderSelectedStyle(sel.value));
      renderSelectedStyle(sel.value || 'bouzuu_comic');
    }
    if (openBtn && box) {
      openBtn.addEventListener('click', () => {
        box.hidden = !box.hidden;
        if (!box.hidden) syncCustomStyles();
      });
    }
    if (cancelBtn && box) {
      cancelBtn.addEventListener('click', () => { box.hidden = true; });
    }
    if (runBtn) {
      runBtn.addEventListener('click', async () => {
        const existingVid = document.getElementById('styleExistingVideoSelect')?.value || '';
        const fileInput = document.getElementById('styleVideoFileInput');
        const file = fileInput?.files?.[0];
        const customName = (document.getElementById('styleCustomNameInput')?.value || '').trim();
        if (!existingVid && !file) {
          toast('Hãy chọn 1 video mẫu hoặc tải tệp .mp4 lên.', 'error');
          return;
        }
        const prevText = runBtn.textContent;
        runBtn.disabled = true;
        runBtn.textContent = 'Đang phân tích…';
        try {
          let filename = existingVid;
          if (file) {
            const fd = new FormData();
            fd.append('file', file);
            const up = await fetch('/api/templates/upload', { method: 'POST', body: fd });
            const upData = await up.json();
            if (!up.ok) throw new Error(upData.detail || 'Tải video thất bại.');
            filename = upData.filename;
          }
          const created = await api('/api/style-presets/extract', {
            method: 'POST',
            body: { filename, name: customName },
          });
          toast(`Đã học xong Style "${created.name}".`);
          if (fileInput) fileInput.value = '';
          const nameInput = document.getElementById('styleCustomNameInput');
          if (nameInput) nameInput.value = '';
          if (box) box.hidden = true;
          await syncCustomStyles(`preset:${created.id}`);
          window.dispatchEvent(new CustomEvent('cineboard:styles-changed'));
        } catch (err) {
          toast(err.message || 'Không thể phân tích video mẫu.', 'error');
        } finally {
          runBtn.disabled = false;
          runBtn.textContent = prevText;
        }
      });
    }
    syncCustomStyles();
  });
})();

// Dedicated Style & Template Studio navbar view (v15.2)
(() => {
  function showStyleStudio(show) {
    const styleView = document.getElementById('styleStudioView');
    const createView = document.getElementById('createView');
    const projectView = document.getElementById('projectView');
    const navBtn = document.getElementById('openStyleStudioBtn');
    const newBtn = document.getElementById('newProjectBtn');
    if (!styleView) return;
    if (show) {
      if (createView) createView.hidden = true;
      if (projectView) projectView.hidden = true;
      styleView.hidden = false;
      navBtn?.classList.add('is-active');
      newBtn?.removeAttribute('aria-current');
      setText('currentViewLabel', 'Kho Style & Video mẫu');
      renderStyleStudioCards();
    } else {
      styleView.hidden = true;
      navBtn?.classList.remove('is-active');
    }
  }

  async function renderStyleStudioCards() {
    const listEl = document.getElementById('styleStudioList');
    if (!listEl) return;
    try {
      const data = await api('/api/style-presets');
      const items = (data.presets || []);
      if (!items.length) {
        listEl.innerHTML = '<p class="library-empty">Chưa có style nào. Hãy tải video mẫu ở cột bên trái để phân tích.</p>';
        return;
      }
      const familyNames = {
        comic_rig_2d: '2D Comic Rig',
        cinematic_2d: '2D Điện ảnh',
        minimal_explainer: 'Nét vẽ Giải thích',
        data_motion: 'Đua dữ liệu',
      };
      const builtinIds = new Set(['dark_documentary_2d', 'star_trail_race', 'tech_explainer_ui', 'clean_explainer_ui', 'bouzuu_comic_2d']);
      listEl.innerHTML = items.map((p) => {
        const isBuiltin = builtinIds.has(p.id);
        const famLabel = familyNames[p.style_dna?.engine_family] || p.visual_mode || '2D';
        const summaryLine = p.style_dna?.vision_summary_vi || '';
        return `
        <div class="style-studio-card">
          <div class="style-studio-thumb" style="background:${escapeHtml(p.bg_color || '#14191f')}">
            <img src="/api/style-presets/${encodeURIComponent(p.id)}/preview?v=${Date.now()}" alt="${escapeHtml(p.name)}" onerror="this.outerHTML='<div style=\\'height:100%;display:flex;align-items:center;justify-content:center;padding:12px;text-align:center;color:#e2e8f0;font-weight:700;font-size:13px;border-bottom:3px solid ${escapeHtml(p.accent_color || '#8b5cf6')}\\'>${escapeHtml(p.name.slice(0, 36))}</div>'">
          </div>
          <div class="style-studio-body">
            <div class="style-title-row">
              <strong class="style-card-title" data-style-title="${escapeHtml(p.id)}">${escapeHtml(p.name)}</strong>
              ${isBuiltin ? '' : `<button type="button" class="inline-edit-icon" data-rename-style="${escapeHtml(p.id)}" data-style-name="${escapeHtml(p.name)}" title="Đổi tên Style" aria-label="Đổi tên Style">${icon('edit')}</button>`}
            </div>
            <small><span class="dna-family-tag">${escapeHtml(famLabel)}</span> · ${escapeHtml(p.source_video || (isBuiltin ? 'Style có sẵn' : 'Video mẫu'))}</small>
            ${summaryLine ? `<small style="opacity:0.82">${escapeHtml(summaryLine)}</small>` : ''}
            <div class="button-row">
              <button type="button" class="button button-tiny button-primary" data-use-style="${escapeHtml(p.id)}">Dùng Style này</button>
              ${isBuiltin ? '' : `<button type="button" class="button button-tiny button-danger-soft" data-del-style="${escapeHtml(p.id)}">Xóa</button>`}
            </div>
          </div>
        </div>
      `;
      }).join('');
    } catch (_) {}
  }

  document.addEventListener('DOMContentLoaded', () => {
    window.addEventListener('cineboard:styles-changed', renderStyleStudioCards);
    document.getElementById('openStyleStudioBtn')?.addEventListener('click', () => {
      showStyleStudio(true);
    });
    document.getElementById('newProjectBtn')?.addEventListener('click', (e) => {
      e.preventDefault();
      showStyleStudio(false);
      const createView = document.getElementById('createView');
      const projectView = document.getElementById('projectView');
      if (createView) createView.hidden = false;
      if (projectView) projectView.hidden = true;
      document.getElementById('newProjectBtn')?.setAttribute('aria-current', 'page');
      setText('currentViewLabel', 'Tạo video');
      if (location.hash) location.hash = '';
    });
    window.addEventListener('hashchange', () => {
      showStyleStudio(false);
    });
    document.getElementById('styleStudioList')?.addEventListener('click', async (e) => {
      const useBtn = e.target.closest('button[data-use-style]');
      if (useBtn) {
        const pid = useBtn.dataset.useStyle;
        showStyleStudio(false);
        const createView = document.getElementById('createView');
        if (createView) createView.hidden = false;
        setText('currentViewLabel', 'Tạo video');
        const sel = document.getElementById('styleGallerySelect');
        if (sel) {
          const builtinMap = {
            bouzuu_comic_2d: 'bouzuu_comic',
            dark_documentary_2d: 'line_art',
            star_trail_race: 'star_trail_race',
          };
          let targetVal = builtinMap[pid] || `preset:${pid}`;
          if (![...sel.options].some((o) => o.value === targetVal)) {
            const grp = document.getElementById('customStyleGroup') || sel;
            const opt = document.createElement('option');
            opt.value = targetVal;
            opt.textContent = useBtn.closest('.style-studio-card')?.querySelector('.style-card-title')?.textContent?.trim() || pid;
            grp.appendChild(opt);
          }
          sel.value = targetVal;
          sel.dispatchEvent(new Event('change', { bubbles: true }));
        }
        return;
      }
      const renameBtn = e.target.closest('button[data-rename-style]');
      if (renameBtn) {
        const pid = renameBtn.dataset.renameStyle;
        const curName = renameBtn.dataset.styleName || '';
        const row = renameBtn.closest('.style-title-row');
        const titleEl = row?.querySelector('.style-card-title');
        if (!row || !titleEl) return;
        const input = document.createElement('input');
        input.type = 'text';
        input.className = 'inline-rename-input';
        input.value = curName;
        input.maxLength = 100;
        titleEl.replaceWith(input);
        renameBtn.hidden = true;
        input.focus();
        input.select();
        let done = false;
        const finish = async (save) => {
          if (done) return;
          done = true;
          const trimmed = input.value.trim();
          if (save && trimmed && trimmed !== curName) {
            try {
              await api(`/api/style-presets/${encodeURIComponent(pid)}`, { method: 'PATCH', body: { name: trimmed } });
              toast(`Đã đổi tên Style thành "${trimmed}".`);
            } catch (err) {
              toast(err.message || 'Không thể đổi tên Style.', 'error');
            }
          }
          await renderStyleStudioCards();
        };
        input.addEventListener('keydown', (ev) => {
          if (ev.key === 'Enter') { ev.preventDefault(); finish(true); }
          if (ev.key === 'Escape') { ev.preventDefault(); finish(false); }
        });
        input.addEventListener('blur', () => finish(true));
        return;
      }
      const delBtn = e.target.closest('button[data-del-style]');
      if (delBtn) {
        const pid = delBtn.dataset.delStyle;
        try {
          await api(`/api/style-presets/${encodeURIComponent(pid)}`, { method: 'DELETE' });
          toast('Đã xóa Style.');
          await renderStyleStudioCards();
        } catch (err) {
          toast(err.message || 'Không thể xóa Style.', 'error');
        }
      }
    });
  });
})();

// Custom Dark Studio Select enhancer (replaces native macOS popup)
(() => {
  function enhanceSelect(selectEl) {
    if (!selectEl || selectEl.dataset.cselEnhanced) return;
    selectEl.dataset.cselEnhanced = '1';
    const wrap = document.createElement('div');
    wrap.className = 'csel-wrap';
    selectEl.parentNode.insertBefore(wrap, selectEl);
    wrap.appendChild(selectEl);
    selectEl.hidden = true;

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'csel-trigger';
    trigger.innerHTML = `<span class="csel-label"></span><svg class="csel-arrow" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`;
    const menu = document.createElement('div');
    menu.className = 'csel-menu';
    menu.hidden = true;
    wrap.append(trigger, menu);

    const sync = () => {
      const selectedOpt = selectEl.options[selectEl.selectedIndex];
      trigger.querySelector('.csel-label').textContent = selectedOpt ? selectedOpt.textContent : '';
      menu.innerHTML = '';
      for (const child of selectEl.children) {
        if (child.tagName === 'OPTGROUP') {
          const gl = document.createElement('div');
          gl.className = 'csel-group-label';
          gl.textContent = child.label;
          menu.appendChild(gl);
          for (const opt of child.children) addOpt(opt);
        } else if (child.tagName === 'OPTION') {
          addOpt(child);
        }
      }
    };
    const addOpt = (opt) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'csel-opt' + (opt.value === selectEl.value && !opt.disabled ? ' is-selected' : '');
      btn.disabled = opt.disabled;
      btn.textContent = opt.textContent;
      btn.addEventListener('click', () => {
        if (opt.disabled) return;
        selectEl.value = opt.value;
        selectEl.dispatchEvent(new Event('change', { bubbles: true }));
        close();
        sync();
      });
      menu.appendChild(btn);
    };
    const close = () => { menu.hidden = true; wrap.classList.remove('is-open'); };
    trigger.addEventListener('click', (e) => {
      e.stopPropagation();
      const willOpen = menu.hidden;
      document.querySelectorAll('.csel-wrap.is-open').forEach((w) => {
        w.classList.remove('is-open');
        const m = w.querySelector('.csel-menu');
        if (m) m.hidden = true;
      });
      if (willOpen) {
        sync();
        menu.hidden = false;
        wrap.classList.add('is-open');
      }
    });
    document.addEventListener('click', (e) => { if (!wrap.contains(e.target)) close(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
    selectEl.addEventListener('change', sync);
    new MutationObserver(sync).observe(selectEl, { childList: true, subtree: true });
    sync();
  }

  document.addEventListener('DOMContentLoaded', () => {
    enhanceSelect(document.getElementById('styleGallerySelect'));
    enhanceSelect(document.getElementById('styleExistingVideoSelect'));
  });
})();

// Enhanced Export Dialog + Automatic MP4 Download + Live Spinner (v15.4)
(() => {
  let pendingDownload = null;
  let origSummaryHtml = '';

  function setExportLoading(loading, label = 'Đang xuất video…') {
    const menu = document.getElementById('exportMenu');
    const summary = menu?.querySelector('summary');
    if (!menu || !summary) return;
    if (!origSummaryHtml) origSummaryHtml = summary.innerHTML;
    if (loading) {
      menu.classList.add('is-exporting');
      summary.innerHTML = `<span class="export-spinner" aria-hidden="true"></span><span>${escapeHtml(label)}</span>`;
    } else {
      menu.classList.remove('is-exporting');
      if (origSummaryHtml) summary.innerHTML = origSummaryHtml;
    }
  }

  function triggerDownload(url, filename) {
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  }

  document.addEventListener('DOMContentLoaded', () => {
    const goBtn = document.getElementById('startExportDownloadBtn');
    const menu = document.getElementById('exportMenu');
    if (menu) {
      menu.addEventListener('click', (e) => {
        if (e.target.closest('.export-panel')) e.stopPropagation();
      });
    }
    if (goBtn) {
      goBtn.addEventListener('click', async () => {
        if (!state.project?.id) return;
        const ratio = document.querySelector('input[name="exportRatio"]:checked')?.value || '16:9';
        const subs = document.getElementById('exportSubtitlesCheck')?.checked ?? true;
        if (menu) menu.open = false;
        state.previewRatio = ratio;
        const prevUrl = state.project.outputs?.[ratio] || '';
        pendingDownload = { projectId: state.project.id, ratio, prevUrl };
        setExportLoading(true, `Đang xuất ${ratio}…`);
        try {
          await api(`${projectPath(state.project.id)}/render`, {
            method: 'POST',
            body: { aspect_ratio: ratio, subtitles_enabled: subs },
          });
          toast(`Đang xuất video ${ratio}... Xong sẽ tự động tải về máy.`);
          if (typeof pollProject === 'function') pollProject(state.project.id);
        } catch (err) {
          pendingDownload = null;
          setExportLoading(false);
          toast(err.message || 'Không thể xuất video.', 'error');
        }
      });
    }

    // Watch for render progress/completion and auto-download the MP4 directly to the user's Mac
    setInterval(() => {
      if (!pendingDownload || !state.project || state.project.id !== pendingDownload.projectId) return;
      if (busyStatuses.has(state.project.status)) {
        const pct = Math.round(state.project.progress_percent || 0);
        setExportLoading(true, pct > 0 ? `Đang xuất ${pct}%…` : `Đang xuất ${pendingDownload.ratio}…`);
        return;
      }
      setExportLoading(false);
      const outUrl = state.project.outputs?.[pendingDownload.ratio];
      if (outUrl && outUrl !== pendingDownload.prevUrl) {
        const slug = (state.project.title || state.project.id).replace(/[^a-zA-Z0-9_-]+/g, '_').slice(0, 48);
        const filename = `${slug}_${pendingDownload.ratio.replace(':', 'x')}.mp4`;
        pendingDownload = null;
        toast(`Đã xuất xong! Đang tự động tải ${filename} về máy...`);
        triggerDownload(outUrl, filename);
      } else if (state.project.status === 'error') {
        pendingDownload = null;
      }
    }, 1200);
  });
})();
