const state = {
  inputMode: 'script',
  currentProjectId: null,
  currentProject: null,
  pollTimer: null,
  referenceBrief: '',
};

const el = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Lỗi kết nối máy chủ');
  }
  return res.json();
}

async function initStudio() {
  // Mode tabs
  document.querySelectorAll('.mode-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.mode-tab').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      state.inputMode = btn.dataset.mode;
      const ta = el('rawInput');
      if (state.inputMode === 'idea') {
        ta.rows = 5;
        ta.placeholder =
          'Ví dụ: Làm một tập phim tài liệu 2 phút kịch tính về sự biến mất bí ẩn của chuyến bay MH370 giữa Ấn Độ Dương theo phong cách hoạt hình 2D và bản đồ radar...';
      } else {
        ta.rows = 11;
        ta.placeholder =
          'Dán nguyên bảng kịch bản 6 cột của bạn vào đây (kể cả bị dính chữ khi copy) hoặc bấm nút Nạp Kịch Bản Mẫu...';
      }
    });
  });

  el('newProjectBtn').addEventListener('click', showCreateView);
  el('loadSampleBtn').addEventListener('click', loadSampleScript);
  el('analyzeReferenceBtn').addEventListener('click', analyzeReference);
  el('startProductionBtn').addEventListener('click', startProduction);
  el('render16x9Btn').addEventListener('click', () => triggerRender('16:9'));
  el('render9x16Btn').addEventListener('click', () => triggerRender('9:16'));
  el('resumeProjectBtn')?.addEventListener('click', resumeProject);

  el('copyYtBtn').addEventListener('click', () => {
    navigator.clipboard.writeText(el('ytSeoBox').innerText);
    el('copyYtBtn').innerText = '✅ Đã Copy!';
    setTimeout(() => (el('copyYtBtn').innerText = '📋 Copy YouTube'), 1500);
  });

  el('copySocialBtn').addEventListener('click', () => {
    navigator.clipboard.writeText(el('socialSeoBox').innerText);
    el('copySocialBtn').innerText = '✅ Đã Copy!';
    setTimeout(() => (el('copySocialBtn').innerText = '📋 Copy TikTok/FB'), 1500);
  });

  // Settings Modal
  el('openSettingsBtn').addEventListener('click', openSettings);
  el('closeSettingsBtn').addEventListener('click', () => el('settingsModal').classList.remove('open'));
  el('saveSettingsBtn').addEventListener('click', saveSettings);

  // Check health & voices
  try {
    const health = await api('/api/health');
    const llm = health.llm || {};
    if (llm.online) {
      el('llmStatusText').innerText = `${llm.model} • Sẵn sàng`;
    } else {
      el('llmStatusText').innerText = 'Kiểm tra kết nối LLM';
    }
    if (llm.quota_check_url) {
      el('quotaLink').href = llm.quota_check_url;
    }
    const voiceSelect = el('voiceSelect');
    voiceSelect.innerHTML = (health.voices || [])
      .map((v) => `<option value="${v.id}">${v.label}</option>`)
      .join('');
  } catch (e) {
    el('llmStatusText').innerText = 'Offline';
  }

  await refreshProjectList(true);
}

async function loadSampleScript() {
  const data = await api('/api/sample-script');
  document.querySelector('[data-mode="script"]').click();
  el('rawInput').value = data.content || '';
}

async function analyzeReference() {
  const file = el('referenceFile').files[0];
  if (!file) return alert('Hãy chọn bản video bạn có quyền sử dụng để phân tích.');
  if (!el('referenceRightsCheck').checked) return alert('Hãy xác nhận quyền sử dụng tệp tham chiếu.');
  const button = el('analyzeReferenceBtn');
  button.disabled = true;
  el('referenceStatus').innerText = 'Đang đọc nhịp cắt tại máy...';
  const form = new FormData();
  form.append('source_url', el('referenceUrl').value.trim());
  form.append('rights_confirmed', 'true');
  form.append('video_file', file);
  try {
    const res = await fetch('/api/reference-analysis', { method: 'POST', body: form });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Không thể phân tích video tham chiếu');
    state.referenceBrief = data.reference_brief || '';
    el('referenceBriefBox').innerText = state.referenceBrief;
    el('referenceBriefBox').classList.remove('hidden');
    el('referenceStatus').innerText = `Đã nhận ${data.scene_count} cảnh. Bản brief sẽ được dùng làm nhịp tham khảo cho video mới.`;
  } catch (err) {
    state.referenceBrief = '';
    el('referenceStatus').innerText = `Lỗi: ${err.message}`;
  } finally {
    button.disabled = false;
  }
}

