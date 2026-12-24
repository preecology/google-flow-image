const SAMPLE_PROMPTS = [
  "A serene Japanese tea house beside a misty emerald mountain lake at dawn, architectural photography, ultra detailed, natural soft lighting",
  "Minimalist luxury studio shot of a matte ceramic espresso cup on warm travertine stone, crisp morning window shadows, editorial lighting",
  "Rain-soaked cyberpunk alley in Tokyo at night with glowing paper lanterns reflected on dark cobblestones, 35mm cinematic film grain",
  "Aerial golden hour view of terraced rice fields in Mu Cang Chai Vietnam, soft mist rolling through the valley, National Geographic photography",
];

const state = {
  mode: "single",
  meta: null,
  selectedModel: "nano2",
  selectedAspect: "16:9",
  authStatus: null,
  jobs: [],
  gallery: [],
  activeModalRecord: null,
  pollTimer: null,
};

const els = {
  demoModeToggle: document.getElementById("demoModeToggle"),
  authBadge: document.getElementById("authBadge"),
  authBadgeText: document.getElementById("authBadgeText"),
  openFolderBtn: document.getElementById("openFolderBtn"),
  checkStatusBtn: document.getElementById("checkStatusBtn"),
  authBanner: document.getElementById("authBanner"),
  authBannerTitle: document.getElementById("authBannerTitle"),
  authBannerMsg: document.getElementById("authBannerMsg"),
  launchLoginBtn: document.getElementById("launchLoginBtn"),
  enableDemoQuickBtn: document.getElementById("enableDemoQuickBtn"),
  generateForm: document.getElementById("generateForm"),
  promptLabel: document.getElementById("promptLabel"),
  promptInput: document.getElementById("promptInput"),
  batchHint: document.getElementById("batchHint"),
  samplePromptBtn: document.getElementById("samplePromptBtn"),
  modelGrid: document.getElementById("modelGrid"),
  aspectGroup: document.getElementById("aspectGroup"),
  headlessNotice: document.getElementById("headlessNotice"),
  countSelect: document.getElementById("countSelect"),
  upscaleSelect: document.getElementById("upscaleSelect"),
  projectIdInput: document.getElementById("projectIdInput"),
  profileInput: document.getElementById("profileInput"),
  retriesInput: document.getElementById("retriesInput"),
  visibilitySelect: document.getElementById("visibilitySelect"),
  keepOriginalCheck: document.getElementById("keepOriginalCheck"),
  submitBtn: document.getElementById("submitBtn"),
  queueCountBadge: document.getElementById("queueCountBadge"),
  jobsList: document.getElementById("jobsList"),
  galleryCount: document.getElementById("galleryCount"),
  galleryGrid: document.getElementById("galleryGrid"),
  galleryEmpty: document.getElementById("galleryEmpty"),
  searchInput: document.getElementById("searchInput"),
  filterScale: document.getElementById("filterScale"),
  filterModel: document.getElementById("filterModel"),
  lightbox: document.getElementById("lightbox"),
  lightboxBackdrop: document.getElementById("lightboxBackdrop"),
  closeLightboxBtn: document.getElementById("closeLightboxBtn"),
  modalImg: document.getElementById("modalImg"),
  modalBadges: document.getElementById("modalBadges"),
  modalPrompt: document.getElementById("modalPrompt"),
  modalDetails: document.getElementById("modalDetails"),
  modalDownloadBtn: document.getElementById("modalDownloadBtn"),
  modalRevealBtn: document.getElementById("modalRevealBtn"),
  modalUpscaleBtn: document.getElementById("modalUpscaleBtn"),
  modalCopyPromptBtn: document.getElementById("modalCopyPromptBtn"),
  modalCopyIdBtn: document.getElementById("modalCopyIdBtn"),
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
  if (!bytes) return "0 KB";
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

function renderModels() {
  if (!state.meta) return;
  els.modelGrid.innerHTML = state.meta.models
    .map(
      (m) => `
      <button type="button" class="model-opt ${m.id === state.selectedModel ? "selected" : ""}" data-model="${m.id}">
        <div class="model-opt-top">
          <span>${escapeHtml(m.label)}</span>
          <span class="badge badge-2k">0 credit</span>
        </div>
        <div class="model-opt-desc">${escapeHtml(m.description)}</div>
      </button>`
    )
    .join("");

  els.modelGrid.querySelectorAll(".model-opt").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedModel = btn.dataset.model;
      renderModels();
      updateHeadlessNotice();
    });
  });
}

