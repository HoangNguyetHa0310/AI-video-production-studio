const el = (id) => document.getElementById(id);
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 });
const statusLabels = {
  created: 'Đang khởi tạo', parsing: 'Đang chia cảnh', ready_to_generate: 'Đã chia cảnh',
  generating_assets: 'Đang tạo hình và thu âm', assets_ready: 'Sẵn sàng xuất video',
  rendering: 'Đang xuất video', completed: 'Hoàn tất', needs_review: 'Cần kiểm tra', error: 'Có lỗi',
};
const reviewLabels = { draft: 'Bản nháp', review: 'Chờ duyệt', approved: 'Đã duyệt', locked: 'Đã khóa' };
const qualityLabels = {
  file_ok: 'tệp xuất', subtitles_ok: 'phụ đề', video_ok: 'hình ảnh',
  audio_ok: 'âm thanh', dimensions_ok: 'kích thước', duration_ok: 'thời lượng',
};
const busyStatuses = new Set(['created', 'parsing', 'generating_assets', 'rendering']);
const state = {
  hasFal: false, projectId: '', project: null, projects: [], pollTimer: null,
  referenceBrief: '', referenceRequest: null, previewRatio: '', shotSnapshot: '',
  shotDrafts: new Map(), actionPending: false, routeVersion: 0,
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
  box.textContent = message;
  box.dataset.kind = kind;
  box.hidden = !message;
}