function showCreateView() {
  stopPolling();
  state.currentProjectId = null;
  el('createView').classList.remove('hidden');
  el('projectView').classList.add('hidden');
  renderSidebarHighlight();
}

async function refreshProjectList(autoSelectLatest = false) {
  const projects = await api('/api/projects');
  el('projectCount').innerText = projects.length;
  const listEl = el('projectList');

  if (!projects.length) {
    listEl.innerHTML = `<p style="font-size:12.5px; color:var(--text-muted); padding:8px;">Chưa có dự án nào. Hãy nạp kịch bản mẫu để thử ngay!</p>`;
    return;
  }

  const statusLabels = {
    created: 'Khởi tạo',
    parsing: 'Đang đọc kịch bản...',
    ready_to_generate: 'Đã chia cảnh',
    generating_assets: 'Đang vẽ & thu âm...',
    assets_ready: 'Chờ render',
    rendering: 'Đang kết xuất MP4...',
    completed: '✅ Hoàn tất',
    needs_review: '⚠️ Cần kiểm tra',
    error: '⚠️ Lỗi',
  };

  listEl.innerHTML = projects
    .map(
      (p) => `
      <div class="project-item ${p.id === state.currentProjectId ? 'active' : ''}" onclick="openProject('${p.id}')">
        <div class="project-item-title">${escapeHtml(p.title)}</div>
        <div class="project-item-meta">
          <span>${p.aspect_ratio} • ${p.shots.length || 0} cảnh</span>
          <span>${statusLabels[p.status] || p.status}</span>
        </div>
      </div>
    `
    )
    .join('');

  if (autoSelectLatest && projects.length > 0 && !state.currentProjectId) {
    openProject(projects[0].id);
  }
}

function renderSidebarHighlight() {
  refreshProjectList(false);
}

async function startProduction() {
  const raw = el('rawInput').value.trim();
  if (!raw) {
    alert('Bạn hãy dán kịch bản hoặc bấm nút Nạp Kịch Bản Mẫu trước nhé!');
    return;
  }
  const btn = el('startProductionBtn');
  btn.disabled = true;
  btn.innerText = '⏳ Đang khởi tạo xưởng sản xuất...';
  try {
    const proj = await api('/api/projects', {
      method: 'POST',
      body: JSON.stringify({
        raw_input: raw,
        reference_brief: state.referenceBrief,
        input_mode: state.inputMode,
        aspect_ratio: el('aspectRatioSelect').value,
        voice_id: el('voiceSelect').value,
        visual_style: el('styleSelect').value,
        visual_provider: el('providerSelect').value,
        subtitles_enabled: el('subtitlesCheck').checked,
        auto_run_full_pipeline: true,
      }),
    });
    await openProject(proj.id);
    await refreshProjectList(false);
  } catch (err) {
    alert(err.message);
  } finally {
    btn.disabled = false;
    btn.innerText = '🚀 Bắt Đầu Sản Xuất Video Hoàn Chỉnh';
  }
}

async function openProject(projectId) {
  state.currentProjectId = projectId;
  el('createView').classList.add('hidden');
  el('projectView').classList.remove('hidden');
  await fetchAndRenderProject();
  await refreshProjectList(false);
}