function renderAspects() {
  if (!state.meta) return;
  els.aspectGroup.innerHTML = state.meta.aspect_ratios
    .map(
      (ratio) => `
      <button type="button" class="aspect-btn ${ratio === state.selectedAspect ? "selected" : ""}" data-aspect="${ratio}">
        ${ratio}
      </button>`
    )
    .join("");

  els.aspectGroup.querySelectorAll(".aspect-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedAspect = btn.dataset.aspect;
      renderAspects();
      updateHeadlessNotice();
    });
  });
}

function updateHeadlessNotice() {
  if (!state.meta) return;
  const spec = state.meta.models.find((m) => m.id === state.selectedModel);
  const count = Number(els.countSelect.value || 1);
  const notes = [];
  if (spec) {
    if (!spec.headless_aspects.includes(state.selectedAspect)) {
      notes.push(`Model '${spec.id}' chạy headless direct ổn định nhất ở tỷ lệ ${spec.headless_aspects.join(", ")}`);
    }
    if (count > spec.headless_max_count) {
      notes.push(`Count tối ưu headless của '${spec.id}' là ${spec.headless_max_count}`);
    }
  }
  if (notes.length > 0) {
    els.headlessNotice.textContent = `Lưu ý headless: ${notes.join("; ")}. Khuyên dùng Nano Banana 2.1 (nano2) cho đủ 5 tỷ lệ.`;
    els.headlessNotice.classList.remove("hidden");
  } else {
    els.headlessNotice.classList.add("hidden");
  }
}

function updateSubmitLabel() {
  const up = els.upscaleSelect.value;
  const demo = els.demoModeToggle.checked;
  const upLabel = up === "none" ? "1K" : up.toUpperCase();
  const modeSuffix = demo ? "DEMO Offline" : "Headless · 0 Credit";
  els.submitBtn.textContent =
    state.mode === "batch"
      ? `✦ Chạy Batch ${upLabel} (${modeSuffix})`
      : `✦ Tạo ảnh ${upLabel} (${modeSuffix})`;
}

function updateAuthUI() {
  const demo = els.demoModeToggle.checked;
  const st = state.authStatus;

  els.authBadge.classList.remove("status-ok", "status-warn", "status-demo", "status-loading");

  if (demo) {
    els.authBadge.classList.add("status-demo");
    els.authBadgeText.textContent = "Chế độ Demo (Offline)";
    els.authBanner.classList.add("hidden");
    updateSubmitLabel();
    return;
  }

  if (!st) {
    els.authBadge.classList.add("status-loading");
    els.authBadgeText.textContent = "Đang kiểm tra gflow...";
    return;
  }

  if (st.authenticated) {
    els.authBadge.classList.add("status-ok");
    els.authBadgeText.textContent = `Flow Ready · ${st.profile || "default"} (Headless)`;
    els.authBanner.classList.add("hidden");
  } else {
    els.authBadge.classList.add("status-warn");
    els.authBadgeText.textContent = st.gflow_installed ? "Chưa đăng nhập Flow" : "Chưa cài gflow-cli";
    els.authBannerTitle.textContent = st.gflow_installed
      ? "Chưa đăng nhập Google Flow trên máy này"
      : "Chưa cài đặt gflow-cli trên máy này";
    els.authBannerMsg.textContent = st.message || "";
    els.authBanner.classList.remove("hidden");
  }
  updateSubmitLabel();
}

async function refreshAuthStatus() {
  els.checkStatusBtn.disabled = true;
  try {
    const profile = els.profileInput.value.trim();
    const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
    state.authStatus = await apiFetch(`/api/status${qs}`);
  } catch (err) {
    state.authStatus = {
      gflow_installed: false,
      authenticated: false,
      message: err.message,
    };
  } finally {
    els.checkStatusBtn.disabled = false;
    updateAuthUI();
  }
}

