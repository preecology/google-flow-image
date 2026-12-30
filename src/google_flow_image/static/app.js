const ASPECT_LABELS = {
  "16:9": "Màn hình",
  "9:16": "TikTok",
  "1:1": "Vuông",
  "3:4": "Poster",
  "4:3": "Slide",
};

const state = {
  mode: "guided", // guided | quick | batch
  meta: null,
  builder: null,
  category: "product",
  style: "realistic",
  lighting: "auto",
  camera: "auto",
  mood: "auto",
  activePresetId: null,
  aspect: "3:4",
  upscale: "2k",
  count: 1,
  model: "nano2",
  authStatus: null,
  demoMode: false,
  showLogs: false,
  welcomeDismissed: false,
  waitingForLogin: false,
  hideDoneJobs: false,
  jobs: [],
  gallery: [],
  activeModalRecord: null,
};

const els = {
  statusChip: document.getElementById("statusChip"),
  statusChipText: document.getElementById("statusChipText"),
  openFolderBtn: document.getElementById("openFolderBtn"),
  openSettingsBtn: document.getElementById("openSettingsBtn"),
  createForm: document.getElementById("createForm"),
  guidedSection: document.getElementById("guidedSection"),
  rawPromptSection: document.getElementById("rawPromptSection"),
  rawPromptLabel: document.getElementById("rawPromptLabel"),
  rawPromptInput: document.getElementById("rawPromptInput"),
  batchHint: document.getElementById("batchHint"),
  batchStyleRow: document.getElementById("batchStyleRow"),
  batchStyleSelect: document.getElementById("batchStyleSelect"),
  presetStrip: document.getElementById("presetStrip"),
  categoryGrid: document.getElementById("categoryGrid"),
  styleGrid: document.getElementById("styleGrid"),
  subjectInput: document.getElementById("subjectInput"),
  lightingSelect: document.getElementById("lightingSelect"),
  cameraSelect: document.getElementById("cameraSelect"),
  moodSelect: document.getElementById("moodSelect"),
  assembledPromptPreview: document.getElementById("assembledPromptPreview"),
  aspectGroup: document.getElementById("aspectGroup"),
  countGroup: document.getElementById("countGroup"),
  engineGroup: document.getElementById("engineGroup"),
  friendlyNotice: document.getElementById("friendlyNotice"),
  submitBtn: document.getElementById("submitBtn"),
  submitBtnText: document.getElementById("submitBtnText"),
  activityWrap: document.getElementById("activityWrap"),
  activityHeadline: document.getElementById("activityHeadline"),
  activityList: document.getElementById("activityList"),
  clearDoneJobsBtn: document.getElementById("clearDoneJobsBtn"),
  galleryCount: document.getElementById("galleryCount"),
  galleryGrid: document.getElementById("galleryGrid"),
  galleryEmpty: document.getElementById("galleryEmpty"),
  searchInput: document.getElementById("searchInput"),
  filterStyle: document.getElementById("filterStyle"),
  filterScale: document.getElementById("filterScale"),
  // Welcome modal
  welcomeModal: document.getElementById("welcomeModal"),
  welcomeDesc: document.getElementById("welcomeDesc"),
  welcomeWaiting: document.getElementById("welcomeWaiting"),
  welcomeLoginBtn: document.getElementById("welcomeLoginBtn"),
  welcomePreviewBtn: document.getElementById("welcomePreviewBtn"),
  // Settings modal
  settingsModal: document.getElementById("settingsModal"),
  settingsBackdrop: document.getElementById("settingsBackdrop"),
  closeSettingsBtn: document.getElementById("closeSettingsBtn"),
  settingsAuthTitle: document.getElementById("settingsAuthTitle"),
  settingsAuthSub: document.getElementById("settingsAuthSub"),
  settingsReloginBtn: document.getElementById("settingsReloginBtn"),
  settingsCheckBtn: document.getElementById("settingsCheckBtn"),
  keepOriginalSwitch: document.getElementById("keepOriginalSwitch"),
  ultraScaleSwitch: document.getElementById("ultraScaleSwitch"),
  ultraScaleSelectWrap: document.getElementById("ultraScaleSelectWrap"),
  ultraScaleSelect: document.getElementById("ultraScaleSelect"),
  demoModeSwitch: document.getElementById("demoModeSwitch"),
  showLogsSwitch: document.getElementById("showLogsSwitch"),
  profileInput: document.getElementById("profileInput"),
  projectIdInput: document.getElementById("projectIdInput"),
  retriesInput: document.getElementById("retriesInput"),
  visibilitySelect: document.getElementById("visibilitySelect"),
  // Lightbox
  lightbox: document.getElementById("lightbox"),
  lightboxBackdrop: document.getElementById("lightboxBackdrop"),
  closeLightboxBtn: document.getElementById("closeLightboxBtn"),
  modalImg: document.getElementById("modalImg"),
  modalBadges: document.getElementById("modalBadges"),
  modalIdeaTitle: document.getElementById("modalIdeaTitle"),
  modalQuickMeta: document.getElementById("modalQuickMeta"),
  modalDownloadBtn: document.getElementById("modalDownloadBtn"),
  modalRevealBtn: document.getElementById("modalRevealBtn"),
  modalRemixBtn: document.getElementById("modalRemixBtn"),
  modalUpscaleBtn: document.getElementById("modalUpscaleBtn"),
  modalFullPrompt: document.getElementById("modalFullPrompt"),
  modalDetails: document.getElementById("modalDetails"),
  modalCopyPromptBtn: document.getElementById("modalCopyPromptBtn"),
  modalDeleteBtn: document.getElementById("modalDeleteBtn"),
  toast: document.getElementById("toast"),
};

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => els.toast.classList.add("hidden"), 2800);
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatBytes(bytes) {
  if (!bytes) return "";
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Lỗi kết nối (${res.status})`);
  }
  return data;
}

function getFileManagerLabel() {
  return state.meta?.file_manager_label || "Finder";
}

function getDeviceLabel() {
  const fam = state.meta?.os_family;
  if (fam === "windows") return "máy Windows";
  if (fam === "macos") return "máy Mac";
  return "máy tính";
}

function applyPlatformLabels() {
  const fm = getFileManagerLabel();
  const isWin = state.meta?.os_family === "windows";
  const isMac = state.meta?.os_family === "macos";

  if (els.openFolderBtn) {
    els.openFolderBtn.textContent = `📁 Mở (${fm})`;
    els.openFolderBtn.title = `Mở thư mục lưu ảnh trong ${fm}`;
  }
  if (els.modalRevealBtn) {
    els.modalRevealBtn.textContent = `📂 Hiện trong ${fm}`;
    els.modalRevealBtn.title = `Hiện file ảnh trong ${fm}`;
  }
  const driveCustomIn = document.getElementById("driveCustomPathInput");
  if (driveCustomIn) {
    driveCustomIn.placeholder = isWin
      ? "VD: G:\\My Drive"
      : "VD: ~/Library/CloudStorage/GoogleDrive-ban@gmail.com/My Drive";
  }
  const driveMountLbl = document.getElementById("driveMountSelectLabel");
  if (driveMountLbl) {
    driveMountLbl.textContent = isWin
      ? "Chọn nhanh Drive trên Windows"
      : isMac
        ? "Chọn nhanh Drive trên máy Mac"
        : "Chọn nhanh Drive trên máy tính";
  }
}

function findCategory(id) {
  return state.builder?.categories?.find((c) => c.id === id) || null;
}

function findStyle(id) {
  return state.builder?.styles?.find((s) => s.id === id) || null;
}

function getEffectiveUpscale() {
  if (els.ultraScaleSwitch.checked) {
    return els.ultraScaleSelect.value || "2k";
  }
  return state.upscale;
}

function buildLocalPromptPreview() {
  const subject = els.subjectInput.value.trim();
  if (!subject) {
    els.assembledPromptPreview.textContent =
      "Nhập ý tưởng ở Bước 3 để xem câu lệnh chuẩn studio được tự động ghép.";
    return;
  }
  const cat = findCategory(state.category);
  const sty = findStyle(state.style);
  const lit = state.builder?.lighting?.find((m) => m.id === state.lighting);
  const cam = state.builder?.camera?.find((m) => m.id === state.camera);
  const md = state.builder?.mood?.find((m) => m.id === state.mood);

  const parts = [];
  parts.push(cat ? `${cat.prompt_prefix} ${subject}` : subject);
  if (sty?.prompt_clause) parts.push(sty.prompt_clause);
  if (cat?.composition_cue) parts.push(cat.composition_cue);
  if (lit?.prompt_clause) parts.push(lit.prompt_clause);
  if (cam?.prompt_clause) parts.push(cam.prompt_clause);
  if (md?.prompt_clause) parts.push(md.prompt_clause);
  parts.push("ultra high detail, clean composition, no watermarks");
  els.assembledPromptPreview.textContent = parts.join(", ");
}

function renderPresets() {
  if (!state.builder) return;
  els.presetStrip.innerHTML = state.builder.presets
    .map(
      (p) => `
      <button type="button" class="preset-card ${p.id === state.activePresetId ? "active" : ""}" data-preset="${p.id}">
        <div class="preset-top">
          <span>${p.icon}</span>
          <span>${escapeHtml(p.title)}</span>
        </div>
        <div class="preset-sub">${escapeHtml(p.subtitle)}</div>
      </button>`
    )
    .join("");

  els.presetStrip.querySelectorAll(".preset-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = state.builder.presets.find((p) => p.id === btn.dataset.preset);
      if (!preset) return;
      state.activePresetId = preset.id;
      state.category = preset.category;
      state.style = preset.style;
      state.lighting = preset.lighting;
      state.camera = preset.camera;
      state.mood = preset.mood;
      state.aspect = preset.aspect;
      els.subjectInput.value = preset.subject;
      els.lightingSelect.value = preset.lighting;
      els.cameraSelect.value = preset.camera;
      els.moodSelect.value = preset.mood;
      renderBuilderControls();
      showToast(`Đã áp dụng mẫu "${preset.title}"`);
    });
  });
}

function renderCategories() {
  if (!state.builder) return;
  els.categoryGrid.innerHTML = state.builder.categories
    .map(
      (c) => `
      <button type="button" class="cat-card ${c.id === state.category ? "selected" : ""}" data-cat="${c.id}" title="${escapeHtml(c.description)}">
        <span class="cat-icon">${c.icon}</span>
        <span class="cat-label">${escapeHtml(c.label)}</span>
      </button>`
    )
    .join("");

  const activeCat = findCategory(state.category);
  if (activeCat?.placeholder) {
    els.subjectInput.placeholder = activeCat.placeholder;
  }

  els.categoryGrid.querySelectorAll(".cat-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.category = btn.dataset.cat;
      state.activePresetId = null;
      const cat = findCategory(state.category);
      if (cat?.suggested_aspect) {
        state.aspect = cat.suggested_aspect;
      }
      renderBuilderControls();
    });
  });
}

function renderStyles() {
  if (!state.builder) return;
  els.styleGrid.innerHTML = state.builder.styles
    .map(
      (s) => `
      <button type="button" class="style-chip ${s.id === state.style ? "selected" : ""}" data-style="${s.id}">
        <span class="style-icon">${s.icon}</span>
        <div>
          <div class="style-name">${escapeHtml(s.label)}</div>
          <div class="style-tag">${escapeHtml(s.tagline)}</div>
        </div>
      </button>`
    )
    .join("");

  els.styleGrid.querySelectorAll(".style-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.style = btn.dataset.style;
      state.activePresetId = null;
      renderBuilderControls();
    });
  });
}

function renderAspects() {
  if (!state.meta) return;
  els.aspectGroup.innerHTML = state.meta.aspect_ratios
    .map(
      (ratio) => `
      <button type="button" class="aspect-card ${ratio === state.aspect ? "selected" : ""}" data-aspect="${ratio}">
        <strong>${ratio}</strong>
        <span>${ASPECT_LABELS[ratio] || ""}</span>
      </button>`
    )
    .join("");

  els.aspectGroup.querySelectorAll(".aspect-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.aspect = btn.dataset.aspect;
      renderAspects();
      updateFriendlyNotice();
    });
  });
}

function updateFriendlyNotice() {
  if (!state.meta) return;
  const spec = state.meta.models.find((m) => m.id === state.model);
  if (!spec) return;
  const needNote = !spec.headless_aspects.includes(state.aspect) || state.count > spec.headless_max_count;
  if (needNote) {
    els.friendlyNotice.textContent =
      "Mẹo nhỏ: Chế độ 'Chi tiết cao' hoạt động mượt nhất với khung dọc 9:16 (1 ảnh). Với các khung hình khác, chế độ 'Đa năng' sẽ ổn định nhất.";
    els.friendlyNotice.classList.remove("hidden");
  } else {
    els.friendlyNotice.classList.add("hidden");
  }
}

function updateSubmitCTA() {
  const up = getEffectiveUpscale();
  const resText = up === "none" ? "" : ` ${up.toUpperCase()}`;
  const demoSuffix = state.demoMode ? " (Xem thử)" : "";
  if (state.mode === "batch") {
    els.submitBtnText.textContent = `Tạo hàng loạt${resText}${demoSuffix}`;
  } else {
    els.submitBtnText.textContent = `Tạo ảnh${resText} ngay${demoSuffix}`;
  }
}

function renderBuilderControls() {
  renderPresets();
  renderCategories();
  renderStyles();
  renderAspects();
  buildLocalPromptPreview();
  updateFriendlyNotice();
  updateSubmitCTA();
}

function populateModifierSelects() {
  if (!state.builder) return;
  const fill = (selectEl, items, currentVal) => {
    selectEl.innerHTML = items
      .map((item) => `<option value="${item.id}">${escapeHtml(item.label)}</option>`)
      .join("");
    selectEl.value = currentVal;
  };
  fill(els.lightingSelect, state.builder.lighting, state.lighting);
  fill(els.cameraSelect, state.builder.camera, state.camera);
  fill(els.moodSelect, state.builder.mood, state.mood);

  // Filter style dropdown + batch style dropdown
  const styleOpts = state.builder.styles
    .map((s) => `<option value="${s.id}">${s.icon} ${escapeHtml(s.label)}</option>`)
    .join("");
  els.filterStyle.innerHTML = `<option value="all">Mọi phong cách</option>${styleOpts}`;
  els.batchStyleSelect.innerHTML = `<option value="">Không áp dụng (giữ nguyên câu lệnh)</option>${styleOpts}`;
}

function updateAuthUI() {
  const st = state.authStatus;
  els.statusChip.classList.remove("status-ok", "status-warn", "status-demo", "status-loading");

  if (state.demoMode) {
    els.statusChip.classList.add("status-demo");
    els.statusChipText.textContent = "Chế độ xem thử";
    els.settingsAuthTitle.textContent = "Đang dùng chế độ xem thử offline";
    els.settingsAuthSub.textContent = "Tắt chế độ xem thử bên dưới để tạo ảnh thật bằng tài khoản Google.";
    els.welcomeModal.classList.add("hidden");
    updateSubmitCTA();
    return;
  }

  if (!st) {
    els.statusChip.classList.add("status-loading");
    els.statusChipText.textContent = "Đang kiểm tra...";
    return;
  }

  if (st.authenticated) {
    els.statusChip.classList.add("status-ok");
    els.statusChipText.textContent = "Đã kết nối";
    els.settingsAuthTitle.textContent = "Đã kết nối tài khoản Google";
    els.settingsAuthSub.textContent = `Hồ sơ: ${st.profile || "Mặc định"} · Sẵn sàng tạo ảnh 2K miễn phí.`;
    if (state.waitingForLogin) {
      state.waitingForLogin = false;
      showToast("Đã kết nối tài khoản Google thành công!");
    }
    els.welcomeModal.classList.add("hidden");
  } else {
    els.statusChip.classList.add("status-warn");
    els.statusChipText.textContent = "Kết nối Google";
    els.settingsAuthTitle.textContent = st.gflow_installed ? "Chưa đăng nhập Google" : "Chưa hoàn tất cài đặt kết nối";
    els.settingsAuthSub.textContent = st.gflow_installed
      ? "Bấm 'Đăng nhập lại' để kết nối tài khoản Google (chỉ cần 1 lần)."
      : state.meta?.os_family === "windows"
        ? "Chạy bộ cài Windows để cài đặt tự động bộ kết nối Google Flow."
        : "Chạy bộ cài macOS để cài đặt tự động bộ kết nối Google Flow.";

    if (!state.welcomeDismissed) {
      els.welcomeDesc.textContent = st.gflow_installed
        ? `Kết nối tài khoản Google một lần duy nhất để tạo ảnh 2K sắc nét hoàn toàn miễn phí ngay trên ${getDeviceLabel()} của bạn.`
        : "Ứng dụng chưa thấy bộ kết nối Google trên máy này. Bạn có thể bật chế độ xem thử giao diện trước.";
      els.welcomeLoginBtn.classList.toggle("hidden", !st.gflow_installed);
      els.welcomeModal.classList.remove("hidden");
    }
  }
  updateSubmitCTA();
}

async function refreshAuthStatus({ silent = false } = {}) {
  try {
    const profile = els.profileInput.value.trim();
    const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
    state.authStatus = await apiFetch(`/api/status${qs}`);
  } catch (err) {
    state.authStatus = { gflow_installed: false, authenticated: false, message: err.message };
  }
  updateAuthUI();
  if (!silent && state.authStatus?.authenticated) {
    showToast("Tài khoản Google đã sẵn sàng.");
  }
}

async function launchGoogleLogin() {
  els.welcomeLoginBtn.disabled = true;
  els.settingsReloginBtn.disabled = true;
  try {
    const profile = els.profileInput.value.trim();
    const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
    const res = await apiFetch(`/api/auth/login${qs}`, { method: "POST" });
    state.waitingForLogin = true;
    els.welcomeWaiting.classList.remove("hidden");
    const doneBtn = document.getElementById("welcomeDoneLoginBtn");
    if (doneBtn) doneBtn.classList.remove("hidden");
    showToast(res.message || "Đã mở cửa sổ đăng nhập Google gọn (Popup)!");
  } catch (err) {
    showToast(err.message);
  } finally {
    els.welcomeLoginBtn.disabled = false;
    els.settingsReloginBtn.disabled = false;
  }
}

async function completeGoogleLogin() {
  const doneBtn = document.getElementById("welcomeDoneLoginBtn");
  if (doneBtn) doneBtn.disabled = true;
  try {
    const profile = els.profileInput.value.trim();
    const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
    const st = await apiFetch(`/api/auth/login/complete${qs}`, { method: "POST" });
    state.authStatus = st;
    updateAuthUI();
    if (!st.authenticated) {
      showToast("Chưa thấy phiên Flow hoàn tất. Hãy đảm bảo đã đăng nhập vào tới màn hình chính của Flow rồi thử lại!");
    }
  } catch (err) {
    showToast(err.message);
  } finally {
    if (doneBtn) doneBtn.disabled = false;
  }
}

function renderActivity() {
  const visibleJobs = state.jobs.filter((j) => {
    if (j.status === "cancelled") return false;
    if (state.hideDoneJobs && j.status === "done") return false;
    return true;
  });

  if (!visibleJobs.length) {
    els.activityWrap.classList.add("hidden");
    return;
  }

  const running = visibleJobs.filter((j) => j.status === "running" || j.status === "queued");
  const hasDone = visibleJobs.some((j) => j.status === "done");

  els.activityWrap.classList.remove("hidden");
  els.clearDoneJobsBtn.classList.toggle("hidden", !hasDone);
  els.activityHeadline.textContent = running.length
    ? `Đang xử lý ${running.length} bức ảnh...`
    : "Hoạt động gần đây";

  const statusTextMap = {
    queued: "Đang chờ",
    running: "Đang tạo",
    done: "Xong",
    error: "Có lỗi",
  };

  els.activityList.innerHTML = visibleJobs
    .slice(0, 5)
    .map((job) => {
      const title = job.display_title || job.prompt;
      const errHtml = job.error
        ? `<div class="act-error">${escapeHtml(job.hint || job.error)}</div>`
        : "";
      const logsHtml =
        state.showLogs && job.logs?.length
          ? `<pre class="act-logs">${escapeHtml(job.logs.slice(-5).join("\n"))}</pre>`
          : "";
      const cancelBtn =
        job.status === "queued"
          ? `<button type="button" class="text-btn danger-link" data-cancel-job="${job.id}" style="margin:4px 0 0;padding:0;">Hủy</button>`
          : "";
      return `
        <div class="act-item">
          <div class="act-row">
            <span class="act-name" title="${escapeHtml(title)}">${escapeHtml(title)}</span>
            <span class="act-pill act-pill-${job.status}">${statusTextMap[job.status] || job.status}</span>
          </div>
          <div class="act-stage">${escapeHtml(job.stage)}</div>
          <div class="progress-track">
            <div class="progress-bar" style="width:${job.progress || 0}%"></div>
          </div>
          ${errHtml}
          ${logsHtml}
          ${cancelBtn}
        </div>
      `;
    })
    .join("");

  els.activityList.querySelectorAll("[data-cancel-job]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiFetch(`/api/jobs/${btn.dataset.cancelJob}/cancel`, { method: "POST" });
        await refreshJobs();
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

async function refreshJobs() {
  const prevDoneIds = new Set(state.jobs.filter((j) => j.status === "done").map((j) => j.id));
  const data = await apiFetch("/api/jobs?limit=15");
  state.jobs = data.jobs || [];

  const newlyFinished = state.jobs.some((j) => j.status === "done" && !prevDoneIds.has(j.id));
  if (newlyFinished) {
    state.hideDoneJobs = false;
    await refreshGallery();
  }
  renderActivity();
  if (window.FlowAgency?.onJobsTick) {
    window.FlowAgency.onJobsTick(state.jobs);
  }
  if (_pollTimer === null && !document.hidden && hasActivePollingWork()) {
    scheduleNextPoll(1500);
  }
}

function renderGallery() {
  els.galleryCount.textContent = `${state.gallery.length}`;
  if (!state.gallery.length) {
    els.galleryGrid.innerHTML = "";
    els.galleryEmpty.classList.remove("hidden");
    return;
  }
  els.galleryEmpty.classList.add("hidden");

  els.galleryGrid.innerHTML = state.gallery
    .map((img) => {
      const isHiRes = ["2k", "4k", "8k"].includes(img.scale);
      const sty = findStyle(img.style);
      const displayTitle = img.subject || img.prompt;
      return `
        <article class="img-card">
          <div class="img-thumb-wrap" data-open="${img.id}">
            <img src="${img.url}" alt="${escapeHtml(displayTitle)}" loading="lazy" />
            <div class="thumb-badges">
              <span class="badge ${isHiRes ? "badge-2k" : ""}">${isHiRes ? img.scale.toUpperCase() : "Tiêu chuẩn"}</span>
              ${sty ? `<span class="badge">${sty.icon} ${escapeHtml(sty.label)}</span>` : ""}
            </div>
            <div class="thumb-hover-actions">
              <button type="button" class="mini-icon-pill" data-split-layers="${img.id}">🧱 Tách Layer</button>
              <a class="mini-icon-pill" href="${img.url}" download onclick="event.stopPropagation()">⬇ Lưu</a>
              <button type="button" class="mini-icon-pill" data-reveal="${img.id}" title="Mở trong ${escapeHtml(getFileManagerLabel())}">📂 ${escapeHtml(getFileManagerLabel())}</button>
            </div>
          </div>
          <div class="img-body">
            <p class="img-title" title="${escapeHtml(displayTitle)}">${escapeHtml(displayTitle)}</p>
            <div class="img-meta">
              <span>${img.width}×${img.height} · ${img.aspect}</span>
              <span>${formatBytes(img.file_bytes)}</span>
            </div>
          </div>
        </article>
      `;
    })
    .join("");

  els.galleryGrid.querySelectorAll("[data-open]").forEach((el) => {
    el.addEventListener("click", () => {
      const rec = state.gallery.find((g) => g.id === el.dataset.open);
      if (rec) openLightbox(rec);
    });
  });

  els.galleryGrid.querySelectorAll("[data-split-layers]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      if (window.FlowAgency?.openLayerDecomposeForRecord) {
        window.FlowAgency.openLayerDecomposeForRecord(btn.dataset.splitLayers, { autoStart: false });
      }
    });
  });

  els.galleryGrid.querySelectorAll("[data-reveal]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        await apiFetch(`/api/gallery/${btn.dataset.reveal}/reveal`, { method: "POST" });
        showToast(`Đã mở file ảnh trong ${getFileManagerLabel()}.`);
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

async function refreshGallery() {
  const params = new URLSearchParams();
  if (els.searchInput.value.trim()) params.set("q", els.searchInput.value.trim());
  if (els.filterStyle.value !== "all") params.set("style", els.filterStyle.value);
  if (els.filterScale.value !== "all") params.set("scale", els.filterScale.value);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const data = await apiFetch(`/api/gallery${qs}`);
  state.gallery = data.images || [];
  renderGallery();
  if (window.FlowAgency?.onGalleryUpdated) {
    window.FlowAgency.onGalleryUpdated();
  }
}

function openLightbox(rec) {
  state.activeModalRecord = rec;
  els.modalImg.src = rec.url;
  els.modalIdeaTitle.textContent = rec.subject || rec.prompt;
  els.modalQuickMeta.textContent = `${rec.width} × ${rec.height} px · ${formatBytes(rec.file_bytes)} · Tỷ lệ ${rec.aspect}`;
  els.modalDownloadBtn.href = rec.url;
  els.modalDownloadBtn.download = rec.file_path.split("/").pop();

  const isHiRes = ["2k", "4k", "8k"].includes(rec.scale);
  const cat = findCategory(rec.category);
  const sty = findStyle(rec.style);
  els.modalBadges.innerHTML = `
    <span class="badge ${isHiRes ? "badge-2k" : ""}">${isHiRes ? `Siêu nét ${rec.scale.toUpperCase()}` : "Tiêu chuẩn"}</span>
    ${cat ? `<span class="badge">${cat.icon} ${escapeHtml(cat.label)}</span>` : ""}
    ${sty ? `<span class="badge">${sty.icon} ${escapeHtml(sty.label)}</span>` : ""}
  `;

  els.modalFullPrompt.textContent = rec.prompt;
  els.modalDetails.innerHTML = `
    <dt>Tệp tin</dt><dd>${escapeHtml(rec.file_path)}</dd>
    <dt>Media ID</dt><dd>${escapeHtml(rec.media_id)}</dd>
    <dt>Seed</dt><dd>${rec.seed ?? "—"}</dd>
    <dt>Thời gian</dt><dd>${escapeHtml(rec.created_at)}</dd>
  `;

  els.modalUpscaleBtn.classList.toggle("hidden", isHiRes);
  els.lightbox.classList.remove("hidden");
}

function closeLightbox() {
  els.lightbox.classList.add("hidden");
  state.activeModalRecord = null;
}

function setMode(mode) {
  state.mode = mode;
  document.querySelectorAll(".seg-tab").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
  els.guidedSection.classList.toggle("hidden", mode !== "guided");
  els.rawPromptSection.classList.toggle("hidden", mode === "guided");
  els.batchHint.classList.toggle("hidden", mode !== "batch");
  els.batchStyleRow.classList.toggle("hidden", mode !== "batch");
  els.rawPromptLabel.textContent =
    mode === "batch" ? "Danh sách ý tưởng (mỗi dòng 1 ảnh)" : "Mô tả chi tiết ảnh muốn tạo";
  els.rawPromptInput.rows = mode === "batch" ? 7 : 5;
  updateSubmitCTA();
}

async function handleGenerateSubmit(e) {
  if (e) e.preventDefault();

  const upscale = getEffectiveUpscale();
  const basePayload = {
    model: state.model,
    aspect: state.aspect,
    count: state.count,
    upscale,
    keep_original: els.keepOriginalSwitch.checked,
    brand_kit_id: window.FlowAgency?.getSelectedStudioBrandId?.() || null,
    reference_asset_ids: window.FlowAgency?.getSelectedStudioRefIds?.() || [],
    project_id: els.projectIdInput.value.trim() || null,
    profile: els.profileInput.value.trim() || null,
    visibility: els.visibilitySelect.value,
    max_retries: Number(els.retriesInput.value || 2),
    demo: state.demoMode,
  };

  if (state.mode === "guided") {
    const subject = els.subjectInput.value.trim();
    if (!subject) {
      showToast("Hãy nhập ngắn gọn ý tưởng ở Bước 3 hoặc chọn một Mẫu đẹp nhé!");
      els.subjectInput.focus();
      return;
    }
    Object.assign(basePayload, {
      subject,
      category: state.category,
      style: state.style,
      lighting: state.lighting,
      camera: state.camera,
      mood: state.mood,
    });
  } else if (state.mode === "batch") {
    const lines = els.rawPromptInput.value
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter((l) => l && !l.startsWith("#"));
    if (!lines.length) {
      showToast("Hãy nhập ít nhất 1 dòng ý tưởng để chạy hàng loạt.");
      els.rawPromptInput.focus();
      return;
    }
    basePayload.prompts = lines;
    if (els.batchStyleSelect.value) {
      basePayload.style = els.batchStyleSelect.value;
    }
  } else {
    const raw = els.rawPromptInput.value.trim();
    if (!raw) {
      showToast("Hãy nhập mô tả ảnh muốn tạo.");
      els.rawPromptInput.focus();
      return;
    }
    basePayload.prompt = raw;
  }

  els.submitBtn.disabled = true;
  try {
    state.hideDoneJobs = false;
    await apiFetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(basePayload),
    });
    showToast("Đang vẽ ảnh của bạn...");
    await refreshJobs();
  } catch (err) {
    showToast(err.message);
  } finally {
    els.submitBtn.disabled = false;
  }
}

function wireEvents() {
  document.querySelectorAll(".seg-tab").forEach((btn) => {
    btn.addEventListener("click", () => setMode(btn.dataset.mode));
  });

  els.subjectInput.addEventListener("input", buildLocalPromptPreview);
  els.lightingSelect.addEventListener("change", () => {
    state.lighting = els.lightingSelect.value;
    buildLocalPromptPreview();
  });
  els.cameraSelect.addEventListener("change", () => {
    state.camera = els.cameraSelect.value;
    buildLocalPromptPreview();
  });
  els.moodSelect.addEventListener("change", () => {
    state.mood = els.moodSelect.value;
    buildLocalPromptPreview();
  });

  // Cmd+Enter / Ctrl+Enter shortcut to generate immediately
  [els.subjectInput, els.rawPromptInput].forEach((ta) => {
    ta.addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
        e.preventDefault();
        handleGenerateSubmit();
      }
    });
  });

  // Quality segmented switch
  document.querySelectorAll(".q-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.upscale = btn.dataset.upscale;
      els.ultraScaleSwitch.checked = false;
      els.ultraScaleSelectWrap.classList.add("hidden");
      document.querySelectorAll(".q-btn").forEach((b) => b.classList.toggle("active", b === btn));
      updateSubmitCTA();
    });
  });

  // Count pills
  els.countGroup.querySelectorAll(".count-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.count = Number(btn.dataset.count);
      els.countGroup.querySelectorAll(".count-pill").forEach((b) => b.classList.toggle("active", b === btn));
      updateFriendlyNotice();
    });
  });

  // Engine pills
  els.engineGroup.querySelectorAll(".engine-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.model = btn.dataset.model;
      els.engineGroup.querySelectorAll(".engine-pill").forEach((b) => b.classList.toggle("active", b === btn));
      updateFriendlyNotice();
    });
  });

  els.createForm.addEventListener("submit", handleGenerateSubmit);

  // Topbar actions
  els.statusChip.addEventListener("click", () => {
    if (!state.demoMode && !state.authStatus?.authenticated) {
      state.welcomeDismissed = false;
      els.welcomeModal.classList.remove("hidden");
    } else {
      els.settingsModal.classList.remove("hidden");
    }
  });

  els.openFolderBtn.addEventListener("click", async () => {
    try {
      await apiFetch("/api/system/open-folder", { method: "POST" });
      showToast(`Đã mở thư mục lưu ảnh trong ${getFileManagerLabel()}.`);
    } catch (err) {
      showToast(err.message);
    }
  });

  els.openSettingsBtn.addEventListener("click", () => els.settingsModal.classList.remove("hidden"));
  els.closeSettingsBtn.addEventListener("click", () => els.settingsModal.classList.add("hidden"));
  els.settingsBackdrop.addEventListener("click", () => els.settingsModal.classList.add("hidden"));

  // Welcome modal actions
  els.welcomeLoginBtn.addEventListener("click", launchGoogleLogin);
  const doneLoginBtn = document.getElementById("welcomeDoneLoginBtn");
  if (doneLoginBtn) doneLoginBtn.addEventListener("click", completeGoogleLogin);
  els.welcomePreviewBtn.addEventListener("click", () => {
    state.demoMode = true;
    state.welcomeDismissed = true;
    els.demoModeSwitch.checked = true;
    updateAuthUI();
    showToast("Đã bật chế độ xem thử — chọn 1 mẫu bên trái và bấm Tạo ảnh 2K ngay!");
  });

  // Settings switches
  els.demoModeSwitch.addEventListener("change", () => {
    state.demoMode = els.demoModeSwitch.checked;
    if (state.demoMode) state.welcomeDismissed = true;
    updateAuthUI();
  });

  els.showLogsSwitch.addEventListener("change", () => {
    state.showLogs = els.showLogsSwitch.checked;
    renderActivity();
  });

  els.ultraScaleSwitch.addEventListener("change", () => {
    els.ultraScaleSelectWrap.classList.toggle("hidden", !els.ultraScaleSwitch.checked);
    updateSubmitCTA();
  });
  els.ultraScaleSelect.addEventListener("change", updateSubmitCTA);

  els.settingsReloginBtn.addEventListener("click", launchGoogleLogin);
  els.settingsCheckBtn.addEventListener("click", () => refreshAuthStatus({ silent: false }));

  els.clearDoneJobsBtn.addEventListener("click", () => {
    state.hideDoneJobs = true;
    renderActivity();
  });

  // Gallery filters
  let searchDebounce = null;
  els.searchInput.addEventListener("input", () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(refreshGallery, 200);
  });
  els.filterStyle.addEventListener("change", refreshGallery);
  els.filterScale.addEventListener("change", refreshGallery);

  // Lightbox actions
  els.closeLightboxBtn.addEventListener("click", closeLightbox);
  els.lightboxBackdrop.addEventListener("click", closeLightbox);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeLightbox();
      els.settingsModal.classList.add("hidden");
    }
  });

  els.modalRevealBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    try {
      await apiFetch(`/api/gallery/${state.activeModalRecord.id}/reveal`, { method: "POST" });
      showToast(`Đã mở file ảnh trong ${getFileManagerLabel()}.`);
    } catch (err) {
      showToast(err.message);
    }
  });

  els.modalRemixBtn.addEventListener("click", () => {
    const rec = state.activeModalRecord;
    if (!rec) return;
    if (rec.category && findCategory(rec.category)) state.category = rec.category;
    if (rec.style && findStyle(rec.style)) state.style = rec.style;
    if (rec.aspect) state.aspect = rec.aspect;
    setMode("guided");
    els.subjectInput.value = rec.subject || rec.prompt;
    renderBuilderControls();
    closeLightbox();
    els.subjectInput.focus();
    showToast("Đã nạp lại phong cách & ý tưởng vào Trợ lý tạo ảnh.");
  });

  els.modalUpscaleBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    try {
      state.hideDoneJobs = false;
      await apiFetch(`/api/gallery/${state.activeModalRecord.id}/upscale`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scale: "2k",
          profile: els.profileInput.value.trim() || null,
          visibility: els.visibilitySelect.value,
        }),
      });
      closeLightbox();
      showToast("Đang nâng nét ảnh lên 2K miễn phí...");
      await refreshJobs();
    } catch (err) {
      showToast(err.message);
    }
  });

  els.modalCopyPromptBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    await navigator.clipboard.writeText(state.activeModalRecord.prompt);
    showToast("Đã sao chép câu lệnh.");
  });

  const modalDriveBtn = document.getElementById("modalDriveSyncBtn");
  if (modalDriveBtn) {
    modalDriveBtn.addEventListener("click", async () => {
      if (!state.activeModalRecord) return;
      modalDriveBtn.disabled = true;
      try {
        const res = await apiFetch(`/api/drive/sync/image/${state.activeModalRecord.id}`, { method: "POST" });
        showToast(`☁️ Đã lưu ảnh vào Google Drive: ${res.synced?.destination || "My Drive"}`);
        if (window.FlowAgency?.refreshDriveStatus) await window.FlowAgency.refreshDriveStatus();
      } catch (err) {
        showToast(err.message);
      } finally {
        modalDriveBtn.disabled = false;
      }
    });
  }

  const splitBtn = document.getElementById("modalSplitLayersBtn");
  if (splitBtn) {
    splitBtn.addEventListener("click", async () => {
      if (!state.activeModalRecord) return;
      const recId = state.activeModalRecord.id;
      closeLightbox();
      if (window.FlowAgency?.triggerDecomposeFromGallery) {
        await window.FlowAgency.triggerDecomposeFromGallery(recId);
      }
    });
  }

  els.modalDeleteBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    try {
      await apiFetch(`/api/gallery/${state.activeModalRecord.id}`, { method: "DELETE" });
      closeLightbox();
      showToast("Đã xóa ảnh khỏi thư viện.");
      await refreshGallery();
    } catch (err) {
      showToast(err.message);
    }
  });
}

function openDriveSettings() {
  els.settingsModal.classList.remove("hidden");
  const sec = document.getElementById("driveSettingsSection");
  if (sec) sec.scrollIntoView({ behavior: "smooth", block: "start" });
  if (window.FlowAgency?.refreshDriveStatus) {
    window.FlowAgency.refreshDriveStatus();
  }
}

function applyBrandTemplateInStudio(tpl, kitId) {
  if (tpl.category && findCategory(tpl.category)) state.category = tpl.category;
  if (tpl.style && findStyle(tpl.style)) state.style = tpl.style;
  if (tpl.aspect) state.aspect = tpl.aspect;
  if (tpl.lighting) {
    state.lighting = tpl.lighting;
    if (els.lightingSelect) els.lightingSelect.value = tpl.lighting;
  }
  setMode("guided");
  if (tpl.prompt_hint) els.subjectInput.value = tpl.prompt_hint;
  renderBuilderControls();
  const studioBrandSel = document.getElementById("studioBrandSelect");
  if (studioBrandSel && kitId) {
    studioBrandSel.value = kitId;
    studioBrandSel.dispatchEvent(new Event("change"));
  }
  els.subjectInput.focus();
}

let _pollTimer = null;

function hasActivePollingWork() {
  if (state.waitingForLogin) return true;
  return state.jobs.some((j) => j.status === "queued" || j.status === "running");
}

function scheduleNextPoll(delayMs = 1500) {
  if (_pollTimer !== null) {
    clearTimeout(_pollTimer);
    _pollTimer = null;
  }
  if (document.hidden || !hasActivePollingWork()) return;
  _pollTimer = setTimeout(async () => {
    _pollTimer = null;
    try {
      const prevDone = state.jobs.filter((j) => j.status === "done").length;
      await refreshJobs();
      const nowDone = state.jobs.filter((j) => j.status === "done").length;
      if (nowDone !== prevDone && window.FlowAgency?.onJobsUpdated) {
        await window.FlowAgency.onJobsUpdated();
      }
      if (state.waitingForLogin) {
        await refreshAuthStatus({ silent: true });
      }
    } catch {
      // ignore transient errors
    } finally {
      scheduleNextPoll(1500);
    }
  }, delayMs);
}

function kickPolling() {
  scheduleNextPoll(350);
}

window.FlowStudio = {
  state,
  apiFetch,
  showToast,
  escapeHtml,
  getFileManagerLabel,
  refreshJobs,
  refreshGallery,
  kickPolling,
  openDriveSettings,
  applyBrandTemplateInStudio,
  getSettingsPayload: () => ({
    profile: els.profileInput.value.trim() || null,
    visibility: els.visibilitySelect.value,
    demo: state.demoMode,
  }),
};

async function init() {
  wireEvents();
  try {
    state.meta = await apiFetch("/api/meta");
    state.builder = state.meta.builder;
    applyPlatformLabels();
    populateModifierSelects();
    renderBuilderControls();
  } catch (err) {
    showToast(`Không tải được cấu hình: ${err.message}`);
  }

  await Promise.all([refreshAuthStatus({ silent: true }), refreshJobs(), refreshGallery()]);
  if (window.FlowAgency?.init) {
    await window.FlowAgency.init();
  }

  // Adaptive zero-idle polling: 0 req/hr when idle or tab hidden; 1.5s while jobs/login run.
  scheduleNextPoll(1500);
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && hasActivePollingWork()) {
      kickPolling();
    } else if (document.hidden && _pollTimer !== null) {
      clearTimeout(_pollTimer);
      _pollTimer = null;
    }
  });
  window.addEventListener("focus", () => {
    if (hasActivePollingWork()) kickPolling();
  });
}

init();