let toastTimer;
function toast(message, kind = '') {
  clearTimeout(toastTimer);
  el('toast').dataset.kind = kind;
  el('toast').textContent = message;
  toastTimer = setTimeout(() => { el('toast').textContent = ''; }, 6000);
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

function updateEditor() {
  const idea = el('productionForm').elements.inputMode.value === 'idea';
  el('rawInputLabel').textContent = idea ? 'Nội dung ý tưởng' : 'Nội dung kịch bản';
  el('rawInput').placeholder = idea
    ? 'Ví dụ: Phim tài liệu hai phút về chuyến thám hiểm cuối cùng của tàu Endurance.'
    : 'Dán kịch bản 6 cột hoặc văn bản thô từ Word, Google Docs hay Sheets…';
  el('inputHint').textContent = idea ? 'Một hoặc vài câu về chủ đề bạn muốn kể' : 'Kịch bản 6 cột hoặc văn bản thô';
  el('inputCount').textContent = `${number.format(el('rawInput').value.length)} ký tự`;
}

async function loadSample() {
  const button = el('loadSampleBtn');
  const previous = el('rawInput').value;
  if (previous.trim() && !confirm('Thay nội dung hiện tại bằng kịch bản mẫu?')) return;
  button.disabled = true;
  try {
    const data = await api('/api/sample-script');
    if (el('rawInput').value !== previous) return;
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
  try {
    const project = await api('/api/projects', { method: 'POST', body: {
      raw_input: raw,
      reference_brief: state.referenceBrief,
      input_mode: form.elements.inputMode.value,
      aspect_ratio: form.elements.aspectRatio.value,
      voice_id: el('voiceSelect').value,
      visual_style: el('styleSelect').value,
      visual_provider: el('providerSelect').value,
      subtitles_enabled: el('subtitlesCheck').checked,
      auto_run_full_pipeline: true,
    } });
    el('referenceFile').value = '';
    el('referenceUrl').value = '';
    el('referenceRightsCheck').checked = false;
    el('referencePanel').open = false;
    resetReference();
    el('rawInput').value = '';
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

function projectLink(id) {
  return `#project/${encodeURIComponent(id)}`;
}

function projectPath(id) {
  return `/api/projects/${encodeURIComponent(id)}`;
}

function renderProjectLibrary() {
  const projects = state.projects;
  el('projectCount').textContent = number.format(projects.length);
  if (!projects.length) {
    el('projectList').innerHTML = '<p class="library-empty">Video bạn tạo sẽ xuất hiện ở đây.</p>';
    return;
  }
  el('projectList').innerHTML = projects.map((project) => `
    <a class="project-item" href="${projectLink(project.id)}" ${project.id === state.projectId ? 'aria-current="page"' : ''}>
      <span class="project-item-title">${escapeHtml(project.title)}</span>
      <span class="project-item-meta">${escapeHtml(project.aspect_ratio)} · ${escapeHtml(statusLabels[project.status] || project.status)}</span>
    </a>`).join('');
}

async function refreshProjects() {
  try {
    state.projects = await api('/api/projects');
    renderProjectLibrary();
  } catch (error) {
    el('projectList').textContent = error.message;
  }
}

async function openRoute({ focus = false } = {}) {
  const match = location.hash.match(/^#project\/([\w-]+)$/);
  const id = match?.[1] || '';
  const version = ++state.routeVersion;
  clearTimeout(state.pollTimer);
  state.projectId = id;
  state.project = null;
  state.previewRatio = '';
  state.shotSnapshot = '';
  el('createView').hidden = Boolean(id);
  el('projectView').hidden = !id;
  el('currentViewLabel').textContent = id ? 'Chi tiết dự án' : 'Tạo video';
  if (id) el('newProjectBtn').removeAttribute('aria-current');
  else el('newProjectBtn').setAttribute('aria-current', 'page');
  if (state.projects.length) renderProjectLibrary();
  if (focus) {
    window.scrollTo(0, 0);
    el(id ? 'projTitle' : 'createTitle').focus();
  }
  if (!id) return;
  el('visualNotice').hidden = true;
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
  if (el(id).textContent !== value) el(id).textContent = value;
}

function renderProject(project) {
  const busy = busyStatuses.has(project.status);
  setText('projTitle', project.title || 'Dự án video');
  setText('projMeta', `${number.format(project.shots.length)} cảnh · ${number.format(project.total_duration_sec || 0)} giây · ${project.aspect_ratio}`);
  const review = project.quality_checks?.review_shots;
  const sourceNotice = [project.visual_notice, review && `Xem lưu ý tại cảnh ${review}.`].filter(Boolean).join(' ');
  setText('visualNotice', sourceNotice);
  el('visualNotice').hidden = !sourceNotice;
  el('progressBox').hidden = project.status === 'completed';
  setText('progressStatusTitle', statusLabels[project.status] || 'Tiến độ sản xuất');
  setText('progressPercentText', `${project.progress_percent || 0}%`);
  el('projectProgress').value = project.progress_percent || 0;
  const failures = Object.entries(qualityLabels).filter(([key]) => project.quality_checks?.[key] === false);
  const qualityMessage = project.status === 'needs_review' && failures.length
    ? `Cần kiểm tra lại ${failures.map(([, label]) => label).join(', ')}.`
    : '';
  setText('progressMessageText', [project.progress_message, qualityMessage].filter(Boolean).join(' '));
  el('resumeProjectBtn').hidden = !['error', 'ready_to_generate', 'assets_ready'].includes(project.status);
  renderPlayer(project.outputs || {}, busy);
  const seo = project.seo || {};
  setText('ytSeoBox', [seo.youtube_title, seo.youtube_description, seo.chapters?.join('\n')].filter(Boolean).join('\n\n') || 'Nội dung sẽ hiện khi kịch bản đã được chia cảnh.');
  setText('socialSeoBox', [
    seo.tiktok_caption && `TikTok / Shorts\n${seo.tiktok_caption}`,
    seo.facebook_caption && `Facebook Reels\n${seo.facebook_caption}`,
    seo.hashtags?.join(' '),
  ].filter(Boolean).join('\n\n') || 'Nội dung sẽ hiện khi kịch bản đã được chia cảnh.');
  el('copyYtBtn').disabled = !seo.youtube_title;
  el('copySocialBtn').disabled = !seo.tiktok_caption && !seo.facebook_caption;
  const snapshot = JSON.stringify([project.id, project.shots, busy, state.hasFal]);
  if (state.shotSnapshot !== snapshot) {
    state.shotSnapshot = snapshot;
    renderShots(project);
  }
  syncProjectButtons();
}

const exportFiles = {
  '16:9': ['MP4 ngang', 'documentary_16x9.mp4'],
  '9:16': ['MP4 dọc', 'shorts_9x16.mp4'],
  srt: ['Phụ đề SRT', 'subtitles_en.srt'],
  thumbnail: ['Ảnh bìa', 'thumbnail.png'],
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
  const key = url || String(busy);
  if (player.dataset.view !== key) {
    player.dataset.view = key;
    player.innerHTML = url
      ? `<video controls playsinline preload="metadata" src="${escapeHtml(url)}" aria-label="Video đã xuất"></video>`
      : `<div class="video-empty">${icon('film')}<p>${busy ? 'Video sẽ xuất hiện khi sản xuất xong.' : 'Chọn khung hình xuất để xem video tại đây.'}</p></div>`;
  }
  const downloads = Object.entries(exportFiles).flatMap(([type, [label, filename]]) => {
    const path = mediaPath(outputs[type]);
    return path ? [`<a class="button button-small" href="${escapeHtml(path)}" download="${filename}">${label}</a>`] : [];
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

function shotDraftKey(projectId, shotId) {
  return `${projectId}/${shotId}`;
}

// Code-rendered scenes the studio can swap in place of a generated illustration.
const templateOptions = {
  none: 'Ảnh minh họa',
  control_room: 'Phòng điều hành',
  signal_network: 'Mạng liên kết',
  orbital_system: 'Hệ quỹ đạo',
  parallax_city_walk: 'Phố đêm 2D phân lớp',
  cretaceous_coast: 'Bờ biển 3D khủng long',
};

const templatePreviews = {
  control_room: {
    src: '/static/control_room-preview.jpg', alt: 'Người vận hành trước bảng điều khiển',
    caption: 'Hoạt hình 2D · Phòng điều hành',
  },
  signal_network: {
    src: '/static/signal_network-preview.jpg', alt: 'Các nút gửi tín hiệu qua mạng',
    caption: 'Hoạt hình 2D · Mạng liên kết',
  },
  orbital_system: {
    src: '/static/orbital_system-preview.jpg', alt: 'Các thiên thể chuyển động theo quỹ đạo',
    caption: 'Hoạt hình 2D · Hệ quỹ đạo',
  },
  parallax_city_walk: {
    src: '/static/parallax-city-walk-preview.jpg',
    alt: 'Người đi bộ trên vỉa hè thành phố về đêm với các lớp cảnh nền chuyển động',
    caption: 'Hoạt hình 2D · Phố đêm phân lớp',
  },
  cretaceous_coast: {
    src: '/static/cretaceous-coast-preview.jpg',
    alt: 'Hai khủng long chạy trên bờ biển trong cảnh 3D',
    caption: 'Hoạt hình 3D · Bờ biển kỷ Phấn Trắng',
  },
};

function describeBeats(beats) {
  const labels = { wide: 'toàn cảnh', medium: 'trung cảnh', close: 'cận cảnh', extreme_close: 'đặc tả' };
  return beats.map(beat => {
    const seconds = number.format(beat.at_sec);
    return `${seconds}s · ${beat.cut ? 'Cắt' : 'Chuyển dần'} sang ${labels[beat.framing] || labels.wide}`;
  }).join(' / ');
}

function renderShots(project) {
  const grid = el('shotsGrid');
  const active = grid.contains(document.activeElement) ? document.activeElement : null;
  const activeId = active?.id;
  const selection = active?.tagName === 'TEXTAREA' && [active.selectionStart, active.selectionEnd];
  const openDetails = new Set([...grid.querySelectorAll('.shot-card:has(details[open])')].map((card) => card.dataset.shot));
  grid.innerHTML = project.shots.map((shot) => {
    const id = escapeHtml(shot.shot_id);
    const motion = shot.shot_type === 'motion_graphic';
    const template = shot.scene_template || 'none';
    const templatePreview = templatePreviews[template];
    const beats = !motion && !templatePreview ? shot.beats || [] : [];
    const image = mediaPath(shot.image_url);
    const voice = mediaPath(shot.voice_url);
    const notes = new Set(shot.review_notes || []);
    if (shot.visual_warning && !templatePreview) notes.add(shot.visual_warning);
    const hero = !templatePreview && !motion && mediaPath(shot.hero_video_url);
    const locked = shot.review_status === 'locked';
    const approved = shot.review_status === 'approved';
    const draft = state.shotDrafts.get(shotDraftKey(project.id, shot.shot_id));
    return `
      <article class="panel shot-card" data-shot="${id}">
        <div class="shot-thumb">${templatePreview
          ? `<img src="${templatePreview.src}" width="640" height="360" loading="lazy" alt="${templatePreview.alt}">`
          : !motion && image
          ? `<img src="${escapeHtml(image)}" width="640" height="320" loading="lazy" alt="Minh họa cảnh ${id}">`
          : `<span>${motion ? 'Đồ họa chuyển động' : 'Chưa có ảnh minh họa'}</span>`}</div>
        <div class="shot-body">
          <div class="shot-heading"><h3>Cảnh ${id}</h3><span class="shot-meta">${number.format(shot.duration_sec || 0)} giây · ${reviewLabels[shot.review_status] || reviewLabels.draft}</span></div>
          ${templatePreview ? `<p class="shot-meta">${escapeHtml(templatePreview.caption)}</p>` : ''}
          ${template === 'signal_network' && shot.scene_content?.labels?.length
            ? `<p class="shot-meta">${escapeHtml(shot.scene_content.labels.join(' · '))}</p>` : ''}
          <label class="field" for="narration-${id}">Lời bình tiếng Anh
            <textarea id="narration-${id}" name="narration" rows="3" lang="en">${escapeHtml(draft ?? shot.narration_en)}</textarea>
          </label>
          <details ${openDetails.has(shot.shot_id) ? 'open' : ''}><summary>Lời bình, âm thanh${beats.length ? ` và ${beats.length} nhịp máy` : ''}</summary>
            ${beats.length ? `<p>${escapeHtml(describeBeats(beats))}</p>` : ''}
            <p>${escapeHtml(shot.narration_vi || 'Chưa có lời bình tiếng Việt.')}</p>
            ${shot.sfx_tags?.length ? `<p>${escapeHtml(shot.sfx_tags.join(', '))}</p>` : ''}
          </details>
          ${[...notes].map(note => `<p class="shot-warning">${escapeHtml(note)}</p>`).join('')}
          ${hero && shot.hero_enabled ? `<video controls muted playsinline preload="metadata" style="width:100%" src="${escapeHtml(hero)}"></video>` : ''}
          ${voice ? `<audio controls preload="none" src="${escapeHtml(voice)}" aria-label="Nghe lời bình cảnh ${id}"></audio>` : ''}
          ${motion ? '' : `<label class="field" for="template-${id}">Nguồn hình
            <select id="template-${id}" name="template" data-action="template" ${locked ? 'data-locked disabled' : ''}>
              ${['none', ...Object.keys(templatePreviews)].map((value) => `<option value="${value}" ${template === value ? 'selected' : ''}>${templateOptions[value]}</option>`).join('')}
            </select>
          </label>`}
          <div class="button-row">
            <button id="shot-save-${id}" type="button" class="button button-small button-soft" data-action="save">Lưu lời bình</button>
            ${locked ? '' : `<button id="shot-review-${id}" type="button" class="button button-small" data-action="review" aria-pressed="${approved}">${approved ? 'Bỏ duyệt' : 'Duyệt cảnh'}</button>`}
            <button id="shot-lock-${id}" type="button" class="button button-small" data-action="lock">${locked ? 'Mở khóa' : 'Khóa cảnh'}</button>
            ${!motion && !locked && !templatePreview ? `<button id="shot-visual-${id}" type="button" class="button button-small" data-action="visual">Tạo lại ảnh</button>` : ''}
            ${!locked && image && !motion && !templatePreview && (state.hasFal || hero) ?
              `<button type="button" class="button button-small" data-action="hero">${shot.hero_enabled ? 'Tắt clip điểm nhấn' : hero ? 'Dùng lại clip' : 'Tạo clip 5 giây · Có phí'}</button>` : ''}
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
  el('render16x9Btn').disabled = inactive || !state.project?.shots.length;
  el('render9x16Btn').disabled = el('render16x9Btn').disabled;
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
  void projectAction(async (project, projectId) => {
    const path = `${project}/shots/${encodeURIComponent(shotId)}`;
    const shot = state.project.shots.find((item) => item.shot_id === shotId);
    if (action === 'save') {
      const draftKey = shotDraftKey(projectId, shotId);
      const text = el(`narration-${shotId}`).value;
      await api(path, { method: 'PUT', body: { narration_en: text } });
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
          const labels = prompt('Nhập 2–6 nhãn ngắn từ lời bình, phân cách bằng dấu phẩy.', shot.scene_content?.labels?.join(', ') || '');
          if (labels === null) {
            button.value = previous;
            return '';
          }
          const items = labels.split(',').map(item => item.trim()).filter(Boolean);
          if (items.length < 2 || items.length > 6) throw Error('Cần từ hai đến sáu nhãn.');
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
      if (confirm_cost && !confirm('Gửi ảnh và mô tả cảnh này đến fal.ai để tạo clip Wan 5 giây? Dịch vụ sẽ tính phí theo tài khoản của bạn.')) return '';
      if (confirm_cost) toast('Đang tạo clip. Vui lòng đợi kết quả trước khi thử lại.');
      await api(`${path}/hero-video`, { method: 'POST', body: { enabled, confirm_cost } });
      return enabled ? 'Đã bật clip cho đầu cảnh. Xuất lại để cập nhật phim.' : 'Đã chuyển lại ảnh minh họa.';
    }
    if (action === 'audio' && state.shotDrafts.has(shotDraftKey(projectId, shotId))) {
      return 'Hãy lưu lời bình đã chỉnh sửa trước khi thu âm lại.';
    }
    await api(`${path}/regenerate?target=${action}`, { method: 'POST' });
    return action === 'audio' ? 'Đã thu âm lại lời bình.' : 'Đã tạo lại ảnh.';
  });
}

async function checkConnection() {
  try {
    const { llm, voices } = await api('/api/health');
    state.hasFal = Boolean(llm?.fal_configured);
    setText('sourceNotice', 'Chưa có khóa tạo ảnh. Studio sẽ dùng vector 2D cho toàn bộ cảnh minh họa mới.');
    el('sourceNotice').hidden = state.hasFal || Boolean(llm?.gemini_configured);
    if (state.project) renderProject(state.project);
    el('llmStatusPill').dataset.state = llm?.online ? 'online' : 'offline';
    setText('llmStatusText', llm?.online ? 'AI sẵn sàng' : llm?.configured ? 'AI chưa kết nối' : 'Chưa cấu hình AI');
    if (llm?.quota_check_url?.startsWith('https://')) el('quotaLink').href = llm.quota_check_url;
    if (voices?.length) {
      const select = el('voiceSelect');
      const value = select.value;
      select.replaceChildren(...voices.map((voice) => new Option(voice.label.split(' — ')[0], voice.id)));
      if (voices.some((voice) => voice.id === value)) select.value = value;
    }
  } catch {
    el('llmStatusPill').dataset.state = 'offline';
    setText('llmStatusText', 'Studio mất kết nối');
  }
}

async function openSettings() {
  const dialog = el('settingsModal');
  el('settingsFields').disabled = true;
  el('saveSettingsBtn').disabled = true;
  feedback('settingsStatus', 'Đang tải cài đặt…');
  dialog.showModal();
  try {
    const settings = await api('/api/settings');
    el('cfgBaseUrl').value = settings.NHUBCODE_BASE_URL || '';
    el('cfgModel').value = settings.NHUBCODE_MODEL || '';
    for (const [id, hasKey] of [['cfgGeminiKey', settings.has_gemini_key], ['cfgFalKey', settings.has_fal_key]]) {
      el(id).value = '';
      el(id).placeholder = hasKey ? 'Để trống để dùng khóa hiện tại' : 'Nhập khóa API';
    }
    el('settingsFields').disabled = false;
    el('saveSettingsBtn').disabled = false;
    feedback('settingsStatus', '');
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
    await api('/api/settings', { method: 'POST', body: {
      NHUBCODE_BASE_URL: el('cfgBaseUrl').value.trim(),
      NHUBCODE_MODEL: el('cfgModel').value.trim(),
      GEMINI_API_KEY: el('cfgGeminiKey').value.trim() || '***KEEP***',
      FAL_KEY: el('cfgFalKey').value.trim() || '***KEEP***',
    } });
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
  const form = el('productionForm');
  document.querySelector('.skip-link').addEventListener('click', (event) => {
    event.preventDefault();
    el('workspace').focus();
  });
  form.addEventListener('submit', startProduction);
  form.addEventListener('change', (event) => {
    if (event.target.name === 'inputMode') updateEditor();
    if (['referenceFile', 'referenceRights'].includes(event.target.name)) resetReference();
  });
  el('rawInput').addEventListener('input', () => {
    updateEditor();
    el('rawInput').removeAttribute('aria-invalid');
    feedback('productionError', '');
  });
  el('loadSampleBtn').addEventListener('click', loadSample);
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
  el('previewFormats').addEventListener('click', (event) => {
    const button = event.target.closest('[data-ratio]');
    if (button && state.project) {
      state.previewRatio = button.dataset.ratio;
      renderPlayer(state.project.outputs || {}, busyStatuses.has(state.project.status));
      el('previewFormats').querySelector('[aria-pressed="true"]')?.focus();
    }
  });
  for (const ratio of ['16:9', '9:16']) {
    el(`render${ratio.replace(':', 'x')}Btn`).addEventListener('click', () => projectAction(async (path) => {
      await api(`${path}/render`, { method: 'POST', body: { aspect_ratio: ratio } });
    }));
  }
  el('resumeProjectBtn').addEventListener('click', () => projectAction(async (path) => {
    await api(`${path}/resume`, { method: 'POST' });
  }));
  el('shotsGrid').addEventListener('input', (event) => {
    const shotId = event.target.closest('[data-shot]')?.dataset.shot;
    if (shotId && event.target.name === 'narration') {
      const key = shotDraftKey(state.projectId, shotId);
      const original = state.project.shots.find((shot) => shot.shot_id === shotId)?.narration_en;
      if (event.target.value === original) state.shotDrafts.delete(key);
      else state.shotDrafts.set(key, event.target.value);
    }
  });
  el('shotsGrid').addEventListener('change', (event) => {
    if (event.target.name === 'template') handleShot(event.target);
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
  void openRoute();
  void refreshProjects();
  void checkConnection();
}

init();