function renderJobs() {
  const activeCount = state.jobs.filter((j) => j.status === "queued" || j.status === "running").length;
  els.queueCountBadge.textContent = activeCount > 0 ? `${activeCount} đang chạy` : `${state.jobs.length}`;

  if (!state.jobs.length) {
    els.jobsList.innerHTML = `<p class="empty-muted">Chưa có tác vụ nào. Nhập prompt và bấm Tạo ảnh để bắt đầu.</p>`;
    return;
  }

  els.jobsList.innerHTML = state.jobs
    .slice(0, 12)
    .map((job) => {
      const logsText = (job.logs || []).slice(-6).join("\n");
      const errHtml = job.error
        ? `<div class="job-stage" style="color:#fca5a5;">Lỗi: ${escapeHtml(job.error)}${job.hint ? " — " + escapeHtml(job.hint) : ""}</div>`
        : "";
      const cancelBtn =
        job.status === "queued"
          ? `<button type="button" class="link-btn" data-cancel-job="${job.id}" style="color:#fca5a5;margin-top:6px;">Hủy chờ</button>`
          : "";
      return `
        <div class="job-item">
          <div class="job-top">
            <span class="job-prompt" title="${escapeHtml(job.prompt)}">${escapeHtml(job.prompt)}</span>
            <span class="job-status job-status-${job.status}">${job.status}</span>
          </div>
          <div class="job-stage">${escapeHtml(job.stage)} · ${escapeHtml(job.model)} · ${escapeHtml(job.aspect)} · ${escapeHtml(job.upscale.toUpperCase())}</div>
          <div class="progress-track">
            <div class="progress-bar" style="width:${job.progress || 0}%"></div>
          </div>
          ${errHtml}
          ${logsText ? `<pre class="job-logs">${escapeHtml(logsText)}</pre>` : ""}
          ${cancelBtn}
        </div>
      `;
    })
    .join("");

  els.jobsList.querySelectorAll("[data-cancel-job]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await apiFetch(`/api/jobs/${btn.dataset.cancelJob}/cancel`, { method: "POST" });
        showToast("Đã hủy tác vụ đang chờ.");
        refreshJobs();
      } catch (err) {
        showToast(err.message);
      }
    });
  });
}

async function refreshJobs() {
  const prevDoneIds = new Set(state.jobs.filter((j) => j.status === "done").map((j) => j.id));
  const data = await apiFetch("/api/jobs?limit=20");
  state.jobs = data.jobs || [];
  renderJobs();

  const newlyFinished = state.jobs.some((j) => j.status === "done" && !prevDoneIds.has(j.id));
  if (newlyFinished) {
    await refreshGallery();
  }
}

