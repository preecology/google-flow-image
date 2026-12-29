/* PFS v1.0.0 Creative Production Studio: Brand Kit, Google Drive Sync, Creative Boards, and Live SVG Typography / RGBA Layers */

(function () {
  const FONT_CHOICES = [
    "Playfair Display",
    "Montserrat",
    "Be Vietnam Pro",
    "Inter",
    "Oswald",
    "Merriweather",
    "Space Grotesk",
    "Georgia",
  ];

  const TYPO_TIERS = [
    { key: "title", label: "Title · Tiêu đề lớn", sample: "Hương vị thủ công chuẩn bản địa" },
    { key: "heading", label: "Heading · Tiêu đề mục", sample: "Chiến dịch Ra mắt Bộ sưu tập 2027" },
    { key: "subheading", label: "Subheading · Tiêu đề phụ", sample: "Cảm hứng ánh sáng tự nhiên & chất liệu mộc" },
    { key: "body", label: "Body · Văn bản nội dung", sample: "Mỗi khung hình đều giữ trọn bảng màu thương hiệu, tỷ lệ bố cục và tinh thần tinh tế." },
    { key: "caption", label: "Caption · Chú thích / Nhãn", sample: "PFS · BRAND GUIDELINES · 2027" },
  ];

  const LOGO_VARIANT_LABELS = {
    primary: "Full Colour",
    light: "Bản trắng",
    dark: "Reverse / Nền tối",
    mono: "Đơn sắc",
    mark: "Icon Mark",
  };

  const ROLE_LABELS = {
    logo: "Logo",
    product: "Sản phẩm",
    character: "Nhân vật",
    photo: "Ảnh",
    graphic: "Đồ họa",
    icon: "Icon",
    texture: "Chất liệu",
  };

  const LANG_SHORT_LABELS = {
    vietnamese: "🇻🇳 VI",
    latin: "Latin",
    japanese: "🇯🇵 JP",
    korean: "🇰🇷 KR",
    chinese: "🇨🇳 CN",
    thai: "🇹🇭 TH",
    cyrillic: "Cyrillic",
    arabic: "🇸🇦 AR",
  };

  const loadedGoogleFonts = new Set();

  function loadGoogleFonts(families) {
    const toLoad = [];
    for (const raw of families || []) {
      const fam = (raw || "").trim();
      if (!fam || fam === "Georgia" || loadedGoogleFonts.has(fam)) continue;
      loadedGoogleFonts.add(fam);
      toLoad.push(fam);
    }
    if (!toLoad.length) return;
    // Batch up to 12 families per Google Fonts CSS2 link
    for (let i = 0; i < toLoad.length; i += 12) {
      const chunk = toLoad.slice(i, i + 12);
      const q = chunk
        .map((f) => `family=${encodeURIComponent(f).replace(/%20/g, "+")}:wght@400;500;600;700;800`)
        .join("&");
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = `https://fonts.googleapis.com/css2?${q}&display=swap`;
      document.head.appendChild(link);
    }
  }

  const agState = {
    activeWorkspace: "studio",
    brandKits: [],
    activeBrandId: "",
    draftKit: null, // live editable clone of active Brand Kit
    brandDirty: false,
    driveStatus: null,
    logoBgMode: "auto", // auto | light | dark
    typoLanguageFilter: "vietnamese",
    fontPickerTargetTier: "title",
    fontPickerLang: "vietnamese",
    fontPickerCategory: "all",
    fontPickerQuery: "",
    selectedStudioBrandId: "",
    selectedStudioRefIds: new Set(),
    boards: [],
    activeBoardType: "moodboard",
    activeBoardId: "",
    svgs: [],
    activeSvgId: "",
    activeTextEl: null,
    layerSets: [],
    activeLayerSetId: "",
    selectedLayerSource: null, // { kind: 'gallery'|'board'|'upload', id, file_path, url, name, meta, base64, filename }
    activeTypoJobId: null,
    typoSubTab: "svg",
  };

  function markBrandDirty(dirty = true) {
    agState.brandDirty = dirty;
    const saveBtn = document.getElementById("bkSaveAllBtn");
    if (saveBtn) {
      saveBtn.textContent = dirty ? "💾 Lưu thay đổi *" : "💾 Lưu Brand Kit";
    }
  }

  function S() {
    return window.FlowStudio;
  }

  function fmLabel() {
    return S().getFileManagerLabel?.() || S().state?.meta?.file_manager_label || "Finder";
  }

  function deviceLabel() {
    const fam = S().state?.meta?.os_family;
    if (fam === "windows") return "máy Windows";
    if (fam === "macos") return "máy Mac";
    return "máy tính";
  }

  function getGoogleFontsMeta() {
    return (
      S().state.meta?.google_fonts || {
        languages: [{ id: "all", label: "Tất cả ngôn ngữ", sample: "Hương vị thủ công chuẩn bản địa 2027" }],
        categories: [{ id: "all", label: "Tất cả" }],
        fonts: FONT_CHOICES.map((f) => ({ family: f, category: "sans-serif", languages: ["vietnamese", "latin"], weights: [400, 600, 700] })),
      }
    );
  }

  function getSampleForLanguage(langId, fallback) {
    const langs = getGoogleFontsMeta().languages || [];
    const found = langs.find((l) => l.id === langId);
    return found?.sample || fallback;
  }

  function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function switchWorkspace(ws) {
    agState.activeWorkspace = ws;
    document.querySelectorAll(".ws-tab").forEach((b) => b.classList.toggle("active", b.dataset.ws === ws));
    document.querySelectorAll(".ws-pane").forEach((p) => p.classList.toggle("hidden", p.id !== `ws-${ws}`));
    if (ws === "typography") {
      populateLayerSourceDropdown();
    } else if (ws === "brandkit") {
      renderBrandKitWorkspace();
    }
  }

  // ==================== PERSONAL GOOGLE DRIVE SYNC ====================

  async function refreshDriveStatus() {
    try {
      const data = await S().apiFetch("/api/drive/status");
      agState.driveStatus = data;
      renderDriveUI();
    } catch {
      // keep existing UI if offline
    }
  }

  function renderDriveUI() {
    const st = agState.driveStatus;
    if (!st) return;
    const esc = S().escapeHtml;
    const cfg = st.config || {};

    // Topbar Drive chip
    const dot = document.getElementById("driveChipDot");
    const chipText = document.getElementById("driveChipText");
    if (dot) dot.classList.toggle("connected", Boolean(st.connected));
    if (chipText) {
      chipText.textContent = st.connected
        ? cfg.auto_sync
          ? "☁️ Drive · Auto"
          : "☁️ Drive"
        : "☁️ Drive";
    }

    // Brand Kit Rail Drive Mini-Card
    const bkBadge = document.getElementById("bkDriveBadge");
    const bkSub = document.getElementById("bkDriveSub");
    if (bkBadge) {
      bkBadge.textContent = st.connected ? (cfg.auto_sync ? "Tự động" : "Đã kết nối") : "Chưa kết nối";
      bkBadge.className = `badge ${st.connected ? "badge-2k" : ""}`;
    }
    if (bkSub) {
      bkSub.textContent = st.connected
        ? `${st.account} · ${cfg.folder_name || "PFS"} (${cfg.synced_count || 0} tệp)`
        : "Cài Google Drive for Desktop hoặc chọn thư mục My Drive để tự động sao lưu.";
    }

    // Settings Modal Drive Section
    const titleEl = document.getElementById("driveStatusTitle");
    const subEl = document.getElementById("driveStatusSub");
    const hintEl = document.getElementById("driveHintBanner");
    const autoSw = document.getElementById("driveAutoSyncSwitch");
    const folderIn = document.getElementById("driveFolderNameInput");
    const customIn = document.getElementById("driveCustomPathInput");
    const mountSel = document.getElementById("driveMountSelect");
    const recentWrap = document.getElementById("driveRecentWrap");
    const recentList = document.getElementById("driveRecentList");

    if (titleEl) {
      if (st.connected) {
        const modeLabel = st.mode === "desktop_sync" ? "Google Drive for Desktop" : "Google Drive API";
        titleEl.textContent = `Đã kết nối · ${modeLabel}`;
      } else {
        titleEl.textContent = "Chưa kết nối thư mục Google Drive";
      }
    }
    if (subEl) {
      subEl.textContent = st.connected
        ? `Thư mục đích: ${st.target_display} · Đã đồng bộ ${cfg.synced_count || 0} tệp`
        : `Đăng nhập Google Flow chỉ dùng cho PFS; để lưu Drive cá nhân, hãy bật Google Drive for Desktop trên ${deviceLabel()}.`;
    }
    if (hintEl) {
      if (!st.connected && st.hint) {
        hintEl.textContent = st.hint;
        hintEl.classList.remove("hidden");
      } else {
        hintEl.classList.add("hidden");
      }
    }
    if (autoSw) autoSw.checked = Boolean(cfg.auto_sync);
    if (folderIn && document.activeElement !== folderIn) folderIn.value = cfg.folder_name || "PFS";
    if (customIn) {
      customIn.placeholder =
        S().state?.meta?.os_family === "windows"
          ? "VD: G:\\My Drive"
          : "VD: ~/Library/CloudStorage/GoogleDrive-ban@gmail.com/My Drive";
      if (document.activeElement !== customIn) customIn.value = cfg.custom_mount_path || "";
    }

    if (mountSel) {
      const mounts = st.available_mounts || [];
      mountSel.innerHTML =
        `<option value="">Tự động nhận diện (${mounts.length} ổ Drive)</option>` +
        mounts.map((m) => `<option value="${esc(m.path)}">${esc(m.label)}</option>`).join("");
      if (cfg.custom_mount_path && mounts.some((m) => m.path === cfg.custom_mount_path)) {
        mountSel.value = cfg.custom_mount_path;
      }
    }

    const recents = st.recent_syncs || [];
    if (recentWrap && recentList) {
      if (recents.length) {
        recentWrap.classList.remove("hidden");
        recentList.innerHTML = recents
          .slice(0, 5)
          .map(
            (r) => `
            <div class="drive-recent-row">
              <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">☁️ ${esc(r.subfolder || "Drive")}/${esc(r.filename)}</span>
              <span class="badge">${esc((r.synced_at || "").slice(11, 19) || "OK")}</span>
            </div>`
          )
          .join("");
      } else {
        recentWrap.classList.add("hidden");
      }
    }
  }

  async function saveDriveConfig(overridePayload = null) {
    const payload = overridePayload || {
      auto_sync: document.getElementById("driveAutoSyncSwitch").checked,
      folder_name: document.getElementById("driveFolderNameInput").value.trim() || "PFS",
      custom_mount_path: document.getElementById("driveCustomPathInput").value.trim(),
    };
    try {
      const res = await S().apiFetch("/api/drive/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      agState.driveStatus = res;
      renderDriveUI();
      S().showToast("Đã lưu cấu hình Google Drive cá nhân!");
    } catch (err) {
      S().showToast(err.message);
    }
  }

  async function syncAllToDrive() {
    try {
      S().showToast("☁️ Đang đồng bộ toàn bộ thư viện lên Google Drive...");
      const res = await S().apiFetch("/api/drive/sync/all", { method: "POST" });
      if (res.drive) {
        agState.driveStatus = res.drive;
        renderDriveUI();
      }
      const c = res.counts || {};
      S().showToast(`☁️ Đã đồng bộ ${c.files_total || 0} tệp (${c.images || 0} ảnh, ${c.boards || 0} board, ${c.brand_kits || 0} Brand Kit) lên Google Drive!`);
    } catch (err) {
      S().showToast(err.message);
    }
  }

  // ==================== CANVA-STYLE BRAND KIT HUB ====================

  async function refreshBrandKits() {
    const data = await S().apiFetch("/api/brand-kits");
    agState.brandKits = data.kits || [];
    if (!agState.activeBrandId || !agState.brandKits.some((k) => k.id === agState.activeBrandId)) {
      agState.activeBrandId = agState.brandKits[0]?.id || "";
    }
    syncDraftFromActive();
    renderBrandKitSelects();
    renderBrandKitWorkspace();
  }

  function syncDraftFromActive() {
    const active = agState.brandKits.find((k) => k.id === agState.activeBrandId);
    agState.draftKit = active ? deepClone(active) : null;
  }

  function renderBrandKitSelects() {
    const esc = S().escapeHtml;
    const opts = agState.brandKits
      .map((k) => `<option value="${k.id}">${esc(k.name)}${k.client ? ` (${esc(k.client)})` : ""}</option>`)
      .join("");

    const studioSel = document.getElementById("studioBrandSelect");
    const boardSel = document.getElementById("boardBrandSelect");
    const svgSel = document.getElementById("svgBrandSelect");

    if (studioSel) {
      const cur = studioSel.value;
      studioSel.innerHTML = `<option value="">Không gắn Brand Kit</option>${opts}`;
      studioSel.value = cur;
    }
    if (boardSel) {
      const cur = boardSel.value;
      boardSel.innerHTML = `<option value="">Tự chọn bảng màu bên dưới</option>${opts}`;
      boardSel.value = cur;
    }
    if (svgSel) {
      const cur = svgSel.value;
      svgSel.innerHTML = `<option value="">Màu mặc định Studio</option>${opts}`;
      svgSel.value = cur;
    }
    renderStudioRefChips();
  }

  function renderStudioRefChips() {
    const wrap = document.getElementById("studioRefChips");
    if (!wrap) return;
    const kit = agState.brandKits.find((k) => k.id === agState.selectedStudioBrandId);
    if (!kit || !kit.assets?.length) {
      wrap.classList.add("hidden");
      wrap.innerHTML = "";
      return;
    }
    wrap.classList.remove("hidden");
    wrap.innerHTML = kit.assets
      .map(
        (a) => `
        <button type="button" class="ref-chip ${agState.selectedStudioRefIds.has(a.id) ? "selected" : ""}" data-ref-id="${a.id}">
          <img src="${a.url}" alt="${S().escapeHtml(a.name)}" />
          <span>${S().escapeHtml(a.name)}</span>
        </button>`
      )
      .join("");

    wrap.querySelectorAll(".ref-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = btn.dataset.refId;
        if (agState.selectedStudioRefIds.has(id)) {
          agState.selectedStudioRefIds.delete(id);
        } else {
          agState.selectedStudioRefIds.add(id);
        }
        renderStudioRefChips();
      });
    });
  }

  function renderBrandKitWorkspace() {
    renderBrandRail();
    renderBrandCanvas();
  }

  function renderBrandRail() {
    const rail = document.getElementById("bkRailList");
    const countEl = document.getElementById("brandKitsCount");
    if (!rail) return;
    const esc = S().escapeHtml;
    if (countEl) countEl.textContent = `${agState.brandKits.length}`;

    if (!agState.brandKits.length) {
      rail.innerHTML = `<p class="helper-text" style="padding:12px;">Chưa có Brand Kit nào. Bấm <strong>+ Tạo mới</strong> ở trên.</p>`;
      return;
    }

    rail.innerHTML = agState.brandKits
      .map((k) => {
        const colors = (k.palettes?.[0]?.colors?.length ? k.palettes[0].colors : [k.primary_hex, k.secondary_hex, k.accent_hex]).slice(0, 5);
        const strip = colors.map((c) => `<span style="background:${esc(c)}"></span>`).join("");
        const assetCount = (k.assets || []).length;
        const tplCount = (k.templates || []).length;
        return `
          <button type="button" class="bk-rail-item ${k.id === agState.activeBrandId ? "active" : ""}" data-select-kit="${k.id}">
            <div class="bk-rail-swatches">${strip}</div>
            <div class="bk-rail-title">${esc(k.name)}</div>
            <div class="bk-rail-meta">
              <span>${esc(k.client || "Client Brand")}</span>
              <span>${assetCount} ảnh · ${tplCount} mẫu</span>
            </div>
          </button>`;
      })
      .join("");

    rail.querySelectorAll("[data-select-kit]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const nextId = btn.dataset.selectKit;
        if (nextId === agState.activeBrandId) return;
        if (agState.brandDirty && agState.activeBrandId) {
          await saveActiveBrandKit({ silent: true });
        }
        agState.activeBrandId = nextId;
        syncDraftFromActive();
        markBrandDirty(false);
        renderBrandKitWorkspace();
      });
    });
  }

  function renderBrandCanvas() {
    const kit = agState.draftKit;
    const wrap = document.getElementById("bkEditorWrap");
    if (!wrap) return;
    if (!kit) {
      wrap.classList.add("hidden");
      return;
    }
    wrap.classList.remove("hidden");

    document.getElementById("bkCanvasName").value = kit.name || "";
    document.getElementById("bkCanvasClient").value = kit.client || "";
    document.getElementById("bkCanvasTagline").value = kit.tagline || "";

    const totalAssets = (kit.assets || []).length;
    document.getElementById("bkAssetCountPill").textContent = `${totalAssets} tài sản`;

    // 1. Brand Voice
    const voice = kit.brand_voice || { mission: kit.tone || "", tone_tags: [], dos: "", donts: "" };
    kit.brand_voice = voice;
    document.getElementById("bkMissionInput").value = voice.mission || "";
    document.getElementById("bkDosInput").value = voice.dos || "";
    document.getElementById("bkDontsInput").value = voice.donts || "";
    renderToneTags();

    // 2. Logos
    renderLogosSection();

    // 3. Multi Color Palettes
    renderPalettesSection();

    // 4. 5-Tier Typography Scale
    renderTypographySection();

    // 5 & 6. Photos & Graphics
    renderPhotosAndGraphicsSections();

    // 7. Brand Templates
    renderTemplatesSection();
  }

  function renderToneTags() {
    const wrap = document.getElementById("bkToneTagsWrap");
    if (!wrap || !agState.draftKit) return;
    const esc = S().escapeHtml;
    const tags = agState.draftKit.brand_voice?.tone_tags || [];
    wrap.innerHTML = tags.length
      ? tags
          .map(
            (t, idx) => `
            <span class="tone-pill">
              ${esc(t)}
              <button type="button" data-del-tag="${idx}" title="Xóa">✕</button>
            </span>`
          )
          .join("")
      : `<span class="helper-text">Chưa có từ khóa giọng điệu — thêm bên dưới để AI bám sát tính cách thương hiệu.</span>`;

    wrap.querySelectorAll("[data-del-tag]").forEach((btn) => {
      btn.addEventListener("click", () => {
        agState.draftKit.brand_voice.tone_tags.splice(Number(btn.dataset.delTag), 1);
        renderToneTags();
      });
    });
  }

  function renderPalettesSection() {
    const wrap = document.getElementById("bkPalettesList");
    if (!wrap || !agState.draftKit) return;
    const esc = S().escapeHtml;
    const palettes = agState.draftKit.palettes || [];

    wrap.innerHTML = palettes
      .map((pal, pIdx) => {
        const swatchesHtml = (pal.colors || [])
          .map(
            (hex, cIdx) => `
            <div class="canva-swatch">
              <div class="canva-swatch-tile" style="background:${esc(hex)}">
                <input type="color" class="canva-swatch-picker" value="${esc(hex)}" data-pal-idx="${pIdx}" data-col-idx="${cIdx}" title="Đổi màu" />
                ${pal.colors.length > 1 ? `<button type="button" class="canva-swatch-del" data-del-col="${pIdx}:${cIdx}" title="Xóa màu">✕</button>` : ""}
              </div>
              <button type="button" class="canva-swatch-hex" data-copy-hex="${esc(hex)}" title="Bấm để sao chép HEX">${esc(hex.toUpperCase())}</button>
            </div>`
          )
          .join("");

        return `
          <div class="bk-palette-block">
            <div class="bk-palette-top">
              <input type="text" class="bk-palette-name" value="${esc(pal.name)}" data-rename-pal="${pIdx}" />
              ${palettes.length > 1 ? `<button type="button" class="text-btn" style="color:#fca5a5;" data-del-pal="${pIdx}">Xóa bảng màu</button>` : ""}
            </div>
            <div class="canva-swatch-row">
              ${swatchesHtml}
              <button type="button" class="canva-swatch-add" data-add-col="${pIdx}" title="Thêm màu mới vào bảng màu">+</button>
            </div>
          </div>`;
      })
      .join("");

    wrap.querySelectorAll("[data-rename-pal]").forEach((inp) => {
      inp.addEventListener("input", () => {
        agState.draftKit.palettes[Number(inp.dataset.renamePal)].name = inp.value;
      });
    });

    wrap.querySelectorAll(".canva-swatch-picker").forEach((inp) => {
      inp.addEventListener("input", () => {
        const pIdx = Number(inp.dataset.palIdx);
        const cIdx = Number(inp.dataset.colIdx);
        const hex = inp.value.toUpperCase();
        agState.draftKit.palettes[pIdx].colors[cIdx] = hex;
        inp.closest(".canva-swatch-tile").style.background = hex;
        const hexBtn = inp.closest(".canva-swatch").querySelector(".canva-swatch-hex");
        if (hexBtn) {
          hexBtn.textContent = hex;
          hexBtn.dataset.copyHex = hex;
        }
      });
    });

    wrap.querySelectorAll("[data-copy-hex]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(btn.dataset.copyHex);
        } catch {
          // clipboard fallback
        }
        S().showToast(`Đã sao chép mã màu ${btn.dataset.copyHex}`);
      });
    });

    wrap.querySelectorAll("[data-add-col]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pIdx = Number(btn.dataset.addCol);
        agState.draftKit.palettes[pIdx].colors.push("#6366F1");
        renderPalettesSection();
      });
    });

    wrap.querySelectorAll("[data-del-col]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [pIdx, cIdx] = btn.dataset.delCol.split(":").map(Number);
        agState.draftKit.palettes[pIdx].colors.splice(cIdx, 1);
        renderPalettesSection();
      });
    });

    wrap.querySelectorAll("[data-del-pal]").forEach((btn) => {
      btn.addEventListener("click", () => {
        agState.draftKit.palettes.splice(Number(btn.dataset.delPal), 1);
        renderPalettesSection();
      });
    });
  }

  function renderTypographySection() {
    const wrap = document.getElementById("bkTypographyList");
    if (!wrap || !agState.draftKit) return;
    const esc = S().escapeHtml;
    const typo = agState.draftKit.typography || {};
    const gfMeta = getGoogleFontsMeta();

    // Update inline Google Fonts language count badge
    const langId = agState.typoLanguageFilter || "vietnamese";
    const matchingCount = (gfMeta.fonts || []).filter(
      (f) => langId === "all" || (f.languages || []).includes(langId)
    ).length;
    const countBadge = document.getElementById("bkTypoFontCountBadge");
    if (countBadge) {
      countBadge.textContent = `${matchingCount} Google Fonts`;
    }

    // Dynamically load active brand fonts from Google Fonts
    const activeFamilies = TYPO_TIERS.map((t) => typo[t.key]?.font).filter(Boolean);
    loadGoogleFonts(activeFamilies);

    const langSample = getSampleForLanguage(langId, "");

    wrap.innerHTML = TYPO_TIERS.map((tier) => {
      const spec = typo[tier.key] || { font: "Be Vietnam Pro", weight: 600, size: 18 };
      typo[tier.key] = spec;
      const previewSize = Math.min(34, Math.max(12, Math.round(spec.size * 0.72)));
      const sampleText = langId === "vietnamese" || langId === "all" ? tier.sample : langSample;

      return `
        <div class="bk-typo-row">
          <div class="bk-typo-preview-box">
            <span class="bk-typo-tier-label">${esc(tier.label)}</span>
            <div class="bk-typo-specimen" data-typo-preview="${tier.key}" style="font-family:'${esc(spec.font)}', sans-serif; font-weight:${spec.weight}; font-size:${previewSize}px;">
              ${esc(sampleText)}
            </div>
          </div>
          <div class="bk-typo-controls">
            <button type="button" class="bk-font-trigger-btn" data-open-font-picker="${tier.key}" title="Chọn font từ Google Fonts">
              <span class="bk-gfont-g">G</span>
              <span class="bk-font-name-trunc">${esc(spec.font)}</span>
              <span style="color:var(--muted);">▾</span>
            </button>
            <select data-typo-weight="${tier.key}" aria-label="Độ đậm ${tier.key}">
              ${[400, 500, 600, 700, 800]
                .map((w) => `<option value="${w}" ${Number(spec.weight) === w ? "selected" : ""}>${w}</option>`)
                .join("")}
            </select>
            <input type="number" min="10" max="96" value="${spec.size}" data-typo-size="${tier.key}" aria-label="Cỡ chữ ${tier.key}" />
          </div>
        </div>`;
    }).join("");

    wrap.querySelectorAll("[data-open-font-picker]").forEach((btn) => {
      btn.addEventListener("click", () => {
        openFontPicker(btn.dataset.openFontPicker);
      });
    });

    wrap.querySelectorAll("[data-typo-weight], [data-typo-size]").forEach((el) => {
      el.addEventListener("input", () => {
        const key = el.dataset.typoWeight || el.dataset.typoSize;
        const spec = agState.draftKit.typography[key];
        if (el.dataset.typoWeight) spec.weight = Number(el.value);
        if (el.dataset.typoSize) spec.size = Number(el.value || 16);
        const prev = wrap.querySelector(`[data-typo-preview="${key}"]`);
        if (prev) {
          prev.style.fontWeight = `${spec.weight}`;
          prev.style.fontSize = `${Math.min(34, Math.max(12, Math.round(spec.size * 0.72)))}px`;
        }
      });
    });
  }

  function openFontPicker(tierKey = "title") {
    agState.fontPickerTargetTier = tierKey;
    agState.fontPickerLang = agState.typoLanguageFilter || "vietnamese";
    agState.fontPickerCategory = "all";
    agState.fontPickerQuery = "";

    const tierObj = TYPO_TIERS.find((t) => t.key === tierKey);
    const badge = document.getElementById("fontPickerTierBadge");
    if (badge) badge.textContent = tierObj ? tierObj.label : tierKey;

    const searchIn = document.getElementById("fpSearchInput");
    if (searchIn) searchIn.value = "";

    populateFontPickerFilters();
    renderFontPickerList();
    document.getElementById("fontPickerModal").classList.remove("hidden");
    if (searchIn) searchIn.focus();
  }

  function closeFontPicker() {
    document.getElementById("fontPickerModal").classList.add("hidden");
  }

  function populateFontPickerFilters() {
    const gfMeta = getGoogleFontsMeta();
    const esc = S().escapeHtml;
    const langs = gfMeta.languages || [];
    const cats = gfMeta.categories || [];

    const langSel = document.getElementById("fpLangSelect");
    if (langSel) {
      langSel.innerHTML = langs.map((l) => `<option value="${esc(l.id)}">${esc(l.label)}</option>`).join("");
      langSel.value = agState.fontPickerLang;
    }

    const langChips = document.getElementById("fpLangChips");
    if (langChips) {
      langChips.innerHTML = langs
        .map(
          (l) =>
            `<button type="button" class="fp-chip ${l.id === agState.fontPickerLang ? "active" : ""}" data-fp-lang="${esc(l.id)}">${esc(l.label)}</button>`
        )
        .join("");
      langChips.querySelectorAll("[data-fp-lang]").forEach((btn) => {
        btn.addEventListener("click", () => {
          agState.fontPickerLang = btn.dataset.fpLang;
          if (langSel) langSel.value = agState.fontPickerLang;
          populateFontPickerFilters();
          renderFontPickerList();
        });
      });
    }

    const catChips = document.getElementById("fpCatChips");
    if (catChips) {
      catChips.innerHTML = cats
        .map(
          (c) =>
            `<button type="button" class="fp-chip ${c.id === agState.fontPickerCategory ? "active" : ""}" data-fp-cat="${esc(c.id)}">${esc(c.label)}</button>`
        )
        .join("");
      catChips.querySelectorAll("[data-fp-cat]").forEach((btn) => {
        btn.addEventListener("click", () => {
          agState.fontPickerCategory = btn.dataset.fpCat;
          populateFontPickerFilters();
          renderFontPickerList();
        });
      });
    }
  }

  function renderFontPickerList() {
    const list = document.getElementById("fpFontList");
    const countEl = document.getElementById("fpResultCount");
    const customRow = document.getElementById("fpCustomAddRow");
    const customBtn = document.getElementById("fpUseCustomBtn");
    if (!list) return;

    const gfMeta = getGoogleFontsMeta();
    const esc = S().escapeHtml;
    const q = (agState.fontPickerQuery || "").trim().toLowerCase();
    const lang = agState.fontPickerLang || "all";
    const cat = agState.fontPickerCategory || "all";

    const filtered = (gfMeta.fonts || []).filter((f) => {
      if (lang !== "all" && !(f.languages || []).includes(lang)) return false;
      if (cat !== "all" && f.category !== cat) return false;
      if (q && !f.family.toLowerCase().includes(q)) return false;
      return true;
    });

    if (countEl) countEl.textContent = `${filtered.length} Google Fonts`;

    // Show direct custom Google Font button whenever user types a query
    const rawQ = (agState.fontPickerQuery || "").trim();
    if (customRow && customBtn) {
      const exactMatch = filtered.some((f) => f.family.toLowerCase() === q);
      if (rawQ.length >= 2 && !exactMatch) {
        customRow.classList.remove("hidden");
        customBtn.textContent = `+ Tải & chọn "${rawQ}" từ Google Fonts`;
      } else {
        customRow.classList.add("hidden");
      }
    }

    // Load visible Google Fonts so every card renders its authentic typeface
    loadGoogleFonts(filtered.slice(0, 24).map((f) => f.family));

    const currentFont = agState.draftKit?.typography?.[agState.fontPickerTargetTier]?.font || "";
    const sampleText = getSampleForLanguage(lang, "Đánh thức hương vị thủ công bản địa 2027");

    if (!filtered.length) {
      list.innerHTML = `<div class="bk-empty-slot">Không tìm thấy font phù hợp bộ lọc. Bạn có thể bấm nút <strong>+ Tải trực tiếp từ Google Fonts</strong> ở trên để dùng bất kỳ Google Font nào!</div>`;
      return;
    }

    list.innerHTML = filtered
      .map((f) => {
        const isSel = f.family.toLowerCase() === currentFont.toLowerCase();
        const langBadges = (f.languages || [])
          .slice(0, 4)
          .map((l) => `<span class="badge ${l === "vietnamese" ? "badge-2k" : ""}">${esc(LANG_SHORT_LABELS[l] || l)}</span>`)
          .join("");
        return `
          <button type="button" class="fp-font-card ${isSel ? "selected" : ""}" data-pick-font="${esc(f.family)}">
            <div class="fp-font-head">
              <span class="fp-font-title">${esc(f.family)} ${isSel ? "✓" : ""}</span>
              <div class="fp-font-meta">
                <span class="badge">${esc(f.category)}</span>
                ${langBadges}
              </div>
            </div>
            <div class="fp-font-sample" style="font-family:'${esc(f.family)}', sans-serif;">
              ${esc(sampleText)}
            </div>
          </button>`;
      })
      .join("");

    list.querySelectorAll("[data-pick-font]").forEach((btn) => {
      btn.addEventListener("click", () => {
        applyPickedGoogleFont(btn.dataset.pickFont);
      });
    });
  }

  function applyPickedGoogleFont(fontFamily) {
    const clean = (fontFamily || "").trim();
    if (!clean || !agState.draftKit) return;
    loadGoogleFonts([clean]);
    const tier = agState.fontPickerTargetTier || "title";
    if (!agState.draftKit.typography) agState.draftKit.typography = {};
    if (!agState.draftKit.typography[tier]) {
      agState.draftKit.typography[tier] = { font: clean, weight: 700, size: 28 };
    } else {
      agState.draftKit.typography[tier].font = clean;
    }
    if (tier === "title") agState.draftKit.headline_font = clean;
    if (tier === "body") agState.draftKit.body_font = clean;

    // Keep language filter synced if user switched inside modal
    if (agState.fontPickerLang) {
      agState.typoLanguageFilter = agState.fontPickerLang;
      const inlineLang = document.getElementById("bkTypoLangFilter");
      if (inlineLang) inlineLang.value = agState.typoLanguageFilter;
    }

    renderTypographySection();
    closeFontPicker();
    S().showToast(`Đã chọn Google Font "${clean}" — bấm 💾 Lưu Brand Kit để lưu lại.`);
  }

  function renderAssetBucket(containerId, assets, { checker = false, bgMode = "auto", showFormatBadge = false, emptyText = "" }) {
    const grid = document.getElementById(containerId);
    if (!grid || !agState.draftKit) return;
    const esc = S().escapeHtml;
    const kitId = agState.draftKit.id;

    if (!assets.length) {
      grid.innerHTML = `<div class="bk-empty-slot">${esc(emptyText)}</div>`;
      return;
    }

    grid.innerHTML = assets
      .map((a) => {
        const tag = a.role === "logo" ? LOGO_VARIANT_LABELS[a.variant] || "Logo" : ROLE_LABELS[a.role] || a.role;
        const ext = (a.file_path || "").split(".").pop().toUpperCase();
        const fmtBadge =
          showFormatBadge && ext
            ? `<span class="bk-fmt-pill ${ext === "PNG" ? "fmt-png" : ""}">${esc(ext)}</span>`
            : "";
        let previewClass = "cover";
        if (checker) {
          if (bgMode === "light") {
            previewClass = "checker-light";
          } else if (bgMode === "dark") {
            previewClass = "checker";
          } else {
            // Smart contrast: Reverse/White logos render on dark checkerboard; Colour/Mono logos render on light checkerboard!
            const isLightArtwork = a.variant === "dark" || a.variant === "light";
            previewClass = isLightArtwork ? "checker" : "checker-light";
          }
        }
        return `
          <article class="bk-media-card">
            ${fmtBadge}
            <div class="bk-media-preview ${previewClass}">
              <img src="${a.url}" alt="${esc(a.name)}" loading="lazy" />
            </div>
            <button type="button" class="bk-asset-del" data-del-asset="${a.id}" data-kit="${kitId}" title="Xóa tài sản">✕</button>
            <div class="bk-media-foot">
              <span class="bk-media-name" title="${esc(a.name)}">${esc(a.name)}</span>
              <span class="badge">${esc(tag)}</span>
            </div>
          </article>`;
      })
      .join("");

    grid.querySelectorAll("[data-del-asset]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (agState.brandDirty) await saveActiveBrandKit({ silent: true });
        await S().apiFetch(`/api/brand-kits/${btn.dataset.kit}/assets/${btn.dataset.delAsset}`, { method: "DELETE" });
        S().showToast("Đã xóa tài sản khỏi Brand Kit.");
        await refreshBrandKits();
      });
    });
  }

  function renderLogosSection() {
    const logos = (agState.draftKit?.assets || []).filter((a) => a.role === "logo");
    const toggleBtn = document.getElementById("bkLogoBgToggle");
    if (toggleBtn) {
      const modeLabels = {
        auto: "✨ Nền tự động",
        light: "☀️ Nền sáng",
        dark: "🌗 Nền tối",
      };
      toggleBtn.textContent = modeLabels[agState.logoBgMode] || "✨ Nền tự động";
    }
    renderAssetBucket("bkLogosGrid", logos, {
      checker: true,
      bgMode: agState.logoBgMode,
      showFormatBadge: true,
      emptyText: "Chưa có Logo nào — kéo thả hoặc bấm nút tải Logo .PNG / .SVG ở trên.",
    });
  }

  function renderPhotosAndGraphicsSections() {
    const all = agState.draftKit?.assets || [];
    const photos = all.filter((a) => ["product", "character", "photo"].includes(a.role));
    const graphics = all.filter((a) => ["graphic", "icon", "texture"].includes(a.role));

    const counter = document.getElementById("bkRefCounterBadge");
    if (counter) counter.textContent = `${photos.length}/14 ảnh`;

    renderAssetBucket("bkPhotosGrid", photos, {
      checker: false,
      emptyText: "Chưa có ảnh sản phẩm / nhân vật tham chiếu. Tải lên để khóa đúng nhận diện sản phẩm khi tạo ảnh AI.",
    });
    renderAssetBucket("bkGraphicsGrid", graphics, {
      checker: true,
      emptyText: "Chưa có đồ họa / icon / chất liệu bề mặt nào.",
    });
  }

  function renderTemplatesSection() {
    const grid = document.getElementById("bkTemplatesGrid");
    if (!grid || !agState.draftKit) return;
    const esc = S().escapeHtml;
    const templates = agState.draftKit.templates || [];

    if (!templates.length) {
      grid.innerHTML = `<div class="bk-empty-slot">Chưa có Mẫu chiến dịch nào — bấm <strong>+ Thêm mẫu</strong> để lưu công thức tạo KV/Packshot chuẩn của thương hiệu.</div>`;
      return;
    }

    grid.innerHTML = templates
      .map(
        (tpl, idx) => `
        <article class="bk-tpl-card">
          <div class="bk-tpl-top">
            <div class="bk-tpl-name">${esc(tpl.name)}</div>
            <button type="button" class="text-btn" style="color:#fca5a5;" data-del-tpl="${idx}">Xóa</button>
          </div>
          <div class="bk-tpl-badges">
            <span class="badge">${esc(tpl.category)}</span>
            <span class="badge">${esc(tpl.style)}</span>
            <span class="badge badge-2k">${esc(tpl.aspect)}</span>
          </div>
          <p class="bk-tpl-hint">${esc(tpl.prompt_hint || "Áp dụng nhanh Brand Kit & phong cách này vào Studio.")}</p>
          <div class="bk-tpl-actions">
            <span class="helper-text">Ánh sáng: ${esc(tpl.lighting || "auto")}</span>
            <button type="button" class="btn btn-primary btn-sm" data-use-tpl="${idx}">✦ Dùng trong Studio</button>
          </div>
        </article>`
      )
      .join("");

    grid.querySelectorAll("[data-del-tpl]").forEach((btn) => {
      btn.addEventListener("click", () => {
        agState.draftKit.templates.splice(Number(btn.dataset.delTpl), 1);
        renderTemplatesSection();
      });
    });

    grid.querySelectorAll("[data-use-tpl]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const tpl = agState.draftKit.templates[Number(btn.dataset.useTpl)];
        if (!tpl) return;
        switchWorkspace("studio");
        S().applyBrandTemplateInStudio(tpl, agState.draftKit.id);
        S().showToast(`Đã nạp mẫu "${tpl.name}" kèm Brand Kit "${agState.draftKit.name}" vào Studio!`);
      });
    });
  }

  function collectDraftFromInputs() {
    if (!agState.draftKit) return null;
    const d = agState.draftKit;
    d.name = document.getElementById("bkCanvasName").value.trim() || "Brand Kit mới";
    d.client = document.getElementById("bkCanvasClient").value.trim();
    d.tagline = document.getElementById("bkCanvasTagline").value.trim();
    d.brand_voice = {
      ...(d.brand_voice || {}),
      mission: document.getElementById("bkMissionInput").value.trim(),
      dos: document.getElementById("bkDosInput").value.trim(),
      donts: document.getElementById("bkDontsInput").value.trim(),
    };
    d.tone = d.brand_voice.mission;
    const firstCols = d.palettes?.[0]?.colors || [];
    if (firstCols[0]) d.primary_hex = firstCols[0];
    if (firstCols[1]) d.secondary_hex = firstCols[1];
    if (firstCols[2]) d.accent_hex = firstCols[2];
    if (d.typography?.title?.font) d.headline_font = d.typography.title.font;
    if (d.typography?.body?.font) d.body_font = d.typography.body.font;
    return d;
  }

  async function saveActiveBrandKit({ silent = false } = {}) {
    const payload = collectDraftFromInputs();
    if (!payload) return;
    try {
      const res = await S().apiFetch("/api/brand-kits", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      agState.activeBrandId = res.kit.id;
      markBrandDirty(false);
      if (!silent) {
        S().showToast(`💾 Đã lưu Brand Kit "${res.kit.name}"!`);
      }
      await refreshBrandKits();
    } catch (err) {
      if (!silent) S().showToast(err.message);
    }
  }

  async function uploadAssetToActiveKit(file, role, variant = "") {
    if (!file || !agState.activeBrandId) return;
    if (agState.brandDirty) {
      await saveActiveBrandKit({ silent: true });
    }
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        await S().apiFetch(`/api/brand-kits/${agState.activeBrandId}/assets`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: file.name.replace(/\.[^.]+$/, ""),
            role,
            variant,
            filename: file.name,
            data_base64: reader.result,
          }),
        });
        S().showToast(`Đã tải "${file.name}" vào Brand Kit!`);
        await refreshBrandKits();
      } catch (err) {
        S().showToast(err.message);
      }
    };
    reader.readAsDataURL(file);
  }

  // ==================== AGENCY CREATIVE BOARDS ====================

  function renderBoardTypes() {
    const templates = S().state.meta?.board_templates || {};
    const grid = document.getElementById("boardTypeGrid");
    if (!grid) return;
    const esc = S().escapeHtml;
    grid.innerHTML = Object.values(templates)
      .map(
        (t) => `
        <button type="button" class="board-type-card ${t.id === agState.activeBoardType ? "selected" : ""}" data-btype="${t.id}">
          <span class="board-type-icon">${t.icon}</span>
          <div>
            <div class="board-type-title">${esc(t.label)}</div>
            <div class="board-type-sub">${esc(t.subtitle)}</div>
          </div>
        </button>`
      )
      .join("");

    document.getElementById("boardKvFields").classList.toggle("hidden", agState.activeBoardType !== "creative_board");
    document.getElementById("boardTreatmentFields").classList.toggle("hidden", agState.activeBoardType !== "treatment");

    grid.querySelectorAll(".board-type-card").forEach((btn) => {
      btn.addEventListener("click", () => {
        agState.activeBoardType = btn.dataset.btype;
        const tpl = templates[agState.activeBoardType];
        if (tpl?.default_aspect) {
          document.getElementById("boardAspectSelect").value = tpl.default_aspect;
        }
        renderBoardTypes();
      });
    });
  }

  function populateBoardSelects() {
    const builder = S().state.builder;
    if (!builder) return;
    const esc = S().escapeHtml;
    document.getElementById("boardStyleSelect").innerHTML = builder.styles
      .map((s) => `<option value="${s.id}">${s.icon} ${esc(s.label)}</option>`)
      .join("");
    document.getElementById("boardLightingSelect").innerHTML = builder.lighting
      .map((l) => `<option value="${l.id}">${esc(l.label)}</option>`)
      .join("");
    document.getElementById("boardLightingSelect").value = "morning";
  }

  async function refreshBoards() {
    const data = await S().apiFetch("/api/boards");
    agState.boards = data.boards || [];
    if (!agState.activeBoardId && agState.boards.length) {
      agState.activeBoardId = agState.boards[0].id;
    }
    renderBoardsView();
  }

  function renderBoardsView() {
    const countEl = document.getElementById("boardsCount");
    const picker = document.getElementById("boardSelectDropdown");
    const canvas = document.getElementById("boardCanvas");
    const empty = document.getElementById("boardsEmpty");
    const dlBtn = document.getElementById("downloadBoardSheetBtn");
    const syncBoardBtn = document.getElementById("syncBoardDriveBtn");
    const delBtn = document.getElementById("deleteBoardBtn");
    const esc = S().escapeHtml;

    countEl.textContent = `${agState.boards.length}`;
    if (!agState.boards.length) {
      picker.innerHTML = `<option value="">Chưa có Board nào</option>`;
      canvas.classList.add("hidden");
      empty.classList.remove("hidden");
      dlBtn.classList.add("hidden");
      if (syncBoardBtn) syncBoardBtn.classList.add("hidden");
      delBtn.classList.add("hidden");
      return;
    }

    picker.innerHTML = agState.boards
      .map((b) => `<option value="${b.id}">${esc(b.title)}</option>`)
      .join("");

    let board = agState.boards.find((b) => b.id === agState.activeBoardId) || agState.boards[0];
    agState.activeBoardId = board.id;
    picker.value = board.id;

    empty.classList.add("hidden");
    canvas.classList.remove("hidden");
    delBtn.classList.remove("hidden");
    if (syncBoardBtn) syncBoardBtn.classList.remove("hidden");

    const tpl = S().state.meta?.board_templates?.[board.board_type];
    document.getElementById("activeBoardTypeBadge").textContent = tpl ? `${tpl.icon} ${tpl.label}` : board.board_type;
    document.getElementById("activeBoardBrandBadge").textContent = board.brand_name || `Khung ${board.aspect}`;
    document.getElementById("activeBoardTitle").textContent = board.title;
    document.getElementById("activeBoardBrief").textContent = board.brief;

    document.getElementById("activeBoardSwatches").innerHTML = (board.palette_hexes || [])
      .map(
        (hex) => `
        <div class="swatch-chip">
          <div class="swatch-box" style="background:${esc(hex)}"></div>
          <span class="swatch-code">${esc(hex)}</span>
        </div>`
      )
      .join("");

    if (board.sheet_url) {
      dlBtn.href = `${board.sheet_url}?t=${Date.now()}`;
      dlBtn.classList.remove("hidden");
    } else {
      dlBtn.classList.add("hidden");
    }

    const framesGrid = document.getElementById("boardFramesGrid");
    framesGrid.innerHTML = (board.frames || [])
      .map(
        (f) => `
        <article class="board-frame-card">
          <div class="board-frame-media">
            ${
              f.image_url
                ? `<img src="${f.image_url}" alt="${esc(f.title)}" loading="lazy" />`
                : `<div class="frame-placeholder">${f.status === "running" ? "✦ Đang vẽ khung này..." : "⏳ Đang chờ tới lượt..."}</div>`
            }
          </div>
          <div class="board-frame-body">
            <div class="frame-head-row">
              <span class="frame-title">${esc(f.title)}</span>
              <div style="display:flex;align-items:center;gap:6px;">
                ${
                  f.file_path && f.image_url
                    ? `<button type="button" class="card-quick-layers" data-board-split-path="${esc(f.file_path)}" data-board-split-url="${esc(f.image_url)}" data-board-split-name="${esc(f.title)}">🧱 Tách Layer</button>`
                    : ""
                }
                <span class="badge">${esc(f.camera_note || board.aspect)}</span>
              </div>
            </div>
            <input
              type="text"
              class="frame-note-input"
              value="${esc(f.director_note || "")}"
              placeholder="Ghi chú Art Director / Camera..."
              data-board-id="${board.id}"
              data-slot-id="${f.slot_id}"
            />
          </div>
        </article>`
      )
      .join("");

    framesGrid.querySelectorAll("[data-board-split-path]").forEach((btn) => {
      btn.addEventListener("click", () => {
        switchWorkspace("typography");
        switchTypoSubTab("layers");
        selectLayerSource(
          {
            kind: "board",
            id: `board:${btn.dataset.boardSplitPath}`,
            file_path: btn.dataset.boardSplitPath,
            url: btn.dataset.boardSplitUrl,
            name: btn.dataset.boardSplitName || "Khung hình Board",
            meta: "Khung hình từ Creative Board",
          },
          { showStaging: true }
        );
      });
    });

    framesGrid.querySelectorAll(".frame-note-input").forEach((inp) => {
      inp.addEventListener("change", async () => {
        try {
          await S().apiFetch(`/api/boards/${inp.dataset.boardId}/frames/${inp.dataset.slotId}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ director_note: inp.value }),
          });
          S().showToast("Đã cập nhật ghi chú & làm mới bảng Board 2K.");
          await refreshBoards();
        } catch (err) {
          S().showToast(err.message);
        }
      });
    });
  }

  // ==================== TYPOGRAPHY LIVE SVG EDITOR & RGBA LAYERS ====================

  function switchTypoSubTab(sub) {
    agState.typoSubTab = sub;
    document.querySelectorAll(".typo-subtab").forEach((b) => b.classList.toggle("active", b.dataset.sub === sub));
    document.getElementById("svgGenerateForm").classList.toggle("hidden", sub !== "svg");
    document.getElementById("layersDecomposeForm").classList.toggle("hidden", sub !== "layers");
    if (sub === "layers") {
      populateLayerSourceDropdown();
      if (agState.selectedLayerSource) {
        renderLayerStagingPreview();
      } else if (agState.layerSets.length) {
        if (!agState.activeLayerSetId) agState.activeLayerSetId = agState.layerSets[0].id;
        renderLayerSetWorkspace(agState.activeLayerSetId);
      } else {
        // Auto-select newest gallery image so user immediately sees visual preview + button
        const firstImg = (S().state.gallery || [])[0];
        if (firstImg) {
          selectLayerSource(
            {
              kind: "gallery",
              id: firstImg.id,
              url: firstImg.url,
              name: firstImg.subject || firstImg.prompt || "Ảnh Studio",
              meta: `${firstImg.width || 0}×${firstImg.height || 0} · ${(firstImg.scale || "1k").toUpperCase()}`,
            },
            { showStaging: true }
          );
        }
      }
    } else if (sub === "svg") {
      document.getElementById("layerStagingCard")?.classList.add("hidden");
      if (agState.svgs.length) {
        if (!agState.activeSvgId) agState.activeSvgId = agState.svgs[0].id;
        loadSvgIntoEditor(agState.activeSvgId);
      }
    }
  }

  function renderLayerStagingPreview() {
    const src = agState.selectedLayerSource;
    const card = document.getElementById("layerStagingCard");
    const chip = document.getElementById("layerSelectedSummary");
    const submitBtn = document.getElementById("layersSubmitBtn");
    if (!src) {
      if (card) card.classList.add("hidden");
      if (chip) chip.classList.add("hidden");
      if (submitBtn) submitBtn.disabled = false;
      return;
    }

    if (chip) {
      chip.classList.remove("hidden");
      document.getElementById("layerSelectedThumb").src = src.url;
      document.getElementById("layerSelectedName").textContent = src.name;
      document.getElementById("layerSelectedSource").textContent = src.meta || "Đã sẵn sàng tách Layer";
    }

    if (card && agState.typoSubTab === "layers") {
      document.getElementById("typoEmpty")?.classList.add("hidden");
      document.getElementById("svgEditorWorkspace")?.classList.add("hidden");
      document.getElementById("layersResultWorkspace")?.classList.add("hidden");
      card.classList.remove("hidden");
      document.getElementById("layerStagingImg").src = src.url;
      document.getElementById("layerStagingTitle").textContent = src.name;
      document.getElementById("layerStagingSub").textContent =
        `${src.meta || "Ảnh nguồn"} — Bấm nút bên dưới để AI tự tách nền, chủ thể và các phần tử nổi thành 3–6 file PNG nền trong suốt (RGBA).`;
      document.getElementById("layerStagingBadge").textContent =
        src.kind === "upload" ? `Ảnh từ ${deviceLabel()}` : src.kind === "board" ? "Ảnh từ Board" : "Ảnh từ Studio";
    }
  }

  function selectLayerSource(src, { showStaging = true } = {}) {
    agState.selectedLayerSource = src;
    const sel = document.getElementById("layerSourceSelect");
    if (sel) {
      sel.value = src && src.kind === "gallery" ? src.id : "";
    }
    populateLayerSourceDropdown();
    if (showStaging) {
      renderLayerStagingPreview();
    }
  }

  function populateLayerSourceDropdown() {
    const sel = document.getElementById("layerSourceSelect");
    const grid = document.getElementById("layerGalleryPickerGrid");
    const countBadge = document.getElementById("layerGalleryCount");
    const esc = S().escapeHtml;
    const items = S().state.gallery || [];

    if (sel) {
      const cur = agState.selectedLayerSource?.kind === "gallery" ? agState.selectedLayerSource.id : sel.value;
      sel.innerHTML =
        `<option value="">-- Chọn 1 ảnh đã tạo --</option>` +
        items
          .map((img) => `<option value="${img.id}">${esc((img.subject || img.prompt).slice(0, 60))} (${img.scale.toUpperCase()})</option>`)
          .join("");
      if (cur) sel.value = cur;
    }

    if (countBadge) countBadge.textContent = `${items.length} ảnh`;
    if (!grid) return;

    if (!items.length) {
      grid.innerHTML = `<p class="helper-text" style="grid-column:1/-1;margin:4px 0;">Chưa có ảnh nào trong Studio — hãy kéo thả ảnh từ ${deviceLabel()} vào khung phía trên!</p>`;
      return;
    }

    const activeId = agState.selectedLayerSource?.kind === "gallery" ? agState.selectedLayerSource.id : "";
    grid.innerHTML = items
      .slice(0, 18)
      .map((img) => {
        const title = img.subject || img.prompt || "Ảnh Studio";
        const isSel = img.id === activeId;
        return `
          <button type="button" class="layer-thumb-item ${isSel ? "selected" : ""}" data-pick-layer-img="${img.id}" title="${esc(title)}">
            <img src="${img.url}" alt="${esc(title)}" loading="lazy" />
            ${isSel ? `<span class="layer-thumb-check">✓</span>` : ""}
            <span class="layer-thumb-cap">${esc(title.slice(0, 22))}</span>
          </button>`;
      })
      .join("");

    grid.querySelectorAll("[data-pick-layer-img]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const img = items.find((x) => x.id === btn.dataset.pickLayerImg);
        if (!img) return;
        selectLayerSource(
          {
            kind: "gallery",
            id: img.id,
            url: img.url,
            name: img.subject || img.prompt || "Ảnh Studio",
            meta: `${img.width || 0}×${img.height || 0} · ${(img.scale || "1k").toUpperCase()}`,
          },
          { showStaging: true }
        );
      });
    });
  }

  function renderTypoProgressPanel(jobs) {
    const panel = document.getElementById("typoProgressPanel");
    if (!panel) return;
    const esc = S().escapeHtml;
    const relevant = (jobs || []).filter((j) => j.kind === "layers" || j.kind === "svg");
    const active = relevant.find((j) => j.status === "running" || j.status === "queued");
    const recentError = !active
      ? relevant.find((j) => j.status === "error" && (!agState.activeTypoJobId || j.id === agState.activeTypoJobId))
      : null;

    // Update submit button busy state while a layer job is running
    const busyLayers = relevant.some((j) => j.kind === "layers" && (j.status === "running" || j.status === "queued"));
    for (const id of ["layersSubmitBtn", "layerStagingRunBtn", "layerStagingBigRunBtn"]) {
      const b = document.getElementById(id);
      if (b) {
        b.disabled = busyLayers;
        if (busyLayers && !b.dataset.origLabel) b.dataset.origLabel = b.textContent;
        if (busyLayers) {
          b.textContent = "⏳ Đang tách Layer PNG...";
        } else if (b.dataset.origLabel) {
          b.textContent = b.dataset.origLabel;
        }
      }
    }

    if (active) {
      agState.activeTypoJobId = active.id;
      panel.classList.remove("hidden", "is-error");
      const pct = Math.max(8, active.progress || 10);
      panel.innerHTML = `
        <div class="typo-progress-top">
          <span>⏳ ${esc(active.display_title || (active.kind === "layers" ? "Đang tách Layer PNG (RGBA)" : "Đang tạo Layered SVG"))}</span>
          <span class="badge badge-2k">${pct}%</span>
        </div>
        <div class="typo-progress-stage">${esc(active.stage || "Đang xử lý...")}</div>
        <div class="progress-track">
          <div class="progress-bar" style="width:${pct}%"></div>
        </div>`;
      return;
    }

    if (recentError) {
      panel.classList.remove("hidden");
      panel.classList.add("is-error");
      const errMsg = recentError.hint || recentError.error || "Có lỗi xảy ra khi xử lý.";
      const isLayerRefusal =
        recentError.kind === "layers" &&
        /headed|refused|cooldown|chạy ngầm/i.test(`${recentError.error || ""} ${recentError.hint || ""}`);
      const recoveryBtns = isLayerRefusal
        ? `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:4px;">
             <button type="button" class="btn btn-primary btn-sm" id="retryLayerHeadedBtn">🪟 Thử lại (Mở trình duyệt)</button>
             <button type="button" class="btn btn-secondary btn-sm" id="retryLayerOfflineBtn">⚡ Tách nhanh Offline ngay</button>
           </div>`
        : "";
      panel.innerHTML = `
        <div class="typo-progress-top">
          <span>⚠️ Tác vụ không thành công: ${esc(recentError.display_title || "Tách Layer")}</span>
          <button type="button" class="btn btn-ghost btn-sm" id="dismissTypoErrBtn">Đóng</button>
        </div>
        <div class="typo-progress-stage" style="color:#fca5a5;">${esc(errMsg)}</div>
        ${recoveryBtns}`;
      const dismiss = document.getElementById("dismissTypoErrBtn");
      if (dismiss) {
        dismiss.addEventListener("click", () => {
          agState.activeTypoJobId = null;
          panel.classList.add("hidden");
        });
      }
      document.getElementById("retryLayerHeadedBtn")?.addEventListener("click", () => {
        submitLayerDecompose({ visibilityOverride: "headed", engineOverride: "flow" });
      });
      document.getElementById("retryLayerOfflineBtn")?.addEventListener("click", () => {
        const engSel = document.getElementById("layerEngineSelect");
        if (engSel) engSel.value = "local";
        submitLayerDecompose({ engineOverride: "local" });
      });
      return;
    }

    panel.classList.add("hidden");
  }

  async function refreshTypography({ preferLatest = false } = {}) {
    const prevLayerIds = new Set(agState.layerSets.map((s) => s.id));
    const prevSvgIds = new Set(agState.svgs.map((s) => s.id));
    const [svgData, layerData] = await Promise.all([
      S().apiFetch("/api/typography/svgs"),
      S().apiFetch("/api/typography/layers"),
    ]);
    agState.svgs = svgData.svgs || [];
    agState.layerSets = layerData.layer_sets || [];
    renderTypoHistory();

    const newestLayer = agState.layerSets.find((s) => !prevLayerIds.has(s.id));
    const newestSvg = agState.svgs.find((s) => !prevSvgIds.has(s.id));

    if (newestLayer && (preferLatest || agState.typoSubTab === "layers")) {
      agState.activeLayerSetId = newestLayer.id;
      agState.activeTypoJobId = null;
      renderLayerSetWorkspace(newestLayer.id);
      renderTypoHistory();
      return;
    }
    if (newestSvg && (preferLatest || agState.typoSubTab === "svg")) {
      agState.activeSvgId = newestSvg.id;
      agState.activeTypoJobId = null;
      await loadSvgIntoEditor(newestSvg.id);
      renderTypoHistory();
      return;
    }

    if (agState.typoSubTab === "svg" && agState.svgs.length) {
      if (!agState.activeSvgId || !agState.svgs.some((s) => s.id === agState.activeSvgId)) {
        agState.activeSvgId = agState.svgs[0].id;
      }
      await loadSvgIntoEditor(agState.activeSvgId);
    } else if (agState.typoSubTab === "layers") {
      if (agState.activeLayerSetId && agState.layerSets.some((s) => s.id === agState.activeLayerSetId)) {
        renderLayerSetWorkspace(agState.activeLayerSetId);
      } else if (agState.selectedLayerSource) {
        renderLayerStagingPreview();
      } else if (agState.layerSets.length) {
        agState.activeLayerSetId = agState.layerSets[0].id;
        renderLayerSetWorkspace(agState.activeLayerSetId);
      }
    }
  }

  async function deleteLayerSetById(setId) {
    if (!setId) return;
    try {
      await S().apiFetch(`/api/typography/layers/${encodeURIComponent(setId)}`, { method: "DELETE" });
      agState.layerSets = agState.layerSets.filter((s) => s.id !== setId);
      if (agState.activeLayerSetId === setId) {
        agState.activeLayerSetId = agState.layerSets[0]?.id || "";
        const delBtn = document.getElementById("deleteLayerSetBtn");
        if (delBtn) {
          delBtn.dataset.confirmArmed = "";
          delBtn.textContent = "Xoá";
        }
        if (agState.activeLayerSetId) {
          renderLayerSetWorkspace(agState.activeLayerSetId);
        } else {
          document.getElementById("layersResultWorkspace")?.classList.add("hidden");
          if (agState.selectedLayerSource && agState.typoSubTab === "layers") {
            renderLayerStagingPreview();
          } else if (agState.svgs.length) {
            agState.activeSvgId = agState.svgs[0].id;
            await loadSvgIntoEditor(agState.activeSvgId);
          } else {
            document.getElementById("typoEmpty")?.classList.remove("hidden");
          }
        }
      }
      renderTypoHistory();
      S().showToast("Đã xoá bộ Layer RGBA.");
    } catch (err) {
      S().showToast(err.message);
    }
  }

  function renderTypoHistory() {
    const list = document.getElementById("svgHistoryList");
    if (!list) return;
    const esc = S().escapeHtml;
    const items = [
      ...agState.svgs.map((s) => ({ kind: "svg", id: s.id, title: `🔤 ${s.title}`, badge: s.aspect })),
      ...agState.layerSets.map((l) => ({ kind: "layers", id: l.id, title: `🧱 ${l.label || "Tách lớp"}`, badge: `${(l.layers || []).length} lớp` })),
    ];

    if (!items.length) {
      list.innerHTML = `<p class="helper-text">Chưa có thiết kế SVG hay bộ Layer nào.</p>`;
      return;
    }

    list.innerHTML = items
      .map((it) => {
        const isActive =
          (it.kind === "svg" && it.id === agState.activeSvgId) ||
          (it.kind === "layers" && it.id === agState.activeLayerSetId);
        if (it.kind === "svg") {
          return `
        <button type="button" class="compact-item ${isActive ? "active" : ""}" data-typo-kind="svg" data-typo-id="${esc(it.id)}">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(it.title)}</span>
          <span class="badge">${esc(it.badge)}</span>
        </button>`;
        }
        return `
        <div class="compact-item ${isActive ? "active" : ""}" role="button" tabindex="0" data-typo-kind="layers" data-typo-id="${esc(it.id)}">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1;min-width:0;">${esc(it.title)}</span>
          <span style="display:flex;align-items:center;gap:4px;flex-shrink:0;">
            <span class="badge">${esc(it.badge)}</span>
            <button type="button" class="layer-mini-btn" data-del-layer-set="${esc(it.id)}" title="Xoá bộ Layer RGBA" aria-label="Xoá bộ Layer RGBA" style="color:#fca5a5;">✕</button>
          </span>
        </div>`;
      })
      .join("");

    list.querySelectorAll(".compact-item").forEach((el) => {
      const openItem = async () => {
        if (el.dataset.typoKind === "svg") {
          agState.activeSvgId = el.dataset.typoId;
          await loadSvgIntoEditor(agState.activeSvgId);
        } else {
          agState.activeLayerSetId = el.dataset.typoId;
          renderLayerSetWorkspace(agState.activeLayerSetId);
        }
        renderTypoHistory();
      };
      el.addEventListener("click", openItem);
      if (el.tagName !== "BUTTON") {
        el.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openItem();
          }
        });
      }
    });

    list.querySelectorAll("[data-del-layer-set]").forEach((btn) => {
      let timer = null;
      btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const setId = btn.dataset.delLayerSet;
        if (!setId) return;
        if (btn.dataset.confirmArmed !== setId) {
          btn.dataset.confirmArmed = setId;
          btn.textContent = "Xoá?";
          clearTimeout(timer);
          timer = setTimeout(() => {
            btn.dataset.confirmArmed = "";
            btn.textContent = "✕";
          }, 4000);
          return;
        }
        clearTimeout(timer);
        btn.disabled = true;
        await deleteLayerSetById(setId);
        btn.disabled = false;
      });
    });
  }

  async function loadSvgIntoEditor(designId) {
    const rec = agState.svgs.find((s) => s.id === designId);
    if (!rec) return;
    document.getElementById("typoEmpty").classList.add("hidden");
    document.getElementById("layersResultWorkspace").classList.add("hidden");
    document.getElementById("layerStagingCard")?.classList.add("hidden");
    document.getElementById("svgEditorWorkspace").classList.remove("hidden");

    document.getElementById("activeSvgTitle").textContent = rec.title;
    const dl = document.getElementById("downloadSvgBtn");
    dl.href = `${rec.svg_url}?t=${Date.now()}`;
    dl.download = `${rec.svg_path.split("/").pop()}`;

    const res = await fetch(`/api/typography/svgs/${designId}/content`);
    const xml = await res.text();
    const stage = document.getElementById("svgLiveStage");
    stage.innerHTML = xml;
    agState.activeTextEl = null;

    bindSvgStageInteractions();
  }

  function rgbOrHexToHex(val) {
    if (!val) return "#ffffff";
    if (val.startsWith("#") && val.length === 7) return val;
    if (val.startsWith("#") && val.length === 4) {
      return "#" + val[1] + val[1] + val[2] + val[2] + val[3] + val[3];
    }
    return "#ffffff";
  }

  function bindSvgStageInteractions() {
    const stage = document.getElementById("svgLiveStage");
    const svgEl = stage.querySelector("svg");
    if (!svgEl) return;

    const textEls = Array.from(svgEl.querySelectorAll("text"));
    const pillsWrap = document.getElementById("svgTextList");
    const esc = S().escapeHtml;

    const selectTextNode = (tEl, idx) => {
      textEls.forEach((n) => n.classList.remove("svg-text-selected"));
      tEl.classList.add("svg-text-selected");
      agState.activeTextEl = tEl;
      pillsWrap.querySelectorAll(".text-node-pill").forEach((p, i) => p.classList.toggle("active", i === idx));

      const ctrl = document.getElementById("svgTextControls");
      ctrl.classList.remove("hidden");
      document.getElementById("editTextContent").value = tEl.textContent || "";
      const fsize = parseFloat(tEl.getAttribute("font-size") || "48");
      document.getElementById("editTextSize").value = Math.round(fsize);
      document.getElementById("editTextSizeVal").textContent = Math.round(fsize);
      document.getElementById("editTextColor").value = rgbOrHexToHex(tEl.getAttribute("fill"));
      document.getElementById("editTextX").value = Math.round(parseFloat(tEl.getAttribute("x") || "0"));
      document.getElementById("editTextY").value = Math.round(parseFloat(tEl.getAttribute("y") || "0"));
    };

    pillsWrap.innerHTML = textEls
      .map(
        (t, idx) =>
          `<button type="button" class="text-node-pill" data-tidx="${idx}">${esc((t.textContent || `Text ${idx + 1}`).slice(0, 22))}</button>`
      )
      .join("");

    textEls.forEach((tEl, idx) => {
      tEl.addEventListener("click", (e) => {
        e.stopPropagation();
        selectTextNode(tEl, idx);
      });
    });

    pillsWrap.querySelectorAll(".text-node-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.tidx);
        selectTextNode(textEls[idx], idx);
      });
    });

    if (textEls.length) {
      selectTextNode(textEls[0], 0);
    } else {
      document.getElementById("svgTextControls").classList.add("hidden");
    }

    renderSvgLayerStack(svgEl);
  }

  function renderSvgLayerStack(svgEl) {
    const stackWrap = document.getElementById("svgLayerStack");
    const groups = Array.from(svgEl.children).filter((el) => el.tagName.toLowerCase() === "g");
    const esc = S().escapeHtml;

    // Show top-most layer first (standard Figma/Photoshop order)
    const reversed = [...groups].reverse();
    stackWrap.innerHTML = reversed
      .map((g, visualIdx) => {
        const name = g.getAttribute("data-layer-name") || g.getAttribute("id") || `Layer ${groups.length - visualIdx}`;
        const hidden = g.getAttribute("visibility") === "hidden";
        return `
          <div class="layer-row">
            <span style="opacity:${hidden ? 0.45 : 1};">${esc(name)}</span>
            <div class="layer-row-actions">
              <button type="button" class="layer-mini-btn" data-lmove="up" data-lid="${esc(g.id)}" title="Đưa lên trên">▲</button>
              <button type="button" class="layer-mini-btn" data-lmove="down" data-lid="${esc(g.id)}" title="Đưa xuống dưới">▼</button>
              <button type="button" class="layer-mini-btn" data-ltoggle="${esc(g.id)}" title="Ẩn / Hiện">${hidden ? "🚫" : "👁"}</button>
            </div>
          </div>`;
      })
      .join("");

    stackWrap.querySelectorAll("[data-lmove]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = svgEl.querySelector(`#${CSS.escape(btn.dataset.lid)}`);
        if (!g) return;
        if (btn.dataset.lmove === "up" && g.nextElementSibling) {
          svgEl.insertBefore(g.nextElementSibling, g);
        } else if (btn.dataset.lmove === "down" && g.previousElementSibling && g.previousElementSibling.tagName.toLowerCase() === "g") {
          svgEl.insertBefore(g, g.previousElementSibling);
        }
        renderSvgLayerStack(svgEl);
      });
    });

    stackWrap.querySelectorAll("[data-ltoggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = svgEl.querySelector(`#${CSS.escape(btn.dataset.ltoggle)}`);
        if (!g) return;
        const hidden = g.getAttribute("visibility") === "hidden";
        g.setAttribute("visibility", hidden ? "visible" : "hidden");
        renderSvgLayerStack(svgEl);
      });
    });
  }

  function renderLayerSetWorkspace(setId) {
    const lset = agState.layerSets.find((s) => s.id === setId);
    if (!lset) return;
    document.getElementById("typoEmpty").classList.add("hidden");
    document.getElementById("svgEditorWorkspace").classList.add("hidden");
    document.getElementById("layerStagingCard")?.classList.add("hidden");
    document.getElementById("layersResultWorkspace").classList.remove("hidden");

    document.getElementById("activeLayersTitle").textContent = `Các Layer RGBA · ${lset.label || "Ảnh"}`;
    const subEl = document.getElementById("activeLayersSubtitle");
    if (subEl) {
      subEl.textContent = `${(lset.layers || []).length} lớp PNG nền trong suốt sẵn sàng kéo vào Figma / Photoshop`;
    }
    const srcThumb = document.getElementById("activeLayersSourceThumb");
    if (srcThumb) {
      if (lset.source_url) {
        srcThumb.src = lset.source_url;
        srcThumb.classList.remove("hidden");
      } else {
        srcThumb.classList.add("hidden");
      }
    }
    document.getElementById("downloadLayersZipBtn").href = `/api/typography/layers/${lset.id}/zip`;

    const esc = S().escapeHtml;
    document.getElementById("layersGrid").innerHTML = (lset.layers || [])
      .map(
        (layer) => `
        <article class="rgba-card">
          <div class="rgba-preview">
            <img src="${layer.url}" alt="${esc(layer.label)}" />
          </div>
          <div class="rgba-body">
            <div>
              <div class="frame-title">${esc(layer.label)}</div>
              <div class="helper-text">${layer.width || 0}×${layer.height || 0} PNG</div>
            </div>
            <a class="btn btn-ghost btn-sm" href="${layer.url}" download>⬇ PNG</a>
          </div>
        </article>`
      )
      .join("");
  }

  function wireAgencyEvents() {
    document.querySelectorAll(".ws-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchWorkspace(btn.dataset.ws));
    });

    // Studio Brand Kit selector
    document.getElementById("studioBrandSelect").addEventListener("change", (e) => {
      agState.selectedStudioBrandId = e.target.value;
      agState.selectedStudioRefIds.clear();
      renderStudioRefChips();
    });

    // Board Brand Kit selector auto-syncs HEX color pickers
    document.getElementById("boardBrandSelect").addEventListener("change", (e) => {
      const kit = agState.brandKits.find((k) => k.id === e.target.value);
      if (kit) {
        document.getElementById("boardHex1").value = kit.primary_hex;
        document.getElementById("boardHex2").value = kit.secondary_hex;
        document.getElementById("boardHex3").value = kit.accent_hex;
      }
    });

    // Board Generate Form
    document.getElementById("boardForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("boardSubmitBtn");
      btn.disabled = true;
      try {
        const settings = S().getSettingsPayload();
        const res = await S().apiFetch("/api/boards/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            board_type: agState.activeBoardType,
            title: document.getElementById("boardTitleInput").value.trim(),
            brief: document.getElementById("boardBriefInput").value.trim(),
            brand_kit_id: document.getElementById("boardBrandSelect").value || null,
            palette_hexes: [
              document.getElementById("boardHex1").value,
              document.getElementById("boardHex2").value,
              document.getElementById("boardHex3").value,
            ],
            style: document.getElementById("boardStyleSelect").value,
            lighting: document.getElementById("boardLightingSelect").value,
            aspect: document.getElementById("boardAspectSelect").value,
            headline: document.getElementById("boardHeadlineInput").value.trim(),
            safe_zone: document.getElementById("boardSafeZoneSelect").value,
            talent_desc: document.getElementById("boardTalentInput").value.trim(),
            upscale: document.getElementById("boardUpscaleSelect").value,
            ...settings,
          }),
        });
        agState.activeBoardId = res.board.id;
        S().showToast("Đang tạo trọn bộ 4 khung Board đồng bộ Visual DNA...");
        await Promise.all([refreshBoards(), S().refreshJobs()]);
      } catch (err) {
        S().showToast(err.message);
      } finally {
        btn.disabled = false;
      }
    });

    document.getElementById("boardSelectDropdown").addEventListener("change", (e) => {
      agState.activeBoardId = e.target.value;
      renderBoardsView();
    });

    document.getElementById("deleteBoardBtn").addEventListener("click", async () => {
      if (!agState.activeBoardId) return;
      await S().apiFetch(`/api/boards/${agState.activeBoardId}`, { method: "DELETE" });
      agState.activeBoardId = "";
      S().showToast("Đã xóa Board.");
      await refreshBoards();
    });

    // Typography Sub-tabs (SVG vs Layers)
    document.querySelectorAll(".typo-subtab").forEach((btn) => {
      btn.addEventListener("click", () => switchTypoSubTab(btn.dataset.sub));
    });

    document.getElementById("svgBrandSelect").addEventListener("change", (e) => {
      const kit = agState.brandKits.find((k) => k.id === e.target.value);
      if (kit?.headline_font) {
        const fontSel = document.getElementById("svgFontSelect");
        if ([...fontSel.options].some((o) => o.value === kit.headline_font)) {
          fontSel.value = kit.headline_font;
        }
      }
    });

    document.getElementById("svgGenerateForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = document.getElementById("svgSubmitBtn");
      btn.disabled = true;
      try {
        const settings = S().getSettingsPayload();
        await S().apiFetch("/api/typography/svg", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: document.getElementById("svgHeadlineInput").value.trim(),
            headline: document.getElementById("svgHeadlineInput").value.trim(),
            subheadline: document.getElementById("svgSubheadlineInput").value.trim(),
            cta_text: document.getElementById("svgCtaInput").value.trim(),
            prompt: document.getElementById("svgPromptInput").value.trim(),
            font_family: document.getElementById("svgFontSelect").value,
            aspect: document.getElementById("svgAspectSelect").value,
            brand_kit_id: document.getElementById("svgBrandSelect").value || null,
            ...settings,
          }),
        });
        S().showToast("Đang tạo thiết kế Layered SVG chữ sống...");
        await S().refreshJobs();
      } catch (err) {
        S().showToast(err.message);
      } finally {
        btn.disabled = false;
      }
    });

    // Layer Decomposition: Mac image upload + drag-drop + staging CTA buttons
    const layerUploadIn = document.getElementById("layerUploadInput");
    const layerDropzone = document.getElementById("layerUploadDropzone");
    const handleLayerUploadFile = (file) => {
      if (!file || !file.type.startsWith("image/")) {
        S().showToast("Vui lòng chọn tệp ảnh PNG, JPG hoặc WebP.");
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        selectLayerSource(
          {
            kind: "upload",
            id: `upload:${Date.now()}`,
            url: reader.result,
            base64: reader.result,
            filename: file.name,
            name: file.name.replace(/\.[^.]+$/, ""),
            meta: `Ảnh tải lên (${S().formatBytes(file.size)})`,
          },
          { showStaging: true }
        );
        S().showToast(`📤 Đã chọn ảnh "${file.name}" — bấm Tách Layer để bắt đầu!`);
      };
      reader.readAsDataURL(file);
    };

    if (layerUploadIn) {
      layerUploadIn.addEventListener("change", () => {
        if (layerUploadIn.files?.[0]) handleLayerUploadFile(layerUploadIn.files[0]);
        layerUploadIn.value = "";
      });
    }
    if (layerDropzone && layerUploadIn) {
      layerDropzone.addEventListener("click", () => layerUploadIn.click());
      layerDropzone.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          layerUploadIn.click();
        }
      });
      layerDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        layerDropzone.classList.add("dragover");
      });
      layerDropzone.addEventListener("dragleave", () => layerDropzone.classList.remove("dragover"));
      layerDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        layerDropzone.classList.remove("dragover");
        if (e.dataTransfer?.files?.[0]) handleLayerUploadFile(e.dataTransfer.files[0]);
      });
    }

    const layerClearBtn = document.getElementById("layerClearSourceBtn");
    if (layerClearBtn) {
      layerClearBtn.addEventListener("click", () => {
        agState.selectedLayerSource = null;
        renderLayerStagingPreview();
        populateLayerSourceDropdown();
      });
    }

    const layerPickAnotherBtn = document.getElementById("layerPickAnotherBtn");
    if (layerPickAnotherBtn) {
      layerPickAnotherBtn.addEventListener("click", () => {
        if (agState.selectedLayerSource) {
          renderLayerStagingPreview();
        } else {
          layerUploadIn?.click();
        }
      });
    }

    let deleteLayerConfirmTimer = null;
    const deleteLayerBtn = document.getElementById("deleteLayerSetBtn");
    if (deleteLayerBtn) {
      deleteLayerBtn.addEventListener("click", async () => {
        const setId = agState.activeLayerSetId;
        if (!setId) return;
        if (deleteLayerBtn.dataset.confirmArmed !== setId) {
          deleteLayerBtn.dataset.confirmArmed = setId;
          deleteLayerBtn.textContent = "⚠️ Xác nhận xoá?";
          clearTimeout(deleteLayerConfirmTimer);
          deleteLayerConfirmTimer = setTimeout(() => {
            deleteLayerBtn.dataset.confirmArmed = "";
            deleteLayerBtn.textContent = "Xoá";
          }, 4000);
          return;
        }
        clearTimeout(deleteLayerConfirmTimer);
        deleteLayerBtn.dataset.confirmArmed = "";
        deleteLayerBtn.textContent = "Xoá";
        deleteLayerBtn.disabled = true;
        await deleteLayerSetById(setId);
        deleteLayerBtn.disabled = false;
      });
    }

    document.getElementById("layersDecomposeForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await submitLayerDecompose();
    });
    document.getElementById("layerStagingRunBtn")?.addEventListener("click", () => submitLayerDecompose());
    document.getElementById("layerStagingBigRunBtn")?.addEventListener("click", () => submitLayerDecompose());

    // Live SVG text editing inputs
    document.getElementById("editTextContent").addEventListener("input", (e) => {
      if (!agState.activeTextEl) return;
      agState.activeTextEl.textContent = e.target.value;
    });
    document.getElementById("editTextFont").addEventListener("change", (e) => {
      if (!agState.activeTextEl) return;
      agState.activeTextEl.setAttribute("font-family", e.target.value);
    });
    document.getElementById("editTextColor").addEventListener("input", (e) => {
      if (!agState.activeTextEl) return;
      agState.activeTextEl.setAttribute("fill", e.target.value);
    });
    document.getElementById("editTextSize").addEventListener("input", (e) => {
      if (!agState.activeTextEl) return;
      agState.activeTextEl.setAttribute("font-size", e.target.value);
      document.getElementById("editTextSizeVal").textContent = e.target.value;
    });
    document.getElementById("editTextX").addEventListener("input", (e) => {
      if (!agState.activeTextEl) return;
      agState.activeTextEl.setAttribute("x", e.target.value);
    });
    document.getElementById("editTextY").addEventListener("input", (e) => {
      if (!agState.activeTextEl) return;
      agState.activeTextEl.setAttribute("y", e.target.value);
    });

    document.getElementById("saveSvgBtn").addEventListener("click", async () => {
      const svgEl = document.querySelector("#svgLiveStage svg");
      if (!svgEl || !agState.activeSvgId) return;
      // Strip temporary selection class before serializing
      svgEl.querySelectorAll(".svg-text-selected").forEach((el) => el.classList.remove("svg-text-selected"));
      const serialized = new XMLSerializer().serializeToString(svgEl);
      try {
        await S().apiFetch(`/api/typography/svgs/${agState.activeSvgId}/content`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ svg_xml: serialized }),
        });
        S().showToast("Đã lưu chỉnh sửa chữ sống vào file .SVG!");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    document.getElementById("exportPptxBtn").addEventListener("click", async () => {
      if (!agState.activeSvgId) return;
      try {
        const res = await S().apiFetch(`/api/typography/svgs/${agState.activeSvgId}/export-pptx`, { method: "POST" });
        S().showToast("Đã xuất Pitch Deck .PPTX thành công!");
        window.open(res.pptx_url, "_blank");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    // ---- Google Drive Sync Actions (Topbar, Boards, SVG, Brand Kit, Settings) ----
    const driveChip = document.getElementById("driveChip");
    if (driveChip) driveChip.addEventListener("click", () => S().openDriveSettings());

    const bkOpenDriveBtn = document.getElementById("bkOpenDriveSettingsBtn");
    if (bkOpenDriveBtn) bkOpenDriveBtn.addEventListener("click", () => S().openDriveSettings());

    const bkQuickSyncAll = document.getElementById("bkDriveSyncAllQuickBtn");
    if (bkQuickSyncAll) bkQuickSyncAll.addEventListener("click", syncAllToDrive);

    const syncBoardBtn = document.getElementById("syncBoardDriveBtn");
    if (syncBoardBtn) {
      syncBoardBtn.addEventListener("click", async () => {
        if (!agState.activeBoardId) return;
        syncBoardBtn.disabled = true;
        try {
          const res = await S().apiFetch(`/api/drive/sync/board/${agState.activeBoardId}`, { method: "POST" });
          S().showToast(`☁️ Đã lưu bảng Board 2K vào Google Drive: ${res.synced?.destination || "My Drive"}`);
          await refreshDriveStatus();
        } catch (err) {
          S().showToast(err.message);
        } finally {
          syncBoardBtn.disabled = false;
        }
      });
    }

    const syncSvgBtn = document.getElementById("syncSvgDriveBtn");
    if (syncSvgBtn) {
      syncSvgBtn.addEventListener("click", async () => {
        if (!agState.activeSvgId) return;
        syncSvgBtn.disabled = true;
        try {
          const res = await S().apiFetch(`/api/drive/sync/svg/${agState.activeSvgId}`, { method: "POST" });
          S().showToast(`☁️ Đã lưu thiết kế SVG vào Google Drive: ${res.synced?.destination || "My Drive"}`);
          await refreshDriveStatus();
        } catch (err) {
          S().showToast(err.message);
        } finally {
          syncSvgBtn.disabled = false;
        }
      });
    }

    const driveAutoSw = document.getElementById("driveAutoSyncSwitch");
    if (driveAutoSw) {
      driveAutoSw.addEventListener("change", () => saveDriveConfig());
    }
    const driveMountSel = document.getElementById("driveMountSelect");
    if (driveMountSel) {
      driveMountSel.addEventListener("change", () => {
        document.getElementById("driveCustomPathInput").value = driveMountSel.value;
      });
    }
    const driveSaveBtn = document.getElementById("driveSaveConfigBtn");
    if (driveSaveBtn) driveSaveBtn.addEventListener("click", () => saveDriveConfig());

    const driveSyncAllBtn = document.getElementById("driveSyncAllBtn");
    if (driveSyncAllBtn) driveSyncAllBtn.addEventListener("click", syncAllToDrive);

    const driveRefreshBtn = document.getElementById("driveRefreshStatusBtn");
    if (driveRefreshBtn) {
      driveRefreshBtn.addEventListener("click", async () => {
        await refreshDriveStatus();
        S().showToast("Đã kiểm tra trạng thái Google Drive.");
      });
    }

    const driveOpenBtn = document.getElementById("driveOpenFolderBtn");
    if (driveOpenBtn) {
      driveOpenBtn.addEventListener("click", async () => {
        try {
          const res = await S().apiFetch("/api/drive/open-folder", { method: "POST" });
          if (res.url) {
            window.open(res.url, "_blank");
          } else {
            S().showToast(`📂 Đã mở thư mục Google Drive: ${res.path}`);
          }
        } catch (err) {
          S().showToast(err.message);
        }
      });
    }

    // ---- Canva-Style Brand Kit Canvas Events ----
    document.getElementById("newBrandKitBtn").addEventListener("click", async () => {
      try {
        const res = await S().apiFetch("/api/brand-kits", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: `Brand Kit mới #${agState.brandKits.length + 1}`,
            client: "Client Brand",
            tagline: "Tuyên ngôn thương hiệu mới",
            palettes: [
              { id: "pal-main", name: "Bảng màu chính", colors: ["#6366F1", "#10B981", "#F59E0B", "#0F172A"] },
            ],
            brand_voice: {
              mission: "Hiện đại, sắc nét, giàu cảm xúc.",
              tone_tags: ["Hiện đại", "Tinh tế"],
              dos: "",
              donts: "",
            },
            templates: [],
          }),
        });
        agState.activeBrandId = res.kit.id;
        S().showToast(`Đã tạo "${res.kit.name}"!`);
        await refreshBrandKits();
        document.getElementById("bkCanvasName").focus();
      } catch (err) {
        S().showToast(err.message);
      }
    });

    document.getElementById("bkSaveAllBtn").addEventListener("click", () => saveActiveBrandKit());

    // Track unsaved edits on Brand Kit form so switching kits / uploading assets auto-saves cleanly
    const bkEditorWrap = document.getElementById("bkEditorWrap");
    if (bkEditorWrap) {
      bkEditorWrap.addEventListener("input", (e) => {
        if (e.target && e.target.id && !e.target.id.startsWith("bkExtract")) {
          markBrandDirty(true);
        }
      });
    }

    document.getElementById("bkDriveSyncBtn").addEventListener("click", async () => {
      if (!agState.activeBrandId) return;
      await saveActiveBrandKit({ silent: true });
      const btn = document.getElementById("bkDriveSyncBtn");
      btn.disabled = true;
      try {
        const res = await S().apiFetch(`/api/drive/sync/brand-kit/${agState.activeBrandId}`, { method: "POST" });
        S().showToast(`☁️ Đã sao lưu Brand Kit (${res.files_synced} tệp) vào Google Drive/${res.folder}!`);
        await refreshDriveStatus();
      } catch (err) {
        S().showToast(err.message);
      } finally {
        btn.disabled = false;
      }
    });

    document.getElementById("bkUseInStudioBtn").addEventListener("click", async () => {
      if (!agState.activeBrandId) return;
      await saveActiveBrandKit({ silent: true });
      const kitId = agState.activeBrandId;
      // Sync active Brand Kit across Studio, Boards, AND Type & Layers so user never selects it 3 times!
      for (const selId of ["studioBrandSelect", "boardBrandSelect", "svgBrandSelect"]) {
        const sel = document.getElementById(selId);
        if (sel) {
          sel.value = kitId;
          sel.dispatchEvent(new Event("change"));
        }
      }
      switchWorkspace("studio");
      S().showToast(`✦ Đã kích hoạt Brand Kit "${agState.draftKit?.name}" cho Studio, Boards & Type!`);
    });

    let deleteConfirmTimer = null;
    const bkDelBtn = document.getElementById("bkDeleteActiveBtn");
    bkDelBtn.addEventListener("click", async () => {
      if (!agState.activeBrandId) return;
      if (bkDelBtn.dataset.confirmArmed !== agState.activeBrandId) {
        bkDelBtn.dataset.confirmArmed = agState.activeBrandId;
        bkDelBtn.textContent = "⚠️ Xác nhận xóa?";
        clearTimeout(deleteConfirmTimer);
        deleteConfirmTimer = setTimeout(() => {
          bkDelBtn.dataset.confirmArmed = "";
          bkDelBtn.textContent = "Xóa";
        }, 4000);
        return;
      }
      clearTimeout(deleteConfirmTimer);
      bkDelBtn.dataset.confirmArmed = "";
      bkDelBtn.textContent = "Xóa";
      await S().apiFetch(`/api/brand-kits/${agState.activeBrandId}`, { method: "DELETE" });
      agState.activeBrandId = "";
      markBrandDirty(false);
      S().showToast("Đã xóa Brand Kit.");
      await refreshBrandKits();
    });

    // Tone tags add
    const addToneTag = () => {
      const inp = document.getElementById("bkNewTagInput");
      const val = inp.value.trim();
      if (!val || !agState.draftKit) return;
      if (!agState.draftKit.brand_voice) agState.draftKit.brand_voice = { mission: "", tone_tags: [], dos: "", donts: "" };
      if (!agState.draftKit.brand_voice.tone_tags.includes(val)) {
        agState.draftKit.brand_voice.tone_tags.push(val);
        renderToneTags();
      }
      inp.value = "";
    };
    document.getElementById("bkAddTagBtn").addEventListener("click", addToneTag);
    document.getElementById("bkNewTagInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        addToneTag();
      }
    });

    // Add Palette
    document.getElementById("bkAddPaletteBtn").addEventListener("click", () => {
      if (!agState.draftKit) return;
      const idx = (agState.draftKit.palettes || []).length + 1;
      agState.draftKit.palettes.push({
        id: `pal-${Date.now()}`,
        name: `Bảng màu chiến dịch #${idx}`,
        colors: ["#3B82F6", "#14B8A6", "#F97316", "#F8FAFC"],
      });
      renderPalettesSection();
    });

    // Add Brand Template
    document.getElementById("bkAddTemplateBtn").addEventListener("click", () => {
      if (!agState.draftKit) return;
      const idx = (agState.draftKit.templates || []).length + 1;
      agState.draftKit.templates.push({
        id: `tpl-${Date.now()}`,
        name: `Mẫu Key Visual #${idx}`,
        category: "product",
        style: "realistic",
        aspect: "3:4",
        lighting: "morning",
        prompt_hint: `Sản phẩm chủ lực của ${agState.draftKit.name}, ánh sáng tự nhiên sắc nét, chừa vùng đặt tiêu đề`,
      });
      renderTemplatesSection();
      S().showToast("Đã thêm Mẫu chiến dịch — bấm 💾 Lưu Brand Kit để lưu lại.");
    });

    // Multi-file PNG / SVG Logo & Asset Uploads + Drag-and-Drop
    const uploadManyFiles = async (files, role, variant = "") => {
      const list = Array.from(files || []);
      if (!list.length || !agState.activeBrandId) return;
      let uploaded = 0;
      for (const file of list) {
        await new Promise((resolve) => {
          const reader = new FileReader();
          reader.onload = async () => {
            try {
              await S().apiFetch(`/api/brand-kits/${agState.activeBrandId}/assets`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                  name: file.name.replace(/\.[^.]+$/, ""),
                  role,
                  variant,
                  filename: file.name,
                  data_base64: reader.result,
                }),
              });
              uploaded += 1;
            } catch (err) {
              S().showToast(err.message);
            }
            resolve();
          };
          reader.onerror = () => resolve();
          reader.readAsDataURL(file);
        });
      }
      if (uploaded > 0) {
        S().showToast(`Đã tải ${uploaded} tệp vào Brand Kit!`);
        await refreshBrandKits();
      }
    };

    const logoInput = document.getElementById("bkLogoUploadInput");
    logoInput.addEventListener("change", async (e) => {
      const variant = document.getElementById("bkLogoVariantSelect").value;
      await uploadManyFiles(e.target.files, "logo", variant);
      e.target.value = "";
    });

    const logoDropzone = document.getElementById("bkLogoDropzone");
    if (logoDropzone) {
      logoDropzone.addEventListener("click", () => logoInput.click());
      logoDropzone.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          logoInput.click();
        }
      });
      logoDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        logoDropzone.classList.add("dragover");
      });
      logoDropzone.addEventListener("dragleave", () => logoDropzone.classList.remove("dragover"));
      logoDropzone.addEventListener("drop", async (e) => {
        e.preventDefault();
        logoDropzone.classList.remove("dragover");
        const variant = document.getElementById("bkLogoVariantSelect").value;
        await uploadManyFiles(e.dataTransfer?.files, "logo", variant);
      });
    }

    const logoBgToggle = document.getElementById("bkLogoBgToggle");
    if (logoBgToggle) {
      logoBgToggle.addEventListener("click", () => {
        const order = ["auto", "light", "dark"];
        const nextIdx = (order.indexOf(agState.logoBgMode) + 1) % order.length;
        agState.logoBgMode = order[nextIdx];
        renderLogosSection();
      });
    }

    // Inline Typography Language Filter & Google Fonts Browser Button
    const typoLangSel = document.getElementById("bkTypoLangFilter");
    if (typoLangSel) {
      typoLangSel.addEventListener("change", () => {
        agState.typoLanguageFilter = typoLangSel.value;
        renderTypographySection();
      });
    }

    const openFontBrowserBtn = document.getElementById("bkOpenFontBrowserBtn");
    if (openFontBrowserBtn) {
      openFontBrowserBtn.addEventListener("click", () => openFontPicker("title"));
    }

    // Google Fonts Picker Modal Events
    const closeFpBtn = document.getElementById("closeFontPickerBtn");
    if (closeFpBtn) closeFpBtn.addEventListener("click", closeFontPicker);
    const fpBackdrop = document.getElementById("fontPickerBackdrop");
    if (fpBackdrop) fpBackdrop.addEventListener("click", closeFontPicker);

    const fpSearch = document.getElementById("fpSearchInput");
    if (fpSearch) {
      fpSearch.addEventListener("input", () => {
        agState.fontPickerQuery = fpSearch.value;
        renderFontPickerList();
      });
    }

    const fpLangSel = document.getElementById("fpLangSelect");
    if (fpLangSel) {
      fpLangSel.addEventListener("change", () => {
        agState.fontPickerLang = fpLangSel.value;
        populateFontPickerFilters();
        renderFontPickerList();
      });
    }

    const fpCustomBtn = document.getElementById("fpUseCustomBtn");
    if (fpCustomBtn) {
      fpCustomBtn.addEventListener("click", () => {
        applyPickedGoogleFont(agState.fontPickerQuery);
      });
    }

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeFontPicker();
    });

    document.getElementById("bkPhotoUploadInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      const role = document.getElementById("bkPhotoRoleSelect").value;
      uploadAssetToActiveKit(file, role, "");
      e.target.value = "";
    });

    document.getElementById("bkGraphicUploadInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      const role = document.getElementById("bkGraphicRoleSelect").value;
      uploadAssetToActiveKit(file, role, "");
      e.target.value = "";
    });

    // ---- AI Brand Kit Auto-Extractor (Website · Canva Link · Guideline File · Prompt) ----
    let extractFilePayload = { name: null, base64: null };
    const extFileIn = document.getElementById("bkExtractFileInput");
    const extFileChip = document.getElementById("bkExtractFileChip");
    const extFileName = document.getElementById("bkExtractFileName");
    const extFileClear = document.getElementById("bkExtractFileClear");
    const extBanner = document.getElementById("bkExtractResultBanner");
    const extCard = document.querySelector(".bk-extract-card");

    const clearExtractFile = () => {
      extractFilePayload = { name: null, base64: null };
      if (extFileIn) extFileIn.value = "";
      if (extFileChip) extFileChip.classList.add("hidden");
    };

    const attachExtractFile = (file) => {
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {
        extractFilePayload = { name: file.name, base64: reader.result };
        if (extFileName) extFileName.textContent = `📎 ${file.name}`;
        if (extFileChip) extFileChip.classList.remove("hidden");
      };
      reader.readAsDataURL(file);
    };

    if (extFileIn) {
      extFileIn.addEventListener("change", () => attachExtractFile(extFileIn.files?.[0]));
    }
    if (extCard) {
      extCard.addEventListener("dragover", (e) => {
        e.preventDefault();
        extCard.classList.add("dragover");
      });
      extCard.addEventListener("dragleave", () => extCard.classList.remove("dragover"));
      extCard.addEventListener("drop", (e) => {
        e.preventDefault();
        extCard.classList.remove("dragover");
        const dropped = e.dataTransfer?.files?.[0];
        if (dropped) {
          attachExtractFile(dropped);
          S().showToast(`📎 Đã đính kèm "${dropped.name}" — bấm Trích xuất để khởi tạo Brand Kit!`);
        }
      });
    }
    if (extFileClear) extFileClear.addEventListener("click", clearExtractFile);

    const runBrandExtraction = async ({ updateActive = false } = {}) => {
      const urlVal = (document.getElementById("bkExtractUrlInput")?.value || "").trim();
      const promptVal = (document.getElementById("bkExtractPromptInput")?.value || "").trim();
      if (!urlVal && !promptVal && !extractFilePayload.base64) {
        S().showToast("Hãy nhập mô tả, dán link Website / Canva, hoặc chọn tệp Guideline trước nhé!");
        return;
      }
      const newBtn = document.getElementById("bkExtractNewBtn");
      const updBtn = document.getElementById("bkExtractUpdateBtn");
      if (newBtn) newBtn.disabled = true;
      if (updBtn) updBtn.disabled = true;
      if (extBanner) {
        extBanner.textContent = "⏳ Đang phân tích nguồn thương hiệu, trích xuất bảng màu HEX, Google Fonts & Logo...";
        extBanner.classList.remove("hidden");
      }

      try {
        const res = await S().apiFetch("/api/brand-kits/extract", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            url: urlVal,
            prompt: promptVal,
            target_kit_id: updateActive && agState.activeBrandId ? agState.activeBrandId : null,
            file_name: extractFilePayload.name,
            file_base64: extractFilePayload.base64,
          }),
        });
        agState.activeBrandId = res.kit.id;
        await refreshBrandKits();

        const sum = res.summary || {};
        const srcText = (sum.sources || []).join(" + ");
        const parts = [
          `✓ Đã trích xuất cho "${res.kit.name}" từ ${srcText}`,
          `${sum.colors_found || 0} màu HEX`,
          sum.fonts_found?.length ? `Font: ${sum.fonts_found.slice(0, 3).join(", ")}` : "5 bậc Google Fonts chuẩn",
          sum.assets_found ? `${sum.assets_found} Logo/Tài sản` : null,
        ].filter(Boolean);

        const warnText = (sum.warnings || []).length ? ` — Lưu ý: ${sum.warnings.join(" ")}` : "";
        if (extBanner) {
          extBanner.textContent = parts.join(" · ") + warnText;
          extBanner.classList.remove("hidden");
        }
        S().showToast(`✨ Đã thiết lập Brand Kit "${res.kit.name}" thành công!`);
        clearExtractFile();
      } catch (err) {
        if (extBanner) {
          extBanner.textContent = `⚠️ ${err.message}`;
          extBanner.classList.remove("hidden");
        }
        S().showToast(err.message);
      } finally {
        if (newBtn) newBtn.disabled = false;
        if (updBtn) updBtn.disabled = false;
      }
    };

    const extNewBtn = document.getElementById("bkExtractNewBtn");
    if (extNewBtn) extNewBtn.addEventListener("click", () => runBrandExtraction({ updateActive: false }));
    const extUpdBtn = document.getElementById("bkExtractUpdateBtn");
    if (extUpdBtn) extUpdBtn.addEventListener("click", () => runBrandExtraction({ updateActive: true }));
  }

  async function submitLayerDecompose({ visibilityOverride = null, engineOverride = null } = {}) {
    const src = agState.selectedLayerSource;
    if (!src) {
      S().showToast(`Hãy chọn 1 ảnh trong Thư viện hoặc kéo thả ảnh từ ${deviceLabel()} trước khi tách Layer!`);
      return;
    }
    const promptVal = (document.getElementById("layerPromptInput")?.value || "").trim();
    const engineVal = engineOverride || document.getElementById("layerEngineSelect")?.value || "flow";
    const settings = S().getSettingsPayload();
    const payload = {
      prompt: promptVal || null,
      ...settings,
      engine: engineVal,
    };
    if (visibilityOverride) {
      payload.visibility = visibilityOverride;
    }
    if (engineVal === "local") {
      payload.demo = false;
    }
    if (src.kind === "upload") {
      payload.upload_base64 = src.base64;
      payload.upload_filename = src.filename || "upload.png";
    } else if (src.kind === "board") {
      payload.source_file_path = src.file_path;
    } else {
      payload.record_id = src.id;
    }

    const stageLabel =
      engineVal === "local"
        ? "Đang tách lớp RGBA cục bộ (Offline · 0 chờ đợi)..."
        : payload.visibility === "headed"
          ? "Đang mở trình duyệt tách lớp PNG qua Google Flow..."
          : "Đang gửi ảnh & khởi chạy tách lớp PNG (RGBA)...";

    // Immediately show live progress bar right in Type & Layers so user sees instant feedback
    renderTypoProgressPanel([
      {
        id: "pending",
        kind: "layers",
        status: "running",
        progress: 14,
        display_title: `Tách Layer · ${src.name}`,
        stage: stageLabel,
      },
    ]);

    try {
      const res = await S().apiFetch("/api/typography/layers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res?.job?.id) agState.activeTypoJobId = res.job.id;
      S().showToast("🧱 Đang tách ảnh thành các lớp PNG trong suốt (RGBA)...");
      await S().refreshJobs();
    } catch (err) {
      renderTypoProgressPanel([
        {
          id: "err-local",
          kind: "layers",
          status: "error",
          display_title: src.name,
          error: err.message,
        },
      ]);
      S().showToast(err.message);
    }
  }

  function openLayerDecomposeForRecord(recordId, { autoStart = false, prompt = "" } = {}) {
    switchWorkspace("typography");
    switchTypoSubTab("layers");
    const rec = (S().state.gallery || []).find((g) => g.id === recordId);
    if (rec) {
      selectLayerSource(
        {
          kind: "gallery",
          id: rec.id,
          url: rec.url,
          name: rec.subject || rec.prompt || "Ảnh Studio",
          meta: `${rec.width || 0}×${rec.height || 0} · ${(rec.scale || "1k").toUpperCase()}`,
        },
        { showStaging: true }
      );
    }
    if (prompt) {
      const pEl = document.getElementById("layerPromptInput");
      if (pEl) pEl.value = prompt;
    }
    if (autoStart) {
      submitLayerDecompose();
    }
  }

  async function triggerDecomposeFromGallery(recordId, prompt = "") {
    openLayerDecomposeForRecord(recordId, { autoStart: true, prompt });
  }

  window.FlowAgency = {
    init: async () => {
      wireAgencyEvents();
      renderBoardTypes();
      populateBoardSelects();
      await Promise.all([refreshBrandKits(), refreshBoards(), refreshTypography(), refreshDriveStatus()]);
      populateLayerSourceDropdown();
    },
    onJobsTick: (jobs) => {
      renderTypoProgressPanel(jobs);
    },
    onGalleryUpdated: () => {
      populateLayerSourceDropdown();
    },
    onJobsUpdated: async () => {
      await Promise.all([refreshBoards(), refreshTypography({ preferLatest: true }), refreshDriveStatus()]);
    },
    refreshDriveStatus,
    getSelectedStudioBrandId: () => agState.selectedStudioBrandId,
    getSelectedStudioRefIds: () => Array.from(agState.selectedStudioRefIds),
    openLayerDecomposeForRecord,
    triggerDecomposeFromGallery,
  };
})();