function stopPolling() {
  if (state.pollTimer) {
    clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function fetchAndRenderProject() {
  if (!state.currentProjectId) return;
  const p = await api(`/api/projects/${state.currentProjectId}`);
  const prevStatus = state.currentProject ? state.currentProject.status : null;
  const prevShotsLen = state.currentProject ? state.currentProject.shots.length : -1;
  state.currentProject = p;

  // Progress Banner
  const isBusy = ['created', 'parsing', 'generating_assets', 'rendering'].includes(p.status);
  el('progressBox').classList.toggle('hidden', p.status === 'completed');
  el('progressPercentText').innerText = `${p.progress_percent || 0}%`;
  el('progressBarFill').style.width = `${p.progress_percent || 0}%`;
  el('progressMessageText').innerText = p.progress_message || '';
  el('progressStatusTitle').innerText = p.status === 'error' ? '⚠️ Xảy ra lỗi khi xử lý' :
    p.status === 'needs_review' ? '⚠️ Video cần kiểm tra' : '⚙️ Dây chuyền AI đang sản xuất tự động...';
  if (p.status === 'needs_review') {
    const failed = Object.entries(p.quality_checks || {}).filter(([key, value]) => key.endsWith('_ok') && !value).map(([key]) => key);
    if (failed.length) el('progressMessageText').innerText += ` Kiểm tra chưa đạt: ${failed.join(', ')}.`;
  }
  if (el('resumeProjectBtn')) {
    el('resumeProjectBtn').classList.toggle('hidden', !['error', 'ready_to_generate', 'assets_ready'].includes(p.status));
  }

  el('projTitle').innerText = p.title || 'Đang đặt tiêu đề...';
  el('projMeta').innerText = `${p.shots.length} phân cảnh • Thời lượng: ${(p.total_duration_sec || 0).toFixed(1)} giây • Khung gốc: ${p.aspect_ratio}`;

  // Video Player & Downloads
  const outputs = p.outputs || {};
  const activeVideoUrl = outputs['16:9'] || outputs['9:16'];
  const vc = el('videoContainer');
  if (activeVideoUrl && vc.dataset.loadedUrl !== activeVideoUrl) {
    vc.dataset.loadedUrl = activeVideoUrl;
    vc.innerHTML = `<video controls autoplay playsinline src="${activeVideoUrl}"></video>`;
  } else if (!activeVideoUrl) {
    vc.dataset.loadedUrl = '';
    vc.innerHTML = `<p style="color:var(--text-muted); font-size:14px; padding:28px; text-align:center;">
      ${isBusy ? '⏳ Đang tự động vẽ tranh, lồng tiếng, trộn SFX và kết xuất MP4...' : 'Bấm nút Kết xuất ở góc trên để tạo file MP4.'}
    </p>`;
  }

  const dlParts = [];
  if (outputs['16:9']) {
    dlParts.push(`<a class="btn btn-primary btn-sm" href="${outputs['16:9']}" download="documentary_16x9.mp4">⬇️ Tải MP4 Ngang (16:9 YouTube)</a>`);
  }
  if (outputs['9:16']) {
    dlParts.push(`<a class="btn btn-primary btn-sm" href="${outputs['9:16']}" download="shorts_9x16.mp4">⬇️ Tải MP4 Dọc (9:16 TikTok/Shorts)</a>`);
  }
  if (outputs['srt']) {
    dlParts.push(`<a class="btn btn-sm" href="${outputs['srt']}" download="subtitles_en.srt">📝 Tải Phụ Đề (.SRT)</a>`);
  }
  if (outputs['thumbnail']) {
    dlParts.push(`<a class="btn btn-sm" href="${outputs['thumbnail']}" download="thumbnail.png">🖼️ Tải Thumbnail</a>`);
  }
  el('downloadBar').innerHTML = dlParts.join('');

  // SEO Boxes
  const seo = p.seo || {};
  const chaptersTxt = (seo.chapters || []).join('\n');
  el('ytSeoBox').innerText = seo.youtube_title
    ? `TITLE:\n${seo.youtube_title}\n\nDESCRIPTION:\n${seo.youtube_description || ''}\n\nCHAPTERS:\n${chaptersTxt}`
    : 'Đang biên soạn SEO...';
  el('socialSeoBox').innerText = seo.tiktok_caption
    ? `TIKTOK / SHORTS:\n${seo.tiktok_caption}\n\nFACEBOOK REELS:\n${seo.facebook_caption || ''}\n\nHASHTAGS:\n${(seo.hashtags || []).join(' ')}`
    : 'Đang biên soạn Caption...';

  // Render Shot Cards whenever status changed or not actively typing
  const activeTag = document.activeElement ? document.activeElement.tagName : '';
  if (activeTag !== 'TEXTAREA' || prevStatus !== p.status || prevShotsLen !== p.shots.length) {
    renderShotCards(p);
  }

  if (isBusy) {
    if (!state.pollTimer) {
      state.pollTimer = setInterval(fetchAndRenderProject, 2500);
    }
  } else {
    stopPolling();
    refreshProjectList(false);
  }
}

function renderShotCards(p) {
  const grid = el('shotsGrid');
  if (!p.shots || !p.shots.length) {
    grid.innerHTML = `<p style="color:var(--text-muted); font-size:13.5px;">Đạo diễn AI đang chia phân cảnh...</p>`;
    return;
  }

  grid.innerHTML = p.shots
    .map((s) => {
      const isMG = s.shot_type === 'motion_graphic';
      let thumbHtml = '';
      if (isMG) {
        const bg = (s.motion_graphic && s.motion_graphic.bg_color) || '#081B29';
        const label =
          s.motion_graphic?.template === 'vintage_journal_quote'
            ? '📜 Đồ Họa Nhật Ký & Nét Gạch Bút Đỏ (Remotion Code)'
            : '📡 Đồ Họa Bản Đồ Hải Quân & Radar Quét (Remotion Code)';
        thumbHtml = `<div style="width:100%;height:100%;background:${bg};color:${bg === '#F2EAD3' ? '#1E1915' : '#7DD3FC'};display:flex;flex-direction:column;align-items:center;justify-content:center;padding:20px;text-align:center;font-weight:700;font-size:14px;">
          <div>${label}</div>
          <div style="font-size:12px;opacity:0.8;margin-top:6px;">Render trực tiếp chuẩn Pixel 1080p</div>
        </div>`;
      } else if (s.image_url) {
        thumbHtml = `<img src="${s.image_url}" alt="Shot ${s.shot_id}" />`;
      } else {
        thumbHtml = `<span style="color:var(--text-muted);font-size:13px;">🎨 Đang vẽ tranh hoạt hình 2D...</span>`;
      }

      return `
      <div class="shot-card">
        <div class="shot-thumb">
          ${thumbHtml}
          <span class="shot-badge">Cảnh ${escapeHtml(s.shot_id)} • ${(s.duration_sec || 0).toFixed(1)}s</span>
          <span class="shot-type-badge">${isMG ? 'Motion Graphic' : escapeHtml(s.camera_motion)} • ${escapeHtml(s.review_status || 'draft')}</span>
        </div>
        <div class="shot-body">
          <div>
            <label class="field-label">🇺🇸 Lời bình Tiếng Anh (Narration)</label>
            <textarea id="nar-en-${s.shot_id}" rows="3" style="font-size:13px;">${escapeHtml(s.narration_en)}</textarea>
          </div>
          <div style="font-size:12px; color:var(--text-muted);">
            <strong>🇻🇳 Nghĩa gốc:</strong> ${escapeHtml(s.narration_vi)}
          </div>
          ${s.visual_warning ? `<div style="font-size:12px;color:#fbbf24;">⚠️ ${escapeHtml(s.visual_warning)}</div>` : ''}
          ${
            s.voice_url
              ? `<audio controls preload="none" src="${s.voice_url}" style="width:100%; height:32px;"></audio>`
              : ''
          }
          <div class="tag-row">
            ${(s.sfx_tags || []).map((t) => `<span class="tag">🔊 ${escapeHtml(t)}</span>`).join('')}
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:auto; padding-top:6px;">
            <button class="btn btn-sm" onclick="saveShotText('${p.id}', '${s.shot_id}')">💾 Lưu lời</button>
            <button class="btn btn-sm" onclick="reviewShot('${p.id}', '${s.shot_id}', ${s.review_status !== 'approved' && s.review_status !== 'locked'})">${s.review_status === 'approved' || s.review_status === 'locked' ? '✅ Đã duyệt' : '☑️ Duyệt shot'}</button>
            <button class="btn btn-sm" onclick="lockShot('${p.id}', '${s.shot_id}', ${s.review_status !== 'locked'})">${s.review_status === 'locked' ? '🔓 Mở khóa' : '🔒 Khóa shot'}</button>
            ${
              !isMG && s.review_status !== 'locked'
                ? `<button class="btn btn-sm" onclick="regenShot('${p.id}', '${s.shot_id}', 'visual', this)">🎨 Vẽ lại ảnh</button>`
                : ''
            }
            <button class="btn btn-sm" onclick="regenShot('${p.id}', '${s.shot_id}', 'audio', this)">🎙️ Đọc lại giọng</button>
          </div>
        </div>
      </div>
      `;
    })
    .join('');
}

async function saveShotText(projectId, shotId) {
  const txt = document.getElementById(`nar-en-${shotId}`).value;
  await api(`/api/projects/${projectId}/shots/${shotId}`, {
    method: 'PUT',
    body: JSON.stringify({ narration_en: txt }),
  });
  alert(`Đã lưu lời bình cảnh ${shotId}! Hãy bấm "Đọc lại giọng" nếu bạn muốn thu âm lại câu mới.`);
}

async function regenShot(projectId, shotId, target, btnEl) {
  const oldTxt = btnEl.innerText;
  btnEl.disabled = true;
  btnEl.innerText = '⏳ Đang tạo lại...';
  try {
    await api(`/api/projects/${projectId}/shots/${shotId}/regenerate?target=${target}`, {
      method: 'POST',
    });
    await fetchAndRenderProject();
  } catch (err) {
    alert(err.message);
  } finally {
    btnEl.disabled = false;
    btnEl.innerText = oldTxt;
  }
}

async function triggerRender(ratio) {
  if (!state.currentProjectId) return;
  await api(`/api/projects/${state.currentProjectId}/render`, {
    method: 'POST',
    body: JSON.stringify({ aspect_ratio: ratio }),
  });
  await fetchAndRenderProject();
}

async function reviewShot(projectId, shotId, approved) {
  await api(`/api/projects/${projectId}/shots/${shotId}/review`, {
    method: 'POST',
    body: JSON.stringify({ approved }),
  });
  await fetchAndRenderProject();
}

async function lockShot(projectId, shotId, locked) {
  await api(`/api/projects/${projectId}/shots/${shotId}/review`, {
    method: 'POST',
    body: JSON.stringify({ locked }),
  });
  await fetchAndRenderProject();
}

async function resumeProject() {
  if (!state.currentProjectId) return;
  await api(`/api/projects/${state.currentProjectId}/resume`, { method: 'POST' });
  await fetchAndRenderProject();
}

async function openSettings() {
  const s = await api('/api/settings');
  el('cfgBaseUrl').value = s.NHUBCODE_BASE_URL || '';
  el('cfgModel').value = s.NHUBCODE_MODEL || '';
  el('cfgGeminiKey').value = '';
  el('cfgGeminiKey').placeholder = s.has_gemini_key ? 'Đã lưu key (nhập mới để ghi đè)' : 'Dán GEMINI_API_KEY (tùy chọn)...';
  el('cfgFalKey').value = '';
  el('cfgFalKey').placeholder = s.has_fal_key ? 'Đã lưu key (nhập mới để ghi đè)' : 'Dán FAL_KEY (tùy chọn)...';
  el('settingsModal').classList.add('open');
}

async function saveSettings() {
  const payload = {
    NHUBCODE_BASE_URL: el('cfgBaseUrl').value.trim(),
    NHUBCODE_MODEL: el('cfgModel').value.trim(),
    GEMINI_API_KEY: el('cfgGeminiKey').value.trim() || '***KEEP***',
    FAL_KEY: el('cfgFalKey').value.trim() || '***KEEP***',
  };
  await api('/api/settings', { method: 'POST', body: JSON.stringify(payload) });
  el('settingsModal').classList.remove('open');
  alert('Đã cập nhật cấu hình vào file .env thành công!');
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

window.openProject = openProject;
window.saveShotText = saveShotText;
window.regenShot = regenShot;
window.reviewShot = reviewShot;
window.lockShot = lockShot;

initStudio();