function renderGallery() {
  els.galleryCount.textContent = `${state.gallery.length} ảnh`;
  if (!state.gallery.length) {
    els.galleryGrid.innerHTML = "";
    els.galleryEmpty.classList.remove("hidden");
    return;
  }
  els.galleryEmpty.classList.add("hidden");

  els.galleryGrid.innerHTML = state.gallery
    .map((img) => {
      const isHiRes = ["2k", "4k", "8k"].includes(img.scale);
      return `
        <article class="img-card" data-id="${img.id}">
          <div class="img-thumb-wrap" data-open="${img.id}">
            <img src="${img.url}" alt="${escapeHtml(img.prompt)}" loading="lazy" />
            <div class="thumb-badges">
              <span class="badge ${isHiRes ? "badge-2k" : ""}">${img.scale.toUpperCase()}</span>
              <span class="badge">${escapeHtml(img.model)}</span>
              ${img.demo ? `<span class="badge badge-demo">DEMO</span>` : ""}
            </div>
          </div>
          <div class="img-body">
            <p class="img-prompt" title="${escapeHtml(img.prompt)}">${escapeHtml(img.prompt)}</p>
            <div class="img-meta">
              <span>${img.width}×${img.height} · ${img.aspect}</span>
              <span>${formatBytes(img.file_bytes)}</span>
            </div>
            <div class="img-actions">
              <a class="btn btn-ghost" href="${img.url}" download>⬇ Tải về</a>
              ${
                !isHiRes
                  ? `<button type="button" class="btn btn-secondary" data-upscale="${img.id}">⬆ 2K</button>`
                  : `<button type="button" class="btn btn-ghost" data-open="${img.id}">Xem rõ</button>`
              }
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

  els.galleryGrid.querySelectorAll("[data-upscale]").forEach((btn) => {
    btn.addEventListener("click", () => triggerUpscale2K(btn.dataset.upscale));
  });
}

async function refreshGallery() {
  const params = new URLSearchParams();
  if (els.searchInput.value.trim()) params.set("q", els.searchInput.value.trim());
  if (els.filterScale.value !== "all") params.set("scale", els.filterScale.value);
  if (els.filterModel.value !== "all") params.set("model", els.filterModel.value);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const data = await apiFetch(`/api/gallery${qs}`);
  state.gallery = data.images || [];
  renderGallery();
}

async function triggerUpscale2K(recordId) {
  try {
    await apiFetch(`/api/gallery/${recordId}/upscale`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        scale: "2k",
        profile: els.profileInput.value.trim() || null,
        visibility: els.visibilitySelect.value,
      }),
    });
    showToast("Đã đưa tác vụ Upscale 2K (0 credit) vào hàng đợi.");
    closeLightbox();
    await refreshJobs();
  } catch (err) {
    showToast(`Lỗi: ${err.message}`);
  }
}

function openLightbox(rec) {
  state.activeModalRecord = rec;
  els.modalImg.src = rec.url;
  els.modalPrompt.textContent = rec.prompt;
  els.modalDownloadBtn.href = rec.url;
  els.modalDownloadBtn.download = rec.file_path.split("/").pop();

  const isHiRes = ["2k", "4k", "8k"].includes(rec.scale);
  els.modalBadges.innerHTML = `
    <span class="badge ${isHiRes ? "badge-2k" : ""}">${rec.scale.toUpperCase()} (${rec.width}×${rec.height})</span>
    <span class="badge">${escapeHtml(rec.model)}</span>
    <span class="badge">${escapeHtml(rec.aspect)}</span>
    <span class="badge">${escapeHtml(rec.route || "direct")} · ${escapeHtml(rec.visibility || "headless")}</span>
    ${rec.demo ? `<span class="badge badge-demo">DEMO</span>` : ""}
  `;

  els.modalDetails.innerHTML = `
    <dt>Media ID</dt><dd>${escapeHtml(rec.media_id)}</dd>
    <dt>Project ID</dt><dd>${escapeHtml(rec.project_id || "—")}</dd>
    <dt>Kích thước</dt><dd>${rec.width} × ${rec.height} px (${formatBytes(rec.file_bytes)})</dd>
    <dt>Seed</dt><dd>${rec.seed ?? "—"}</dd>
    <dt>File</dt><dd>${escapeHtml(rec.file_path)}</dd>
    <dt>Thời gian</dt><dd>${escapeHtml(rec.created_at)}</dd>
  `;

  els.modalUpscaleBtn.classList.toggle("hidden", isHiRes);
  els.lightbox.classList.remove("hidden");
}

function closeLightbox() {
  els.lightbox.classList.add("hidden");
  state.activeModalRecord = null;
}

function wireEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.mode = btn.dataset.mode;
      els.batchHint.classList.toggle("hidden", state.mode !== "batch");
      els.promptLabel.textContent =
        state.mode === "batch" ? "Danh sách prompt (mỗi dòng 1 prompt)" : "Prompt mô tả ảnh";
      els.promptInput.rows = state.mode === "batch" ? 6 : 4;
      updateSubmitLabel();
    });
  });

  els.samplePromptBtn.addEventListener("click", () => {
    if (state.mode === "batch") {
      els.promptInput.value = SAMPLE_PROMPTS.slice(0, 2).join("\n");
    } else {
      const pick = SAMPLE_PROMPTS[Math.floor(Math.random() * SAMPLE_PROMPTS.length)];
      els.promptInput.value = pick;
    }
  });

  els.countSelect.addEventListener("change", updateHeadlessNotice);
  els.upscaleSelect.addEventListener("change", updateSubmitLabel);
  els.demoModeToggle.addEventListener("change", updateAuthUI);
  els.checkStatusBtn.addEventListener("click", refreshAuthStatus);

  els.openFolderBtn.addEventListener("click", async () => {
    try {
      await apiFetch("/api/system/open-folder", { method: "POST" });
      showToast("Đã mở thư mục lưu ảnh.");
    } catch (err) {
      showToast(`Lỗi: ${err.message}`);
    }
  });

  els.launchLoginBtn.addEventListener("click", async () => {
    els.launchLoginBtn.disabled = true;
    try {
      const profile = els.profileInput.value.trim();
      const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
      const res = await apiFetch(`/api/auth/login${qs}`, { method: "POST" });
      showToast(res.message || "Đã mở Chrome để đăng nhập Google Flow.");
    } catch (err) {
      showToast(`Lỗi: ${err.message}`);
    } finally {
      els.launchLoginBtn.disabled = false;
    }
  });

  els.enableDemoQuickBtn.addEventListener("click", () => {
    els.demoModeToggle.checked = true;
    updateAuthUI();
    showToast("Đã bật chế độ Demo offline — bạn có thể tạo & xem ảnh 2K thử ngay.");
  });

  els.generateForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const rawText = els.promptInput.value.trim();
    if (!rawText) return;

    const payload = {
      model: state.selectedModel,
      aspect: state.selectedAspect,
      count: Number(els.countSelect.value || 1),
      upscale: els.upscaleSelect.value,
      keep_original: els.keepOriginalCheck.checked,
      project_id: els.projectIdInput.value.trim() || null,
      profile: els.profileInput.value.trim() || null,
      visibility: els.visibilitySelect.value,
      max_retries: Number(els.retriesInput.value || 2),
      demo: els.demoModeToggle.checked,
    };

    if (state.mode === "batch") {
      payload.prompts = rawText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter((line) => line && !line.startsWith("#"));
    } else {
      payload.prompt = rawText;
    }

    els.submitBtn.disabled = true;
    try {
      const res = await apiFetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast(`Đã thêm ${res.count} tác vụ vào hàng đợi headless.`);
      await refreshJobs();
    } catch (err) {
      showToast(`Lỗi: ${err.message}`);
    } finally {
      els.submitBtn.disabled = false;
    }
  });

  let searchDebounce = null;
  els.searchInput.addEventListener("input", () => {
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(refreshGallery, 200);
  });
  els.filterScale.addEventListener("change", refreshGallery);
  els.filterModel.addEventListener("change", refreshGallery);

  els.closeLightboxBtn.addEventListener("click", closeLightbox);
  els.lightboxBackdrop.addEventListener("click", closeLightbox);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !els.lightbox.classList.contains("hidden")) closeLightbox();
  });

  els.modalRevealBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    try {
      await apiFetch(`/api/gallery/${state.activeModalRecord.id}/reveal`, { method: "POST" });
      showToast("Đã mở file ảnh trong Finder.");
    } catch (err) {
      showToast(`Lỗi: ${err.message}`);
    }
  });

  els.modalUpscaleBtn.addEventListener("click", () => {
    if (state.activeModalRecord) triggerUpscale2K(state.activeModalRecord.id);
  });

  els.modalCopyPromptBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    await navigator.clipboard.writeText(state.activeModalRecord.prompt);
    showToast("Đã copy prompt.");
  });

  els.modalCopyIdBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    await navigator.clipboard.writeText(state.activeModalRecord.media_id);
    showToast("Đã copy Media ID.");
  });

  els.modalDeleteBtn.addEventListener("click", async () => {
    if (!state.activeModalRecord) return;
    try {
      await apiFetch(`/api/gallery/${state.activeModalRecord.id}`, { method: "DELETE" });
      showToast("Đã xóa ảnh.");
      closeLightbox();
      await refreshGallery();
    } catch (err) {
      showToast(`Lỗi xóa: ${err.message}`);
    }
  });
}

async function init() {
  wireEvents();
  try {
    state.meta = await apiFetch("/api/meta");
    renderModels();
    renderAspects();
    updateHeadlessNotice();
    updateSubmitLabel();
  } catch (err) {
    showToast(`Không tải được cấu hình: ${err.message}`);
  }

  await Promise.all([refreshAuthStatus(), refreshJobs(), refreshGallery()]);

  state.pollTimer = setInterval(async () => {
    try {
      await refreshJobs();
    } catch {
      // ignore transient polling error
    }
  }, 1500);
}

init();
