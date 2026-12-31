/* PFS v1.2.0 — Agency Viewers (Board, Live SVG Editor, Layer Sets), Brand Kit Drawer & Google Drive */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const S = () => window.FlowStudio;

  let activeKit = null;
  let extractFile = null;
  let fontPickerTarget = "headline"; // headline | body
  let svgDoc = null;
  let activeSvgId = null;
  let selectedTextEl = null;

  // ==================== Helpers ====================
  function ensureKitDraft(kit) {
    if (!kit) {
      return {
        id: null,
        name: "Brand mới",
        client: "",
        tagline: "",
        primary_hex: "#0B57D0",
        secondary_hex: "#1E1F20",
        accent_hex: "#81C995",
        headline_font: "Montserrat",
        body_font: "Be Vietnam Pro",
        tone: "",
        palettes: [{ id: "pal-main", name: "Bảng màu chính", colors: ["#0B57D0", "#1E1F20", "#81C995"] }],
        typography: {},
        brand_voice: { mission: "", tone_tags: [], dos: "", donts: "" },
        templates: [],
        assets: [],
      };
    }
    return JSON.parse(JSON.stringify(kit));
  }

  function populateFontSelect(sel, current) {
    const fonts = S().state.meta?.google_fonts?.fonts || [];
    const vi = fonts.filter((f) => (f.languages || []).includes("vietnamese"));
    const list = vi.length ? vi : fonts;
    const names = list.map((f) => f.family);
    if (current && !names.includes(current)) names.unshift(current);
    sel.innerHTML = names.map((n) => `<option value="${S().escapeHtml(n)}" ${n === current ? "selected" : ""}>${S().escapeHtml(n)}</option>`).join("");
  }

  function loadGoogleFontStylesheet(family) {
    if (!family) return;
    const id = `gf-${family.replace(/[^a-z0-9]+/gi, "-")}`;
    if (document.getElementById(id)) return;
    const link = document.createElement("link");
    link.id = id;
    link.rel = "stylesheet";
    link.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(family).replace(/%20/g, "+")}:wght@400;600;700&display=swap`;
    document.head.appendChild(link);
  }

  // ==================== Unified Viewer Dispatcher (Board / Live SVG / Layers) ====================
  function openViewer(kind, id) {
    if (kind === "board") openBoardViewer(id);
    else if (kind === "svg") openSvgEditor(id);
    else if (kind === "layers") openLayersViewer(id);
  }

  // --- Board 4-Frame Viewer ---
  function openBoardViewer(boardId) {
    const board = S().state.boards.find((b) => b.id === boardId);
    if (!board) return;
    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = board.title || "Creative Board";
    $("viewerHeadActions").innerHTML = `
      ${board.sheet_url ? `<a class="btn btn-primary btn-sm" href="${S().escapeHtml(board.sheet_url)}" download>Tải Board 2K</a>` : ""}
      <button type="button" class="btn btn-secondary btn-sm" id="bvDriveBtn">Lưu Drive</button>
      <button type="button" class="btn btn-danger btn-sm" id="bvDeleteBtn">Xoá</button>
    `;
    const body = $("viewerContent");
    body.innerHTML = `
      <div style="padding:20px;display:flex;flex-direction:column;gap:16px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
          <p class="viewer-prompt" style="max-width:700px;">${S().escapeHtml(board.brief || "")}</p>
          <div class="swatch-list">
            ${(board.palette_hexes || [])
              .map((h) => `<span class="pill-tag" style="display:inline-flex;align-items:center;gap:6px;"><span class="brand-dot" style="background:${S().escapeHtml(h)}"></span>${S().escapeHtml(h)}</span>`)
              .join("")}
          </div>
        </div>
        <div class="board-frames-grid">
          ${(board.frames || [])
            .map(
              (f) => `
              <article class="board-frame-card">
                <div class="board-frame-img-wrap">
                  ${f.image_url ? `<img src="${S().escapeHtml(f.image_url)}" alt="${S().escapeHtml(f.title)}" />` : `<span class="muted">Đang tạo...</span>`}
                </div>
                <div class="board-frame-body">
                  <div class="board-frame-head">
                    <strong>${S().escapeHtml(f.title)}</strong>
                    ${f.record_id ? `<button type="button" class="btn btn-ghost btn-sm" data-split-frame="${S().escapeHtml(f.record_id)}">Tách lớp</button>` : ""}
                  </div>
                  <input type="text" class="input" data-note-slot="${S().escapeHtml(f.slot_id)}" value="${S().escapeHtml(f.director_note || "")}" placeholder="Ghi chú đạo diễn..." />
                </div>
              </article>`
            )
            .join("")}
        </div>
      </div>
    `;

    $("bvDriveBtn").addEventListener("click", async () => {
      try {
        await S().apiFetch(`/api/drive/sync/board/${encodeURIComponent(board.id)}`, { method: "POST" });
        S().showToast("Đã lưu Board lên Google Drive.");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    let armed = false;
    $("bvDeleteBtn").addEventListener("click", async (e) => {
      if (!armed) {
        armed = true;
        e.currentTarget.textContent = "Xác nhận xoá?";
        return;
      }
      try {
        await S().apiFetch(`/api/boards/${encodeURIComponent(board.id)}`, { method: "DELETE" });
        dlg.close();
        await S().refreshLibrary();
        S().showToast("Đã xoá Board.");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    body.querySelectorAll("[data-split-frame]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const rec = S().state.images.find((r) => r.id === btn.dataset.splitFrame);
        if (rec) {
          dlg.close();
          await S().decomposeFromRecord(rec, "flow", "headless");
        }
      });
    });

    body.querySelectorAll("[data-note-slot]").forEach((input) => {
      input.addEventListener("change", async () => {
        try {
          await S().apiFetch(`/api/boards/${encodeURIComponent(board.id)}/frames/${encodeURIComponent(input.dataset.noteSlot)}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ director_note: input.value }),
          });
          S().showToast("Đã lưu ghi chú.");
        } catch (err) {
          S().showToast(err.message);
        }
      });
    });

    if (!dlg.open) dlg.showModal();
  }

  // --- Live SVG Interactive Editor ---
  async function openSvgEditor(designId) {
    const rec = S().state.svgs.find((s) => s.id === designId);
    if (!rec) return;
    activeSvgId = rec.id;
    selectedTextEl = null;

    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = rec.title || "Sửa chữ trực tiếp (SVG)";
    $("viewerHeadActions").innerHTML = `
      <button type="button" class="btn btn-primary btn-sm" id="svSaveBtn">Lưu SVG</button>
      <a class="btn btn-secondary btn-sm" href="${S().escapeHtml(rec.svg_url)}" download>Tải .SVG</a>
      <button type="button" class="btn btn-secondary btn-sm" id="svPptxBtn">Xuất .PPTX</button>
      <button type="button" class="btn btn-danger btn-sm" id="svDeleteBtn">Xoá</button>
    `;

    const body = $("viewerContent");
    body.innerHTML = `
      <div class="viewer-split">
        <div class="viewer-stage">
          <div id="svStage" class="svg-stage-box"><span class="muted">Đang tải SVG...</span></div>
        </div>
        <aside class="viewer-side">
          <div class="field">
            <span>Chọn dòng chữ để sửa</span>
            <div id="svTextPills" class="text-pill-list"></div>
          </div>
          <div id="svInspector" class="hidden" style="display:flex;flex-direction:column;gap:10px;">
            <div class="field">
              <label for="svTextVal">Nội dung (Việt / Anh)</label>
              <textarea id="svTextVal" class="textarea" rows="2"></textarea>
            </div>
            <div class="grid-2">
              <div class="field">
                <label for="svFontVal">Font</label>
                <select id="svFontVal" class="select"></select>
              </div>
              <div class="field">
                <label for="svColorVal">Màu chữ</label>
                <input id="svColorVal" class="input" type="color" style="height:36px;padding:3px;" />
              </div>
            </div>
            <div class="field">
              <label for="svSizeVal">Cỡ chữ</label>
              <input id="svSizeVal" type="range" min="14" max="150" value="48" />
            </div>
            <div class="grid-2">
              <div class="field"><label for="svXVal">Ngang (X)</label><input id="svXVal" class="input" type="number" step="5" /></div>
              <div class="field"><label for="svYVal">Dọc (Y)</label><input id="svYVal" class="input" type="number" step="5" /></div>
            </div>
          </div>
          <div class="field">
            <span>Thứ tự lớp</span>
            <div id="svLayerList" class="layer-stack-list"></div>
          </div>
        </aside>
      </div>
    `;

    try {
      const res = await fetch(`/api/typography/svgs/${encodeURIComponent(rec.id)}/content`);
      const xml = await res.text();
      $("svStage").innerHTML = xml;
      svgDoc = $("svStage").querySelector("svg");
      populateFontSelect($("svFontVal"), rec.font_family || "Montserrat");
      refreshSvgControls();
    } catch (err) {
      $("svStage").innerHTML = `<span class="muted">Lỗi tải SVG: ${S().escapeHtml(err.message)}</span>`;
    }

    $("svSaveBtn").addEventListener("click", async () => {
      if (!svgDoc) return;
      try {
        const xml = new XMLSerializer().serializeToString(svgDoc);
        await S().apiFetch(`/api/typography/svgs/${encodeURIComponent(activeSvgId)}/content`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ svg_xml: xml }),
        });
        await S().refreshLibrary();
        S().showToast("Đã lưu chỉnh sửa SVG.");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    $("svPptxBtn").addEventListener("click", async () => {
      try {
        const out = await S().apiFetch(`/api/typography/svgs/${encodeURIComponent(activeSvgId)}/export-pptx`, { method: "POST" });
        if (out.pptx_url) window.open(out.pptx_url, "_blank");
        S().showToast("Đã xuất .PPTX.");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    let armed = false;
    $("svDeleteBtn").addEventListener("click", async (e) => {
      if (!armed) {
        armed = true;
        e.currentTarget.textContent = "Xác nhận xoá?";
        return;
      }
      try {
        await S().apiFetch(`/api/typography/svgs/${encodeURIComponent(activeSvgId)}`, { method: "DELETE" });
        dlg.close();
        await S().refreshLibrary();
        S().showToast("Đã xoá SVG.");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    if (!dlg.open) dlg.showModal();
  }

  function refreshSvgControls() {
    if (!svgDoc) return;
    const texts = Array.from(svgDoc.querySelectorAll("text"));
    const pills = $("svTextPills");
    pills.innerHTML = texts
      .map((t, i) => `<button type="button" class="chip" data-tidx="${i}">${S().escapeHtml((t.textContent || "").trim().slice(0, 20) || `Chữ ${i + 1}`)}</button>`)
      .join("");

    const selectText = (el) => {
      selectedTextEl = el;
      $("svInspector").classList.remove("hidden");
      $("svTextVal").value = el.textContent || "";
      $("svSizeVal").value = parseInt(el.getAttribute("font-size") || "48", 10);
      $("svColorVal").value = normalizeHex(el.getAttribute("fill") || "#ffffff");
      $("svXVal").value = parseInt(el.getAttribute("x") || "0", 10);
      $("svYVal").value = parseInt(el.getAttribute("y") || "0", 10);
    };

    texts.forEach((t) => (t.onclick = () => selectText(t)));
    pills.querySelectorAll("[data-tidx]").forEach((b) =>
      b.addEventListener("click", () => selectText(texts[Number(b.dataset.tidx)]))
    );
    if (texts[0] && !selectedTextEl) selectText(texts[0]);

    $("svTextVal").oninput = (e) => {
      if (selectedTextEl) selectedTextEl.textContent = e.target.value;
    };
    $("svFontVal").onchange = (e) => {
      if (!selectedTextEl) return;
      loadGoogleFontStylesheet(e.target.value);
      selectedTextEl.setAttribute("font-family", `${e.target.value}, sans-serif`);
    };
    $("svColorVal").oninput = (e) => {
      if (selectedTextEl) selectedTextEl.setAttribute("fill", e.target.value);
    };
    $("svSizeVal").oninput = (e) => {
      if (selectedTextEl) selectedTextEl.setAttribute("font-size", e.target.value);
    };
    $("svXVal").oninput = (e) => {
      if (selectedTextEl) selectedTextEl.setAttribute("x", e.target.value);
    };
    $("svYVal").oninput = (e) => {
      if (selectedTextEl) selectedTextEl.setAttribute("y", e.target.value);
    };

    const children = Array.from(svgDoc.children).filter((c) => c.tagName.toLowerCase() !== "defs");
    const stack = $("svLayerList");
    stack.innerHTML = children
      .map(
        (el, i) => `
        <div class="layer-stack-row">
          <span>${S().escapeHtml(el.tagName)} ${el.id ? `· ${S().escapeHtml(el.id)}` : ""}</span>
          <div style="display:flex;gap:4px;">
            <button type="button" class="btn btn-ghost btn-sm" data-move="${i}" data-dir="-1">↓</button>
            <button type="button" class="btn btn-ghost btn-sm" data-move="${i}" data-dir="1">↑</button>
          </div>
        </div>`
      )
      .join("");
    stack.querySelectorAll("[data-move]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.move);
        const dir = Number(btn.dataset.dir);
        const el = children[idx];
        const target = children[idx + dir];
        if (!el || !target) return;
        if (dir < 0) svgDoc.insertBefore(el, target);
        else svgDoc.insertBefore(target, el);
        refreshSvgControls();
      });
    });
  }

  function normalizeHex(val) {
    if (/^#[0-9a-f]{6}$/i.test(val)) return val;
    return "#ffffff";
  }

  // --- Layer Set RGBA Viewer ---
  function openLayersViewer(setId) {
    const ls = S().state.layerSets.find((s) => s.id === setId);
    if (!ls) return;
    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = ls.label || "Bộ Layer PNG (RGBA)";
    $("viewerHeadActions").innerHTML = `
      <a class="btn btn-primary btn-sm" href="/api/typography/layers/${encodeURIComponent(ls.id)}/zip" download>Tải trọn bộ .ZIP</a>
      <button type="button" class="btn btn-danger btn-sm" id="lvDeleteBtn">Xoá</button>
    `;
    $("viewerContent").innerHTML = `
      <div style="padding:20px;">
        <div class="layers-grid">
          ${(ls.layers || [])
            .map(
              (l) => `
              <article class="layer-card">
                <div class="layer-card-preview">
                  <img src="${S().escapeHtml(l.url)}" alt="${S().escapeHtml(l.label || "")}" />
                </div>
                <div class="layer-card-foot">
                  <span>${S().escapeHtml(l.label || `Layer ${l.index}`)}</span>
                  <a class="btn btn-ghost btn-sm" href="${S().escapeHtml(l.url)}" download>PNG</a>
                </div>
              </article>`
            )
            .join("")}
        </div>
      </div>
    `;
    let armed = false;
    $("lvDeleteBtn").addEventListener("click", async (e) => {
      if (!armed) {
        armed = true;
        e.currentTarget.textContent = "Xác nhận xoá?";
        return;
      }
      try {
        await S().apiFetch(`/api/typography/layers/${encodeURIComponent(ls.id)}`, { method: "DELETE" });
        dlg.close();
        await S().refreshLibrary();
        S().showToast("Đã xoá bộ Layer.");
      } catch (err) {
        S().showToast(err.message);
      }
    });
    if (!dlg.open) dlg.showModal();
  }

  // ==================== Brand Kit Slide-Over Drawer ====================
  function openBrandDrawer() {
    const kits = S().state.brandKits;
    if (!activeKit) {
      const picked = kits.find((k) => k.id === S().state.brandKitId) || kits[0] || null;
      activeKit = ensureKitDraft(picked);
    } else if (activeKit.id) {
      const fresh = kits.find((k) => k.id === activeKit.id);
      if (fresh) activeKit = ensureKitDraft(fresh);
    }
    renderBrandDrawer();
    const dlg = $("brandDialog");
    if (!dlg.open) dlg.showModal();
  }

  function renderBrandDrawer() {
    const kits = S().state.brandKits;
    $("bkSwitcher").innerHTML = kits
      .map(
        (k) =>
          `<button type="button" class="chip ${activeKit?.id === k.id ? "active" : ""}" data-bk-id="${S().escapeHtml(k.id)}">
            <span class="brand-dot" style="background:${S().escapeHtml(k.primary_hex || "#a8c7fa")}"></span>
            <span>${S().escapeHtml(k.name)}</span>
          </button>`
      )
      .join("");
    $("bkSwitcher").querySelectorAll("[data-bk-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = kits.find((x) => x.id === btn.dataset.bkId);
        activeKit = ensureKitDraft(k);
        renderBrandDrawer();
      });
    });

    $("bkNameInput").value = activeKit.name || "";
    $("bkTaglineInput").value = activeKit.tagline || "";
    $("bkMissionInput").value = activeKit.brand_voice?.mission || activeKit.tone || "";
    $("bkDosInput").value = activeKit.brand_voice?.dos || "";
    $("bkDontsInput").value = activeKit.brand_voice?.donts || "";

    populateFontSelect($("bkHeadlineFontSelect"), activeKit.headline_font || "Montserrat");
    populateFontSelect($("bkBodyFontSelect"), activeKit.body_font || "Be Vietnam Pro");

    // Color swatches from primary palette
    if (!activeKit.palettes?.length) {
      activeKit.palettes = [{ id: "pal-main", name: "Chính", colors: [activeKit.primary_hex, activeKit.secondary_hex, activeKit.accent_hex].filter(Boolean) }];
    }
    const colors = activeKit.palettes[0].colors;
    $("bkSwatches").innerHTML = colors
      .map(
        (hex, i) => `
        <span class="swatch-chip">
          <input type="color" value="${normalizeHex(hex)}" data-swatch-idx="${i}" />
          <span>${S().escapeHtml(hex)}</span>
          <button type="button" data-del-swatch="${i}" aria-label="Xoá màu">×</button>
        </span>`
      )
      .join("");
    $("bkSwatches").querySelectorAll("[data-swatch-idx]").forEach((inp) => {
      inp.addEventListener("input", (e) => {
        const i = Number(e.target.dataset.swatchIdx);
        activeKit.palettes[0].colors[i] = e.target.value.toUpperCase();
        e.target.nextElementSibling.textContent = e.target.value.toUpperCase();
      });
    });
    $("bkSwatches").querySelectorAll("[data-del-swatch]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeKit.palettes[0].colors.splice(Number(btn.dataset.delSwatch), 1);
        renderBrandDrawer();
      });
    });

    // Logos vs Ref Photos
    const assets = activeKit.assets || [];
    const logos = assets.filter((a) => a.role === "logo");
    const refs = assets.filter((a) => a.role !== "logo");

    $("bkLogosGrid").innerHTML = logos.length
      ? logos
          .map(
            (a) => `
            <div class="logo-tile">
              <div class="logo-tile-stage ${a.variant === "dark" ? "is-light-bg" : ""}">
                <img src="${S().escapeHtml(a.url || `/files/${a.file_path}`)}" alt="${S().escapeHtml(a.name)}" />
              </div>
              <div class="logo-tile-foot">
                <span>${S().escapeHtml(a.variant || "primary")}</span>
                <button type="button" class="btn btn-ghost btn-sm" style="height:22px;padding:0 6px;" data-del-asset="${S().escapeHtml(a.id)}">×</button>
              </div>
            </div>`
          )
          .join("")
      : `<span class="muted">Chưa có Logo. Kéo thả PNG/SVG ở trên.</span>`;

    $("bkRefsGrid").innerHTML = refs.length
      ? refs
          .map(
            (a) => `
            <div class="logo-tile">
              <div class="logo-tile-stage">
                <img src="${S().escapeHtml(a.url || `/files/${a.file_path}`)}" alt="${S().escapeHtml(a.name)}" />
              </div>
              <div class="logo-tile-foot">
                <span>${S().escapeHtml(a.role)}</span>
                <button type="button" class="btn btn-ghost btn-sm" style="height:22px;padding:0 6px;" data-del-asset="${S().escapeHtml(a.id)}">×</button>
              </div>
            </div>`
          )
          .join("")
      : `<span class="muted">Chưa có ảnh sản phẩm mẫu.</span>`;

    $("brandDialog").querySelectorAll("[data-del-asset]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!activeKit?.id) return;
        try {
          await S().apiFetch(`/api/brand-kits/${encodeURIComponent(activeKit.id)}/assets/${encodeURIComponent(btn.dataset.delAsset)}`, { method: "DELETE" });
          await S().refreshLibrary();
          activeKit = ensureKitDraft(S().state.brandKits.find((k) => k.id === activeKit.id));
          renderBrandDrawer();
        } catch (err) {
          S().showToast(err.message);
        }
      });
    });
  }

  async function saveActiveKit() {
    const colors = activeKit.palettes?.[0]?.colors || [];
    const payload = {
      id: activeKit.id || null,
      name: $("bkNameInput").value.trim() || "Brand mới",
      client: activeKit.client || "",
      tagline: $("bkTaglineInput").value.trim(),
      primary_hex: colors[0] || "#0B57D0",
      secondary_hex: colors[1] || "#1E1F20",
      accent_hex: colors[2] || "#81C995",
      headline_font: $("bkHeadlineFontSelect").value || "Montserrat",
      body_font: $("bkBodyFontSelect").value || "Be Vietnam Pro",
      tone: $("bkMissionInput").value.trim(),
      palettes: activeKit.palettes,
      brand_voice: {
        mission: $("bkMissionInput").value.trim(),
        tone_tags: activeKit.brand_voice?.tone_tags || [],
        dos: $("bkDosInput").value.trim(),
        donts: $("bkDontsInput").value.trim(),
      },
      templates: activeKit.templates || [],
    };
    const res = await S().apiFetch("/api/brand-kits", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    activeKit = ensureKitDraft(res.kit);
    await S().refreshLibrary();
    renderBrandDrawer();
    S().showToast("Đã lưu Brand Kit.");
  }

  async function uploadAssets(files, role = "logo") {
    if (!activeKit?.id) await saveActiveKit();
    const variant = role === "logo" ? $("bkLogoVariantSelect").value : "";
    for (const file of files) {
      try {
        const b64 = await S().readFileAsDataUrl(file);
        await S().apiFetch(`/api/brand-kits/${encodeURIComponent(activeKit.id)}/assets`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: file.name,
            role,
            variant,
            filename: file.name,
            data_base64: b64,
          }),
        });
      } catch (err) {
        S().showToast(err.message);
      }
    }
    await S().refreshLibrary();
    activeKit = ensureKitDraft(S().state.brandKits.find((k) => k.id === activeKit.id));
    renderBrandDrawer();
    S().showToast(`Đã tải ${files.length} tệp.`);
  }

  async function runBrandExtract(updateExisting) {
    const raw = $("bkExtractInput").value.trim();
    const isUrl = /^https?:\/\//i.test(raw);
    if (!raw && !extractFile) {
      S().showToast("Dán link Website / Canva, chọn tệp hoặc nhập mô tả.");
      return;
    }
    const msg = $("bkExtractMsg");
    msg.classList.remove("hidden");
    msg.textContent = "Đang trích xuất màu sắc, font và logo...";
    try {
      const payload = {
        url: isUrl ? raw : "",
        prompt: isUrl ? "" : raw,
        target_kit_id: updateExisting && activeKit?.id ? activeKit.id : null,
      };
      if (extractFile) {
        payload.file_name = extractFile.name;
        payload.file_base64 = await S().readFileAsDataUrl(extractFile);
      }
      const res = await S().apiFetch("/api/brand-kits/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      activeKit = ensureKitDraft(res.kit);
      S().state.brandKitId = activeKit.id;
      extractFile = null;
      $("bkExtractFileChip").classList.add("hidden");
      $("bkExtractInput").value = "";
      msg.textContent = `Đã trích xuất xong: ${res.kit.name} (${(res.kit.assets || []).length} logo/tài sản).`;
      await S().refreshLibrary();
      renderBrandDrawer();
      S().showToast("Đã thiết lập Brand Kit tự động.");
    } catch (err) {
      msg.textContent = `Lỗi: ${err.message}`;
    }
  }

  // ==================== Google Fonts Picker ====================
  function openFontPicker(target) {
    fontPickerTarget = target;
    $("fontPickerTitle").textContent = target === "headline" ? "Chọn Font Tiêu đề" : "Chọn Font Nội dung";
    renderFontGrid();
    $("fontPickerDialog").showModal();
  }

  async function renderFontGrid() {
    const q = $("fontSearchInput").value.trim();
    const lang = $("fontLangSelect").value;
    const qs = new URLSearchParams();
    if (lang && lang !== "all") qs.set("language", lang);
    if (q) qs.set("q", q);
    const data = await S().apiFetch(`/api/fonts?${qs.toString()}`);
    const fonts = (data.fonts || []).slice(0, 60);
    $("fontGrid").innerHTML = fonts
      .map(
        (f) => `
        <button type="button" class="font-card" data-pick-font="${S().escapeHtml(f.family)}">
          <strong style="font-family:'${S().escapeHtml(f.family)}', sans-serif;font-size:16px;">${S().escapeHtml(f.family)}</strong>
          <span class="muted">${S().escapeHtml(f.category || "sans-serif")}</span>
        </button>`
      )
      .join("");
    $("fontGrid").querySelectorAll("[data-pick-font]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const fam = btn.dataset.pickFont;
        loadGoogleFontStylesheet(fam);
        const sel = fontPickerTarget === "headline" ? $("bkHeadlineFontSelect") : $("bkBodyFontSelect");
        populateFontSelect(sel, fam);
        $("fontPickerDialog").close();
      });
    });
  }

  // ==================== Google Drive Settings ====================
  async function refreshDriveStatus() {
    try {
      const st = await S().apiFetch("/api/drive/status");
      const cfg = st.config || {};
      $("driveStatusText").textContent = st.connected
        ? `Đã kết nối: ${st.target_display || st.account}`
        : st.hint || "Chưa tìm thấy thư mục Google Drive.";
      $("driveAutoSyncSwitch").checked = Boolean(cfg.auto_sync);
      $("driveFolderInput").value = cfg.folder_name || "PFS";
      $("driveCustomPathInput").value = cfg.custom_mount_path || "";
      const sel = $("driveMountSelect");
      const mounts = st.available_mounts || [];
      sel.innerHTML = `<option value="">Tự động nhận diện</option>` + mounts.map((m) => `<option value="${S().escapeHtml(m.path)}">${S().escapeHtml(m.label)}</option>`).join("");
    } catch {}
  }

  function wireBrandAndDrive() {
    $("bkNewBtn").addEventListener("click", () => {
      activeKit = ensureKitDraft(null);
      renderBrandDrawer();
    });
    $("bkSaveBtn").addEventListener("click", () => saveActiveKit().catch((e) => S().showToast(e.message)));
    $("bkAddColorBtn").addEventListener("click", () => {
      activeKit.palettes[0].colors.push("#0B57D0");
      renderBrandDrawer();
    });
    $("bkUseBtn").addEventListener("click", async () => {
      if (!activeKit?.id) await saveActiveKit();
      S().state.brandKitId = activeKit.id;
      S().updateBrandLabels();
      $("brandDialog").close();
      S().showToast(`Đã gắn Brand "${activeKit.name}".`);
    });
    $("bkDriveBtn").addEventListener("click", async () => {
      if (!activeKit?.id) await saveActiveKit();
      try {
        await S().apiFetch(`/api/drive/sync/brand-kit/${encodeURIComponent(activeKit.id)}`, { method: "POST" });
        S().showToast("Đã lưu Brand Kit lên Google Drive.");
      } catch (err) {
        S().showToast(err.message);
      }
    });
    let delArmed = false;
    $("bkDeleteBtn").addEventListener("click", async (e) => {
      if (!activeKit?.id) return;
      if (!delArmed) {
        delArmed = true;
        e.currentTarget.textContent = "Xác nhận xoá?";
        return;
      }
      delArmed = false;
      try {
        await S().apiFetch(`/api/brand-kits/${encodeURIComponent(activeKit.id)}`, { method: "DELETE" });
        if (S().state.brandKitId === activeKit.id) S().state.brandKitId = "";
        activeKit = null;
        await S().refreshLibrary();
        openBrandDrawer();
        S().showToast("Đã xoá Brand Kit.");
      } catch (err) {
        S().showToast(err.message);
      }
    });

    // Logo & Ref uploads
    $("bkLogoInput").addEventListener("change", (e) => {
      if (e.target.files?.length) uploadAssets(Array.from(e.target.files), "logo");
      e.target.value = "";
    });
    $("bkRefInput").addEventListener("change", (e) => {
      if (e.target.files?.length) uploadAssets(Array.from(e.target.files), "product");
      e.target.value = "";
    });
    const dz = $("bkLogoDropzone");
    dz.addEventListener("click", () => $("bkLogoInput").click());
    dz.addEventListener("dragover", (e) => {
      e.preventDefault();
      dz.classList.add("is-dragover");
    });
    dz.addEventListener("dragleave", () => dz.classList.remove("is-dragover"));
    dz.addEventListener("drop", (e) => {
      e.preventDefault();
      dz.classList.remove("is-dragover");
      if (e.dataTransfer?.files?.length) uploadAssets(Array.from(e.dataTransfer.files), "logo");
    });

    // AI Brand Extractor
    $("bkExtractFileInput").addEventListener("change", (e) => {
      extractFile = e.target.files?.[0] || null;
      const chip = $("bkExtractFileChip");
      if (extractFile) {
        chip.textContent = `Đã đính kèm: ${extractFile.name}`;
        chip.classList.remove("hidden");
      } else chip.classList.add("hidden");
    });
    $("bkExtractNewBtn").addEventListener("click", () => runBrandExtract(false));
    $("bkExtractUpdateBtn").addEventListener("click", () => runBrandExtract(true));

    // Font picker
    $("bkPickTitleFontBtn").addEventListener("click", () => openFontPicker("headline"));
    $("bkPickBodyFontBtn").addEventListener("click", () => openFontPicker("body"));
    $("fontSearchInput").addEventListener("input", renderFontGrid);
    $("fontLangSelect").addEventListener("change", renderFontGrid);

    // Drive settings
    $("driveRefreshBtn").addEventListener("click", refreshDriveStatus);
    $("driveMountSelect").addEventListener("change", (e) => {
      if (e.target.value) $("driveCustomPathInput").value = e.target.value;
    });
    $("driveSaveBtn").addEventListener("click", async () => {
      try {
        await S().apiFetch("/api/drive/config", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            auto_sync: $("driveAutoSyncSwitch").checked,
            folder_name: $("driveFolderInput").value.trim() || "PFS",
            custom_mount_path: $("driveCustomPathInput").value.trim(),
          }),
        });
        await refreshDriveStatus();
        S().showToast("Đã lưu cấu hình Google Drive.");
      } catch (err) {
        S().showToast(err.message);
      }
    });
    $("driveSyncAllBtn").addEventListener("click", async () => {
      try {
        const res = await S().apiFetch("/api/drive/sync/all", { method: "POST" });
        S().showToast(`Đã đồng bộ ${res.counts?.files_total || 0} tệp lên Drive.`);
      } catch (err) {
        S().showToast(err.message);
      }
    });
    $("driveOpenBtn").addEventListener("click", async () => {
      try {
        const res = await S().apiFetch("/api/drive/open-folder", { method: "POST" });
        if (res.url) window.open(res.url, "_blank");
      } catch (err) {
        S().showToast(err.message);
      }
    });
  }

  window.FlowAgency = {
    init: async () => {
      wireBrandAndDrive();
      refreshDriveStatus();
    },
    openViewer,
    openBrandDrawer,
    refreshDriveStatus,
  };
})();
