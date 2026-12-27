/* Flow Studio v0.3 Agency Edition: Brand Kits, Creative Boards, and Live SVG Typography / RGBA Layers */

(function () {
  const agState = {
    activeWorkspace: "studio",
    brandKits: [],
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
    typoSubTab: "svg",
  };

  function S() {
    return window.FlowStudio;
  }

  function switchWorkspace(ws) {
    agState.activeWorkspace = ws;
    document.querySelectorAll(".ws-tab").forEach((b) => b.classList.toggle("active", b.dataset.ws === ws));
    document.querySelectorAll(".ws-pane").forEach((p) => p.classList.toggle("hidden", p.id !== `ws-${ws}`));
    if (ws === "typography") {
      populateLayerSourceDropdown();
    }
  }

  // ==================== BRAND KITS ====================

  async function refreshBrandKits() {
    const data = await S().apiFetch("/api/brand-kits");
    agState.brandKits = data.kits || [];
    renderBrandKitSelects();
    renderBrandKitsGrid();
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

  function renderBrandKitsGrid() {
    const grid = document.getElementById("brandKitsGrid");
    const countEl = document.getElementById("brandKitsCount");
    if (!grid) return;
    const esc = S().escapeHtml;
    countEl.textContent = `${agState.brandKits.length}`;

    grid.innerHTML = agState.brandKits
      .map((k) => {
        const swatches = [k.primary_hex, k.secondary_hex, k.accent_hex]
          .map(
            (hex) => `
            <div class="swatch-chip">
              <div class="swatch-box" style="background:${esc(hex)}"></div>
              <span class="swatch-code">${esc(hex)}</span>
            </div>`
          )
          .join("");
        const assetsHtml = (k.assets || [])
          .map(
            (a) => `
            <div class="bk-asset-thumb" title="${esc(a.name)} (${esc(a.role)})">
              <img src="${a.url}" alt="${esc(a.name)}" />
              <button type="button" class="bk-asset-del" data-del-asset="${a.id}" data-kit="${k.id}">✕</button>
            </div>`
          )
          .join("");

        return `
          <article class="bk-card">
            <div class="bk-head">
              <div>
                <h3 class="bk-title">${esc(k.name)}</h3>
                <div class="bk-client">${esc(k.client || "Client Brand")} · Font: ${esc(k.headline_font)}</div>
              </div>
              <div style="display:flex;gap:6px;">
                <button type="button" class="btn btn-ghost btn-sm" data-edit-kit="${k.id}">Sửa</button>
                <button type="button" class="btn btn-ghost btn-sm" data-del-kit="${k.id}" style="color:#fca5a5;">Xóa</button>
              </div>
            </div>
            <div class="swatch-bar">${swatches}</div>
            ${k.tone ? `<p class="helper-text">${esc(k.tone)}</p>` : ""}
            <div>
              <div class="mini-label">Tài sản tham chiếu (${(k.assets || []).length}/14 ảnh)</div>
              ${assetsHtml ? `<div class="bk-assets-grid">${assetsHtml}</div>` : `<p class="helper-text">Chưa có packshot/logo/nhân vật tham chiếu.</p>`}
            </div>
            <div class="bk-upload-row">
              <select class="inline-select" data-upload-role="${k.id}">
                <option value="product">Sản phẩm</option>
                <option value="character">Nhân vật</option>
                <option value="logo">Logo</option>
                <option value="texture">Chất liệu</option>
              </select>
              <label class="btn btn-secondary btn-sm" style="cursor:pointer;">
                + Tải ảnh tham chiếu
                <input type="file" accept="image/*" style="display:none;" data-upload-kit="${k.id}" />
              </label>
            </div>
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-edit-kit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = agState.brandKits.find((x) => x.id === btn.dataset.editKit);
        if (!k) return;
        document.getElementById("bkIdInput").value = k.id;
        document.getElementById("bkNameInput").value = k.name;
        document.getElementById("bkClientInput").value = k.client || "";
        document.getElementById("bkHex1").value = k.primary_hex;
        document.getElementById("bkHex2").value = k.secondary_hex;
        document.getElementById("bkHex3").value = k.accent_hex;
        document.getElementById("bkHeadlineFont").value = k.headline_font;
        document.getElementById("bkBodyFont").value = k.body_font;
        document.getElementById("bkToneInput").value = k.tone || "";
      });
    });

    grid.querySelectorAll("[data-del-kit]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await S().apiFetch(`/api/brand-kits/${btn.dataset.delKit}`, { method: "DELETE" });
        S().showToast("Đã xóa Brand Kit.");
        await refreshBrandKits();
      });
    });

    grid.querySelectorAll("[data-del-asset]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await S().apiFetch(`/api/brand-kits/${btn.dataset.kit}/assets/${btn.dataset.delAsset}`, { method: "DELETE" });
        S().showToast("Đã xóa ảnh tham chiếu.");
        await refreshBrandKits();
      });
    });

    grid.querySelectorAll("[data-upload-kit]").forEach((input) => {
      input.addEventListener("change", async () => {
        const file = input.files?.[0];
        if (!file) return;
        const kitId = input.dataset.uploadKit;
        const roleSel = grid.querySelector(`[data-upload-role="${kitId}"]`);
        const role = roleSel ? roleSel.value : "product";
        const reader = new FileReader();
        reader.onload = async () => {
          try {
            await S().apiFetch(`/api/brand-kits/${kitId}/assets`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                name: file.name.replace(/\.[^.]+$/, ""),
                role,
                filename: file.name,
                data_base64: reader.result,
              }),
            });
            S().showToast(`Đã thêm ảnh tham chiếu "${file.name}" vào Brand Kit.`);
            await refreshBrandKits();
          } catch (err) {
            S().showToast(err.message);
          }
        };
        reader.readAsDataURL(file);
      });
    });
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
    const delBtn = document.getElementById("deleteBoardBtn");
    const esc = S().escapeHtml;

    countEl.textContent = `${agState.boards.length}`;
    if (!agState.boards.length) {
      picker.innerHTML = `<option value="">Chưa có Board nào</option>`;
      canvas.classList.add("hidden");
      empty.classList.remove("hidden");
      dlBtn.classList.add("hidden");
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
              <span class="badge">${esc(f.camera_note || board.aspect)}</span>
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

  function populateLayerSourceDropdown() {
    const sel = document.getElementById("layerSourceSelect");
    if (!sel) return;
    const esc = S().escapeHtml;
    const cur = sel.value;
    const items = S().state.gallery || [];
    sel.innerHTML =
      `<option value="">-- Chọn 1 ảnh đã tạo --</option>` +
      items
        .map((img) => `<option value="${img.id}">${esc((img.subject || img.prompt).slice(0, 60))} (${img.scale.toUpperCase()})</option>`)
        .join("");
    if (cur) sel.value = cur;
  }

  async function refreshTypography() {
    const [svgData, layerData] = await Promise.all([
      S().apiFetch("/api/typography/svgs"),
      S().apiFetch("/api/typography/layers"),
    ]);
    agState.svgs = svgData.svgs || [];
    agState.layerSets = layerData.layer_sets || [];
    renderTypoHistory();

    if (agState.typoSubTab === "svg" && agState.svgs.length) {
      if (!agState.activeSvgId || !agState.svgs.some((s) => s.id === agState.activeSvgId)) {
        agState.activeSvgId = agState.svgs[0].id;
      }
      await loadSvgIntoEditor(agState.activeSvgId);
    } else if (agState.typoSubTab === "layers" && agState.layerSets.length) {
      if (!agState.activeLayerSetId) agState.activeLayerSetId = agState.layerSets[0].id;
      renderLayerSetWorkspace(agState.activeLayerSetId);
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
      .map(
        (it) => `
        <button type="button" class="compact-item ${(it.kind === "svg" && it.id === agState.activeSvgId) || (it.kind === "layers" && it.id === agState.activeLayerSetId) ? "active" : ""}" data-typo-kind="${it.kind}" data-typo-id="${it.id}">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(it.title)}</span>
          <span class="badge">${esc(it.badge)}</span>
        </button>`
      )
      .join("");

    list.querySelectorAll(".compact-item").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (btn.dataset.typoKind === "svg") {
          agState.activeSvgId = btn.dataset.typoId;
          await loadSvgIntoEditor(agState.activeSvgId);
        } else {
          agState.activeLayerSetId = btn.dataset.typoId;
          renderLayerSetWorkspace(agState.activeLayerSetId);
        }
        renderTypoHistory();
      });
    });
  }

  async function loadSvgIntoEditor(designId) {
    const rec = agState.svgs.find((s) => s.id === designId);
    if (!rec) return;
    document.getElementById("typoEmpty").classList.add("hidden");
    document.getElementById("layersResultWorkspace").classList.add("hidden");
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
    document.getElementById("layersResultWorkspace").classList.remove("hidden");

    document.getElementById("activeLayersTitle").textContent = `Các Layer RGBA · ${lset.label || "Ảnh"}`;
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
      btn.addEventListener("click", () => {
        agState.typoSubTab = btn.dataset.sub;
        document.querySelectorAll(".typo-subtab").forEach((b) => b.classList.toggle("active", b === btn));
        document.getElementById("svgGenerateForm").classList.toggle("hidden", agState.typoSubTab !== "svg");
        document.getElementById("layersDecomposeForm").classList.toggle("hidden", agState.typoSubTab !== "layers");
        if (agState.typoSubTab === "layers") populateLayerSourceDropdown();
      });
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

    document.getElementById("layersDecomposeForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const recId = document.getElementById("layerSourceSelect").value;
      if (!recId) return;
      await triggerDecomposeFromGallery(recId, document.getElementById("layerPromptInput").value.trim());
    });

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

    // Brand Kit Form
    document.getElementById("brandKitForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await S().apiFetch("/api/brand-kits", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            id: document.getElementById("bkIdInput").value || null,
            name: document.getElementById("bkNameInput").value.trim(),
            client: document.getElementById("bkClientInput").value.trim(),
            primary_hex: document.getElementById("bkHex1").value,
            secondary_hex: document.getElementById("bkHex2").value,
            accent_hex: document.getElementById("bkHex3").value,
            headline_font: document.getElementById("bkHeadlineFont").value.trim(),
            body_font: document.getElementById("bkBodyFont").value.trim(),
            tone: document.getElementById("bkToneInput").value.trim(),
          }),
        });
        S().showToast("Đã lưu Brand Kit!");
        document.getElementById("bkIdInput").value = "";
        await refreshBrandKits();
      } catch (err) {
        S().showToast(err.message);
      }
    });

    document.getElementById("bkResetBtn").addEventListener("click", () => {
      document.getElementById("brandKitForm").reset();
      document.getElementById("bkIdInput").value = "";
    });
  }

  async function triggerDecomposeFromGallery(recordId, prompt = "") {
    switchWorkspace("typography");
    agState.typoSubTab = "layers";
    document.querySelectorAll(".typo-subtab").forEach((b) => b.classList.toggle("active", b.dataset.sub === "layers"));
    document.getElementById("svgGenerateForm").classList.add("hidden");
    document.getElementById("layersDecomposeForm").classList.remove("hidden");

    try {
      const settings = S().getSettingsPayload();
      await S().apiFetch("/api/typography/layers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          record_id: recordId,
          prompt: prompt || null,
          ...settings,
        }),
      });
      S().showToast("Đang tách ảnh thành các lớp PNG trong suốt (RGBA)...");
      await S().refreshJobs();
    } catch (err) {
      S().showToast(err.message);
    }
  }

  window.FlowAgency = {
    init: async () => {
      wireAgencyEvents();
      renderBoardTypes();
      populateBoardSelects();
      await Promise.all([refreshBrandKits(), refreshBoards(), refreshTypography()]);
    },
    onJobsUpdated: async () => {
      await Promise.all([refreshBoards(), refreshTypography()]);
    },
    getSelectedStudioBrandId: () => agState.selectedStudioBrandId,
    getSelectedStudioRefIds: () => Array.from(agState.selectedStudioRefIds),
    triggerDecomposeFromGallery,
  };
})();
