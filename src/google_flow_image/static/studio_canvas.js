/* PFS v1.4.0 — Interactive Depth SVG Studio, Motion 2.5D / HyperFrames Modal & Canva Bridge */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const S = () => window.FlowStudio;
  const mediaUrl = (u) => (S()?.mediaUrl ? S().mediaUrl(u) : u);

  let activeSvgRec = null;
  let svgDoc = null;
  let selectedEl = null;
  let undoStack = [];
  let redoStack = [];
  let showSafeZone = false;
  let liveRegionEl = null;

  const SVG_NS = "http://www.w3.org/2000/svg";

  function announce(msg) {
    if (!liveRegionEl) {
      liveRegionEl = document.createElement("div");
      liveRegionEl.className = "sr-only";
      liveRegionEl.setAttribute("aria-live", "polite");
      document.body.appendChild(liveRegionEl);
    }
    liveRegionEl.textContent = msg;
    clearTimeout(announce._t);
    announce._t = setTimeout(() => {
      if (liveRegionEl) liveRegionEl.textContent = "";
    }, 1200);
  }

  function normalizeHex(val) {
    if (typeof val === "string" && /^#[0-9a-f]{6}$/i.test(val.trim())) return val.trim();
    return "#ffffff";
  }

  function rewriteSvgMediaHrefs(root) {
    if (!root) return;
    root.querySelectorAll("image").forEach((img) => {
      const raw = img.getAttribute("href") || img.getAttribute("xlink:href") || "";
      if (raw.startsWith("/files/")) {
        img.dataset.origHref = raw;
        img.setAttribute("href", mediaUrl(raw));
      }
    });
  }

  function serializeSvgForSave(root) {
    const clone = root.cloneNode(true);
    // Remove transient selection/snap overlays before persisting
    clone.querySelectorAll("[data-editor-overlay='true']").forEach((n) => n.remove());
    // Restore canonical /files/ hrefs so PPTX & HyperFrames builders read cleanly
    clone.querySelectorAll("image").forEach((img) => {
      if (img.dataset.origHref) {
        img.setAttribute("href", img.dataset.origHref);
        delete img.dataset.origHref;
      } else {
        const h = img.getAttribute("href") || "";
        if (h.startsWith("/api/media/")) {
          img.setAttribute("href", "/files/" + h.slice("/api/media/".length));
        } else if (h.startsWith("/static/media/")) {
          img.setAttribute("href", "/files/" + h.slice("/static/media/".length));
        }
      }
    });
    return new XMLSerializer().serializeToString(clone);
  }

  function getSvgCoords(svg, clientX, clientY) {
    const pt = svg.createSVGPoint();
    pt.x = clientX;
    pt.y = clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return { x: 0, y: 0 };
    const p = pt.matrixTransform(ctm.inverse());
    return { x: p.x, y: p.y };
  }

  function getViewBox(svg) {
    const vb = (svg.getAttribute("viewBox") || "0 0 900 1200").trim().split(/[\s,]+/).map(Number);
    if (vb.length === 4 && vb.every((n) => Number.isFinite(n))) {
      return { x: vb[0], y: vb[1], w: vb[2], h: vb[3] };
    }
    return { x: 0, y: 0, w: 900, h: 1200 };
  }

  function pushUndo() {
    if (!svgDoc) return;
    undoStack.push(serializeSvgForSave(svgDoc));
    if (undoStack.length > 30) undoStack.shift();
    redoStack = [];
    updateHistoryButtons();
  }

  function updateHistoryButtons() {
    const u = $("svUndoBtn");
    const r = $("svRedoBtn");
    if (u) u.disabled = undoStack.length <= 1;
    if (r) r.disabled = redoStack.length === 0;
  }

  function restoreSnapshot(xml) {
    const stage = $("svStage");
    if (!stage || !xml) return;
    stage.innerHTML = xml;
    svgDoc = stage.querySelector("svg");
    if (!svgDoc) return;
    rewriteSvgMediaHrefs(svgDoc);
    selectedEl = null;
    wireSvgInteractions();
    renderOverlays();
    refreshInspector();
    refreshLayerStack();
    updateHistoryButtons();
  }

  function getTextValue(textEl) {
    const tspans = Array.from(textEl.querySelectorAll("tspan"));
    if (tspans.length) return tspans.map((t) => t.textContent || "").join("\n");
    return textEl.textContent || "";
  }

  function setTextValue(textEl, val) {
    const lines = String(val || "").split("\n");
    const ax = textEl.getAttribute("x") || "0";
    const fsize = parseFloat(textEl.getAttribute("font-size") || "48");
    const lh = Math.round(fsize * 1.06);
    if (lines.length <= 1) {
      textEl.innerHTML = "";
      textEl.textContent = lines[0] || "";
    } else {
      textEl.innerHTML = "";
      lines.forEach((line, i) => {
        const ts = document.createElementNS(SVG_NS, "tspan");
        ts.setAttribute("x", ax);
        ts.setAttribute("dy", i === 0 ? "0" : String(lh));
        ts.textContent = line;
        textEl.appendChild(ts);
      });
    }
  }

  function getTranslate(el) {
    const tr = el.getAttribute("transform") || "";
    const m = tr.match(/translate\(\s*([+-]?[0-9.]+)(?:[\s,]+([+-]?[0-9.]+))?\s*\)/);
    if (!m) return { x: 0, y: 0 };
    return { x: parseFloat(m[1]) || 0, y: parseFloat(m[2]) || 0 };
  }

  function moveElementTo(el, nx, ny) {
    const tag = el.tagName.toLowerCase();
    if (tag === "text") {
      el.setAttribute("x", String(Math.round(nx)));
      el.setAttribute("y", String(Math.round(ny)));
      el.querySelectorAll("tspan").forEach((ts) => ts.setAttribute("x", String(Math.round(nx))));
    } else {
      el.setAttribute("x", String(Math.round(nx)));
      el.setAttribute("y", String(Math.round(ny)));
    }
  }

  function getElementAnchorXY(el) {
    return {
      x: parseFloat(el.getAttribute("x") || "0") || 0,
      y: parseFloat(el.getAttribute("y") || "0") || 0,
    };
  }

  function renderOverlays(snapX = null, snapY = null) {
    if (!svgDoc) return;
    svgDoc.querySelectorAll("[data-editor-overlay='true']").forEach((n) => n.remove());
    const vb = getViewBox(svgDoc);
    const og = document.createElementNS(SVG_NS, "g");
    og.setAttribute("data-editor-overlay", "true");
    og.style.pointerEvents = "none";

    // Optional 9:16 / 16:9 Broadcast Safe Zone overlay (motion-package-factory spec)
    if (showSafeZone) {
      const isVert = vb.h > vb.w;
      const ml = isVert ? vb.w * 0.07 : vb.w * 0.05;
      const mr = isVert ? vb.w * 0.12 : vb.w * 0.05;
      const mt = isVert ? vb.h * 0.14 : vb.h * 0.07;
      const mb = isVert ? vb.h * 0.20 : vb.h * 0.08;
      const r = document.createElementNS(SVG_NS, "rect");
      r.setAttribute("x", String(ml));
      r.setAttribute("y", String(mt));
      r.setAttribute("width", String(vb.w - ml - mr));
      r.setAttribute("height", String(vb.h - mt - mb));
      r.setAttribute("fill", "none");
      r.setAttribute("stroke", "#81C995");
      r.setAttribute("stroke-width", "2.5");
      r.setAttribute("stroke-dasharray", "12 8");
      og.appendChild(r);

      const lbl = document.createElementNS(SVG_NS, "text");
      lbl.setAttribute("x", String(ml + 12));
      lbl.setAttribute("y", String(mt + 24));
      lbl.setAttribute("fill", "#81C995");
      lbl.setAttribute("font-size", String(Math.max(14, Math.round(vb.w * 0.02))));
      lbl.setAttribute("font-weight", "600");
      lbl.textContent = isVert ? "SAFE ZONE 9:16 (Reels/TikTok)" : "ACTION SAFE 90%";
      og.appendChild(lbl);
    }

    // Smart center snap guides
    if (snapX !== null) {
      const ln = document.createElementNS(SVG_NS, "line");
      ln.setAttribute("x1", String(snapX));
      ln.setAttribute("x2", String(snapX));
      ln.setAttribute("y1", "0");
      ln.setAttribute("y2", String(vb.h));
      ln.setAttribute("stroke", "#A8C7FA");
      ln.setAttribute("stroke-width", "2");
      ln.setAttribute("stroke-dasharray", "8 6");
      og.appendChild(ln);
    }
    if (snapY !== null) {
      const ln = document.createElementNS(SVG_NS, "line");
      ln.setAttribute("x1", "0");
      ln.setAttribute("x2", String(vb.w));
      ln.setAttribute("y1", String(snapY));
      ln.setAttribute("y2", String(snapY));
      ln.setAttribute("stroke", "#A8C7FA");
      ln.setAttribute("stroke-width", "2");
      ln.setAttribute("stroke-dasharray", "8 6");
      og.appendChild(ln);
    }

    // Selection bounding box & corner handles
    if (selectedEl && svgDoc.contains(selectedEl)) {
      try {
        const bb = selectedEl.getBBox();
        const pad = 8;
        const box = document.createElementNS(SVG_NS, "rect");
        box.setAttribute("x", String(bb.x - pad));
        box.setAttribute("y", String(bb.y - pad));
        box.setAttribute("width", String(bb.width + pad * 2));
        box.setAttribute("height", String(bb.height + pad * 2));
        box.setAttribute("fill", "none");
        box.setAttribute("stroke", "#A8C7FA");
        box.setAttribute("stroke-width", "2.5");
        box.setAttribute("rx", "6");
        og.appendChild(box);
        const hs = 10;
        [
          [bb.x - pad, bb.y - pad],
          [bb.x + bb.width + pad, bb.y - pad],
          [bb.x - pad, bb.y + bb.height + pad],
          [bb.x + bb.width + pad, bb.y + bb.height + pad],
        ].forEach(([hx, hy]) => {
          const hnd = document.createElementNS(SVG_NS, "rect");
          hnd.setAttribute("x", String(hx - hs / 2));
          hnd.setAttribute("y", String(hy - hs / 2));
          hnd.setAttribute("width", String(hs));
          hnd.setAttribute("height", String(hs));
          hnd.setAttribute("rx", "2");
          hnd.setAttribute("fill", "#FFFFFF");
          hnd.setAttribute("stroke", "#0B57D0");
          hnd.setAttribute("stroke-width", "2");
          og.appendChild(hnd);
        });
      } catch {}
    }

    svgDoc.appendChild(og);
  }

  function wireSvgInteractions() {
    if (!svgDoc) return;
    const vb = getViewBox(svgDoc);
    const draggables = Array.from(svgDoc.querySelectorAll("text, image[data-draggable='true'], #img-subject-hero, #img-brand-logo"));
    draggables.forEach((el) => {
      el.classList.add("canvas-draggable");
      el.setAttribute("tabindex", "0");
      el.setAttribute("role", "button");
      el.setAttribute("aria-label", el.tagName.toLowerCase() === "text" ? `Chữ: ${getTextValue(el).slice(0, 28)}. Dùng phím mũi tên để dịch chuyển.` : "Chủ thể hoặc logo. Dùng phím mũi tên để dịch chuyển.");

      let dragging = false;
      let startPt = { x: 0, y: 0 };
      let origAnchor = { x: 0, y: 0 };
      let moved = false;

      el.onpointerdown = (e) => {
        if (e.button !== 0) return;
        e.stopPropagation();
        selectElement(el);
        dragging = true;
        moved = false;
        startPt = getSvgCoords(svgDoc, e.clientX, e.clientY);
        origAnchor = getElementAnchorXY(el);
        try {
          el.setPointerCapture(e.pointerId);
        } catch {}
        el.classList.add("dragging");
      };

      el.onpointermove = (e) => {
        if (!dragging) return;
        const pt = getSvgCoords(svgDoc, e.clientX, e.clientY);
        const dx = pt.x - startPt.x;
        const dy = pt.y - startPt.y;
        if (Math.hypot(dx, dy) > 2) moved = true;
        let nx = origAnchor.x + dx;
        let ny = origAnchor.y + dy;
        let snapX = null;
        let snapY = null;
        if (Math.abs(nx - vb.w * 0.5) < 18) {
          nx = vb.w * 0.5;
          snapX = vb.w * 0.5;
        }
        if (Math.abs(ny - vb.h * 0.5) < 18) {
          ny = vb.h * 0.5;
          snapY = vb.h * 0.5;
        }
        moveElementTo(el, nx, ny);
        if ($("svXVal") && selectedEl === el) $("svXVal").value = String(Math.round(nx));
        if ($("svYVal") && selectedEl === el) $("svYVal").value = String(Math.round(ny));
        renderOverlays(snapX, snapY);
      };

      const stopDrag = () => {
        if (!dragging) return;
        dragging = false;
        el.classList.remove("dragging");
        if (moved) {
          pushUndo();
          announce("Đã di chuyển thành phần.");
        }
        renderOverlays();
      };
      el.onpointerup = stopDrag;
      el.onpointercancel = stopDrag;
      el.onlostpointercapture = stopDrag;

      el.ondblclick = (e) => {
        if (el.tagName.toLowerCase() !== "text") return;
        e.stopPropagation();
        selectElement(el);
        $("svTextVal")?.focus();
        $("svTextVal")?.select?.();
      };

      el.onkeydown = (e) => {
        if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
        e.preventDefault();
        const step = e.shiftKey ? 20 : 5;
        const cur = getElementAnchorXY(el);
        let nx = cur.x;
        let ny = cur.y;
        if (e.key === "ArrowLeft") nx -= step;
        if (e.key === "ArrowRight") nx += step;
        if (e.key === "ArrowUp") ny -= step;
        if (e.key === "ArrowDown") ny += step;
        moveElementTo(el, nx, ny);
        selectElement(el);
        pushUndo();
        announce("Đã dịch chuyển bằng phím mũi tên.");
      };
    });

    svgDoc.onclick = (e) => {
      if (e.target === svgDoc) {
        selectedEl = null;
        renderOverlays();
        refreshInspector();
      }
    };
  }

  function findGroupFor(el) {
    if (!el || !svgDoc) return null;
    let cur = el;
    while (cur && cur.parentElement && cur.parentElement !== svgDoc) {
      cur = cur.parentElement;
    }
    return cur && cur.parentElement === svgDoc ? cur : null;
  }

  function isBehindSubject(el) {
    const grp = findGroupFor(el);
    const subj = svgDoc?.querySelector("#layer-subject-hero, [data-role='subject']");
    if (!grp || !subj) return false;
    const kids = Array.from(svgDoc.children);
    return kids.indexOf(grp) < kids.indexOf(subj);
  }

  function toggleDepthBehindSubject() {
    if (!selectedEl || !svgDoc) return;
    const grp = findGroupFor(selectedEl);
    const subj = svgDoc.querySelector("#layer-subject-hero, [data-role='subject']");
    if (!grp || !subj || grp === subj) {
      S().showToast("Không tìm thấy lớp Chủ thể (Layer 1) để đặt Depth.");
      return;
    }
    if (isBehindSubject(selectedEl)) {
      // Bring to front above subject
      svgDoc.insertBefore(grp, subj.nextSibling);
      grp.setAttribute("data-role", "text-front");
      S().showToast("Đã đưa chữ lên phía trước chủ thể.");
    } else {
      // Send cleanly BEHIND subject (above Layer 0 background!)
      svgDoc.insertBefore(grp, subj);
      grp.setAttribute("data-role", "text-behind");
      S().showToast("Đã đặt chữ phía SAU chủ thể (Depth Effect).");
    }
    pushUndo();
    refreshInspector();
    refreshLayerStack();
    renderOverlays();
  }

  function selectElement(el) {
    selectedEl = el;
    refreshInspector();
    renderOverlays();
  }

  function refreshInspector() {
    const insp = $("svInspector");
    const pills = $("svTextPills");
    if (!insp || !pills || !svgDoc) return;

    const texts = Array.from(svgDoc.querySelectorAll("text")).filter((t) => !t.closest("[data-editor-overlay='true']"));
    pills.innerHTML = texts
      .map((t, i) => {
        const isSel = t === selectedEl;
        return `<button type="button" class="chip ${isSel ? "active" : ""}" data-tidx="${i}">${S().escapeHtml(getTextValue(t).trim().slice(0, 18) || `Chữ ${i + 1}`)}</button>`;
      })
      .join("");
    pills.querySelectorAll("[data-tidx]").forEach((btn) => {
      btn.addEventListener("click", () => selectElement(texts[Number(btn.dataset.tidx)]));
    });

    if (!selectedEl) {
      insp.classList.add("hidden");
      return;
    }
    insp.classList.remove("hidden");
    const isText = selectedEl.tagName.toLowerCase() === "text";
    $("svTextOnlyFields")?.classList.toggle("hidden", !isText);
    const anc = getElementAnchorXY(selectedEl);
    $("svXVal").value = String(Math.round(anc.x));
    $("svYVal").value = String(Math.round(anc.y));

    const depthBtn = $("svToggleDepthBtn");
    if (depthBtn) {
      const hasSubj = Boolean(svgDoc.querySelector("#layer-subject-hero, [data-role='subject']"));
      depthBtn.classList.toggle("hidden", !hasSubj || selectedEl.id === "img-subject-hero");
      const behind = isBehindSubject(selectedEl);
      depthBtn.textContent = behind ? "Đưa chữ lên trước chủ thể" : "Đặt chữ sau chủ thể (Depth)";
      depthBtn.classList.toggle("btn-primary", behind);
      depthBtn.classList.toggle("btn-secondary", !behind);
    }

    if (isText) {
      $("svTextVal").value = getTextValue(selectedEl);
      $("svSizeVal").value = String(Math.round(parseFloat(selectedEl.getAttribute("font-size") || "48")));
      $("svColorVal").value = normalizeHex(selectedEl.getAttribute("fill") || "#ffffff");
      const align = (selectedEl.getAttribute("text-anchor") || "start").toLowerCase();
      document.querySelectorAll("[data-sv-align]").forEach((b) => b.classList.toggle("active", b.dataset.svAlign === align));
    }
  }

  function refreshLayerStack() {
    const stack = $("svLayerList");
    if (!stack || !svgDoc) return;
    const kids = Array.from(svgDoc.children).filter(
      (c) => !["defs"].includes(c.tagName.toLowerCase()) && c.getAttribute("data-editor-overlay") !== "true"
    );
    // Display top-most layer first (Figma/Canva visual stack order)
    const rows = kids.map((el, domIdx) => ({ el, domIdx })).reverse();
    stack.innerHTML = rows
      .map(
        ({ el, domIdx }) => `
        <div class="layer-stack-row">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${S().escapeHtml(el.getAttribute("data-layer-name") || el.id || el.tagName)}</span>
          <div style="display:flex;gap:3px;flex-shrink:0;">
            <button type="button" class="btn btn-ghost btn-sm" style="padding:0 7px;height:24px;" data-vis="${domIdx}" title="Ẩn/hiện">${el.getAttribute("visibility") === "hidden" ? "Hiện" : "Ẩn"}</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:0 6px;height:24px;" data-move="${domIdx}" data-dir="1" title="Đưa lên trên">↑</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:0 6px;height:24px;" data-move="${domIdx}" data-dir="-1" title="Đẩy xuống dưới">↓</button>
          </div>
        </div>`
      )
      .join("");

    stack.querySelectorAll("[data-vis]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const el = kids[Number(btn.dataset.vis)];
        if (!el) return;
        if (el.getAttribute("visibility") === "hidden") el.removeAttribute("visibility");
        else el.setAttribute("visibility", "hidden");
        pushUndo();
        refreshLayerStack();
      });
    });

    stack.querySelectorAll("[data-move]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.move);
        const dir = Number(btn.dataset.dir);
        const el = kids[idx];
        const target = kids[idx + dir];
        if (!el || !target) return;
        if (dir < 0) svgDoc.insertBefore(el, target);
        else svgDoc.insertBefore(target, el);
        pushUndo();
        refreshLayerStack();
        refreshInspector();
        renderOverlays();
      });
    });
  }

  function applyPresetLockup(presetId) {
    if (!svgDoc) return;
    const vb = getViewBox(svgDoc);
    const hl = svgDoc.querySelector("#text-headline");
    const sub = svgDoc.querySelector("#text-subheadline");
    const cta = svgDoc.querySelector("#text-cta");
    const subj = svgDoc.querySelector("#layer-subject-hero, [data-role='subject']");
    const hlGrp = hl ? findGroupFor(hl) : null;

    if (presetId === "magazine_depth") {
      if (hl) {
        hl.setAttribute("text-anchor", "middle");
        hl.setAttribute("font-size", String(Math.round(Math.min(vb.w * 0.145, vb.h * 0.125))));
        moveElementTo(hl, vb.w * 0.5, vb.h * 0.21);
      }
      if (hlGrp && subj) svgDoc.insertBefore(hlGrp, subj);
      if (sub) {
        sub.setAttribute("text-anchor", "middle");
        moveElementTo(sub, vb.w * 0.5, vb.h * 0.82);
      }
    } else if (presetId === "hero_split") {
      if (hl) {
        hl.setAttribute("text-anchor", "start");
        hl.setAttribute("font-size", String(Math.round(Math.min(vb.w * 0.088, vb.h * 0.08))));
        moveElementTo(hl, vb.w * 0.08, vb.h * 0.18);
      }
      if (hlGrp && subj) svgDoc.insertBefore(hlGrp, subj.nextSibling);
      if (sub) {
        sub.setAttribute("text-anchor", "start");
        moveElementTo(sub, vb.w * 0.08, vb.h * 0.26);
      }
    } else if (presetId === "luxury_center") {
      if (hl) {
        hl.setAttribute("text-anchor", "middle");
        hl.setAttribute("font-size", String(Math.round(Math.min(vb.w * 0.095, vb.h * 0.082))));
        moveElementTo(hl, vb.w * 0.5, vb.h * 0.15);
      }
      if (sub) {
        sub.setAttribute("text-anchor", "middle");
        moveElementTo(sub, vb.w * 0.5, vb.h * 0.78);
      }
    } else if (presetId === "reels_safe") {
      showSafeZone = true;
      if (hl) {
        hl.setAttribute("text-anchor", "middle");
        hl.setAttribute("font-size", String(Math.round(Math.min(vb.w * 0.11, vb.h * 0.09))));
        moveElementTo(hl, vb.w * 0.5, vb.h * 0.24);
      }
      if (sub) {
        sub.setAttribute("text-anchor", "middle");
        moveElementTo(sub, vb.w * 0.5, vb.h * 0.72);
      }
    } else if (presetId === "lower_third") {
      if (hl) {
        hl.setAttribute("text-anchor", "start");
        hl.setAttribute("font-size", String(Math.round(Math.min(vb.w * 0.068, vb.h * 0.06))));
        moveElementTo(hl, vb.w * 0.08, vb.h * 0.78);
      }
      if (hlGrp && subj) svgDoc.insertBefore(hlGrp, subj.nextSibling);
      if (sub) {
        sub.setAttribute("text-anchor", "start");
        moveElementTo(sub, vb.w * 0.08, vb.h * 0.84);
      }
    } else if (presetId === "endcard") {
      if (hl) {
        hl.setAttribute("text-anchor", "middle");
        hl.setAttribute("font-size", String(Math.round(Math.min(vb.w * 0.105, vb.h * 0.095))));
        moveElementTo(hl, vb.w * 0.5, vb.h * 0.44);
      }
      if (hlGrp && subj) svgDoc.insertBefore(hlGrp, subj.nextSibling);
      if (sub) {
        sub.setAttribute("text-anchor", "middle");
        moveElementTo(sub, vb.w * 0.5, vb.h * 0.53);
      }
      if (cta) {
        cta.setAttribute("text-anchor", "middle");
      }
    }
    pushUndo();
    refreshInspector();
    refreshLayerStack();
    renderOverlays();
    S().showToast("Đã áp dụng bố cục Agency.");
  }

  function addNewTextLayer() {
    if (!svgDoc) return;
    const vb = getViewBox(svgDoc);
    const g = document.createElementNS(SVG_NS, "g");
    const uid = Math.random().toString(36).slice(2, 6);
    g.setAttribute("id", `layer-text-${uid}`);
    g.setAttribute("data-layer-name", "Chữ mới (Live Text)");
    g.setAttribute("data-role", "text-front");
    const t = document.createElementNS(SVG_NS, "text");
    t.setAttribute("id", `text-${uid}`);
    t.setAttribute("x", String(Math.round(vb.w * 0.5)));
    t.setAttribute("y", String(Math.round(vb.h * 0.36)));
    t.setAttribute("text-anchor", "middle");
    t.setAttribute("fill", "#FFFFFF");
    t.setAttribute("font-family", "Montserrat, Be Vietnam Pro, sans-serif");
    t.setAttribute("font-size", String(Math.round(vb.w * 0.065)));
    t.setAttribute("font-weight", "700");
    t.setAttribute("data-draggable", "true");
    t.textContent = "TIÊU ĐỀ MỚI";
    g.appendChild(t);
    svgDoc.appendChild(g);
    wireSvgInteractions();
    selectElement(t);
    pushUndo();
    refreshLayerStack();
    renderOverlays();
  }

  function injectBrandLogoLayer() {
    if (!svgDoc) return;
    const kitId = S().state.brandKitId;
    const kit = S().state.brandKits.find((k) => k.id === kitId) || S().state.brandKits[0];
    const logo = kit?.assets?.find((a) => a.role === "logo");
    if (!logo || !logo.url) {
      S().showToast("Hãy tải Logo PNG/SVG trong Brand Kit trước.");
      return;
    }
    const vb = getViewBox(svgDoc);
    const g = document.createElementNS(SVG_NS, "g");
    g.setAttribute("id", `layer-brand-logo-${Date.now().toString(36).slice(-4)}`);
    g.setAttribute("data-layer-name", `Logo · ${logo.name}`);
    g.setAttribute("data-role", "brand-logo");
    const img = document.createElementNS(SVG_NS, "image");
    img.setAttribute("id", "img-brand-logo");
    img.setAttribute("href", mediaUrl(logo.url));
    img.dataset.origHref = logo.url;
    img.setAttribute("x", String(Math.round(vb.w * 0.06)));
    img.setAttribute("y", String(Math.round(vb.h * 0.05)));
    img.setAttribute("width", String(Math.round(vb.w * 0.16)));
    img.setAttribute("height", String(Math.round(vb.w * 0.08)));
    img.setAttribute("preserveAspectRatio", "xMinYMin meet");
    img.setAttribute("data-draggable", "true");
    g.appendChild(img);
    svgDoc.appendChild(g);
    wireSvgInteractions();
    selectElement(img);
    pushUndo();
    refreshLayerStack();
    renderOverlays();
    S().showToast(`Đã chèn logo "${logo.name}".`);
  }

  async function saveCurrentSvg() {
    if (!svgDoc || !activeSvgRec) return;
    const xml = serializeSvgForSave(svgDoc);
    await S().apiFetch(`/api/typography/svgs/${encodeURIComponent(activeSvgRec.id)}/content`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ svg_xml: xml }),
    });
    await S().refreshLibrary();
    S().showToast("Đã lưu chỉnh sửa Depth SVG.");
  }

  async function openMotionModal(sourceKind, sourceId, defaults = {}) {
    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = "Motion 2.5D & HyperFrames Studio";
    $("viewerHeadActions").innerHTML = `
      <a class="btn btn-secondary btn-sm" href="${sourceKind === "svg" ? `/api/typography/svgs/${encodeURIComponent(sourceId)}/hyperframes.zip` : `/api/typography/layers/${encodeURIComponent(sourceId)}/hyperframes.zip`}" download>Tải gói HyperFrames (.ZIP)</a>
    `;
    const body = $("viewerContent");
    body.innerHTML = `
      <div class="viewer-split">
        <div class="viewer-stage" id="motionPreviewStage">
          <div style="text-align:center;max-width:360px;display:flex;flex-direction:column;gap:10px;align-items:center;">
            <strong style="font-size:15px;">Xuất Video 2.5D Parallax &amp; Alpha Overlay</strong>
            <span class="muted">Dùng bộ nén Sparse-Alpha Direct FFmpeg Pipe (không ghi PNG rác ra ổ cứng) + xuất trọn gói dự án HyperFrames chuẩn GSAP.</span>
          </div>
        </div>
        <aside class="viewer-side">
          <div class="field">
            <label for="mtPresetSel">Chế độ chuyển động</label>
            <select id="mtPresetSel" class="select">
              <option value="parallax_depth">2.5D Parallax Depth Poster (.MP4)</option>
              <option value="kinetic_overlay">Kinetic Title Overlay Alpha (.WEBM)</option>
              <option value="lower_third">Broadcast Lower-Third Alpha (.WEBM)</option>
              <option value="callout_box">Callout Box Alpha (.WEBM)</option>
              <option value="endcard">Brand Endcard (.MP4)</option>
            </select>
          </div>
          <div class="field">
            <label for="mtHeadline">Tiêu đề chính</label>
            <input id="mtHeadline" class="input" type="text" value="${S().escapeHtml(defaults.headline || "")}" />
          </div>
          <div class="field">
            <label for="mtSub">Mô tả phụ</label>
            <input id="mtSub" class="input" type="text" value="${S().escapeHtml(defaults.subheadline || "")}" />
          </div>
          <div class="field">
            <label for="mtCta">Nút CTA</label>
            <input id="mtCta" class="input" type="text" value="${S().escapeHtml(defaults.cta_text || "KHÁM PHÁ NGAY")}" />
          </div>
          <div class="field">
            <label for="mtDur">Thời lượng (giây)</label>
            <input id="mtDur" class="input" type="number" min="2" max="10" step="0.5" value="3.5" />
          </div>
          <button type="button" id="mtRenderBtn" class="btn btn-primary">Render Video Ngay</button>
          <div id="mtStats" class="muted"></div>
        </aside>
      </div>
    `;

    $("mtRenderBtn").addEventListener("click", async () => {
      const btn = $("mtRenderBtn");
      const preset = $("mtPresetSel").value;
      const fmt = ["kinetic_overlay", "lower_third", "callout_box"].includes(preset) ? "webm" : "mp4";
      btn.disabled = true;
      btn.textContent = "Đang render FFmpeg...";
      $("mtStats").textContent = "Đang chạy Sparse-Alpha Direct Pipe...";
      try {
        const out = await S().apiFetch("/api/motion/render", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            source_kind: sourceKind,
            source_id: sourceId,
            preset,
            format: fmt,
            duration_sec: parseFloat($("mtDur").value || "3.5"),
            headline: $("mtHeadline").value.trim(),
            subheadline: $("mtSub").value.trim(),
            cta_text: $("mtCta").value.trim(),
            brand_kit_id: S().state.brandKitId || null,
          }),
        });
        const stage = $("motionPreviewStage");
        stage.innerHTML = `
          <div style="display:flex;flex-direction:column;gap:12px;align-items:center;width:100%;">
            <video controls autoplay loop muted playsinline style="max-width:100%;max-height:500px;border-radius:12px;background:#09090b;" src="${S().escapeHtml(out.media_url)}"></video>
            <a class="btn btn-secondary btn-sm" href="${S().escapeHtml(out.video_url)}" download>Tải video .${S().escapeHtml(out.format.toUpperCase())}</a>
          </div>
        `;
        const st = out.stats || {};
        $("mtStats").textContent = `Hoàn tất trong ${st.elapsed_sec || 0}s · ${st.width}×${st.height} · ${st.total_frames} khung (${st.reused_frames || 0} tái dùng Sparse-Alpha).`;
        S().showToast(`Đã xuất video .${out.format.toUpperCase()}!`);
      } catch (err) {
        $("mtStats").textContent = `Lỗi: ${err.message}`;
        S().showToast(err.message);
      } finally {
        btn.disabled = false;
        btn.textContent = "Render Video Ngay";
      }
    });

    if (!dlg.open) dlg.showModal();
  }

  async function openDepthSvgStudio(designId) {
    const rec = S().state.svgs.find((s) => s.id === designId);
    if (!rec) return;
    activeSvgRec = rec;
    selectedEl = null;
    undoStack = [];
    redoStack = [];

    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = rec.title || "Interactive Depth SVG Studio";
    $("viewerHeadActions").innerHTML = `
      <button type="button" class="btn btn-ghost btn-sm" id="svUndoBtn" title="Hoàn tác (Cmd/Ctrl+Z)" disabled>Hoàn tác</button>
      <button type="button" class="btn btn-ghost btn-sm" id="svRedoBtn" title="Làm lại" disabled>Làm lại</button>
      <button type="button" class="btn btn-primary btn-sm" id="svSaveBtn">Lưu SVG</button>
      <button type="button" class="btn btn-secondary btn-sm" id="svPptxBtn">Xuất .PPTX</button>
      <button type="button" class="btn btn-secondary btn-sm" id="svMotionBtn">Motion 2.5D</button>
      <button type="button" class="btn btn-secondary btn-sm" id="svCanvaBtn">Mở trên Canva</button>
      <a class="btn btn-ghost btn-sm" href="${S().escapeHtml(rec.svg_url)}" download>.SVG</a>
      <button type="button" class="btn btn-danger btn-sm" id="svDeleteBtn">Xoá</button>
    `;

    const activeKit = S().state.brandKits.find((k) => k.id === S().state.brandKitId) || S().state.brandKits[0] || null;
    const swatches = (activeKit?.palettes?.[0]?.colors || rec.palette_hexes || ["#FFFFFF", "#A8C7FA", "#81C995", "#FDD663", "#131314"]).slice(0, 6);

    const body = $("viewerContent");
    body.innerHTML = `
      <div class="viewer-split studio-split">
        <div class="viewer-stage studio-stage">
          <div id="svStage" class="svg-stage-box"><span class="muted">Đang tải Depth SVG Studio...</span></div>
        </div>
        <aside class="viewer-side">
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button type="button" class="btn btn-secondary btn-sm" id="svAddTextBtn">+ Thêm chữ</button>
            <button type="button" class="btn btn-ghost btn-sm" id="svAddLogoBtn">+ Logo Brand</button>
            <button type="button" class="btn btn-ghost btn-sm" id="svSafeZoneBtn">Safe Zone</button>
          </div>

          <div class="field">
            <span>Bố cục nhanh (Agency Lockups)</span>
            <div class="lockup-grid">
              <button type="button" class="chip" data-lockup="magazine_depth">Magazine Depth</button>
              <button type="button" class="chip" data-lockup="hero_split">Hero Split</button>
              <button type="button" class="chip" data-lockup="luxury_center">Luxury Center</button>
              <button type="button" class="chip" data-lockup="reels_safe">Reels 9:16</button>
              <button type="button" class="chip" data-lockup="lower_third">Lower-Third</button>
              <button type="button" class="chip" data-lockup="endcard">Endcard CTA</button>
            </div>
          </div>

          <div class="field">
            <span>Thành phần chữ sống (Kéo thả trực tiếp trên ảnh)</span>
            <div id="svTextPills" class="text-pill-list"></div>
          </div>

          <div id="svInspector" class="hidden" style="display:flex;flex-direction:column;gap:10px;padding:12px;border-radius:12px;background:var(--bg);border:1px solid var(--border);">
            <button type="button" id="svToggleDepthBtn" class="btn btn-secondary btn-sm">Đặt chữ sau chủ thể (Depth)</button>
            <div id="svTextOnlyFields" style="display:flex;flex-direction:column;gap:9px;">
              <div class="field">
                <label for="svTextVal">Nội dung (Hỗ trợ xuống dòng)</label>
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
              <div class="swatch-list">
                ${swatches.map((hex) => `<button type="button" class="brand-dot" style="width:20px;height:20px;border:1px solid var(--border-strong);cursor:pointer;background:${S().escapeHtml(hex)}" data-quick-hex="${S().escapeHtml(hex)}" title="${S().escapeHtml(hex)}"></button>`).join("")}
              </div>
              <div class="grid-2">
                <div class="field">
                  <label for="svSizeVal">Cỡ chữ</label>
                  <input id="svSizeVal" type="range" min="14" max="180" value="48" />
                </div>
                <div class="field">
                  <span>Căn lề</span>
                  <div class="seg-pills">
                    <button type="button" class="seg-pill" data-sv-align="start">T</button>
                    <button type="button" class="seg-pill" data-sv-align="middle">G</button>
                    <button type="button" class="seg-pill" data-sv-align="end">P</button>
                  </div>
                </div>
              </div>
            </div>
            <div class="grid-2">
              <div class="field"><label for="svXVal">Ngang (X)</label><input id="svXVal" class="input" type="number" step="5" /></div>
              <div class="field"><label for="svYVal">Dọc (Y)</label><input id="svYVal" class="input" type="number" step="5" /></div>
            </div>
          </div>

          <div class="field">
            <span>Thứ tự lớp (Z-Order)</span>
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
      rewriteSvgMediaHrefs(svgDoc);
      const fonts = S().state.meta?.google_fonts?.fonts || [];
      const vi = fonts.filter((f) => (f.languages || []).includes("vietnamese"));
      const names = (vi.length ? vi : fonts).map((f) => f.family);
      if (rec.font_family && !names.includes(rec.font_family)) names.unshift(rec.font_family);
      $("svFontVal").innerHTML = names.map((n) => `<option value="${S().escapeHtml(n)}" ${n === rec.font_family ? "selected" : ""}>${S().escapeHtml(n)}</option>`).join("");
      wireSvgInteractions();
      pushUndo();
      const firstText = svgDoc?.querySelector("#text-headline") || svgDoc?.querySelector("text");
      if (firstText) selectElement(firstText);
      refreshLayerStack();
    } catch (err) {
      $("svStage").innerHTML = `<span class="muted">Lỗi tải SVG: ${S().escapeHtml(err.message)}</span>`;
    }

    // Inspector listeners
    $("svTextVal").oninput = (e) => {
      if (selectedEl && selectedEl.tagName.toLowerCase() === "text") {
        setTextValue(selectedEl, e.target.value);
        renderOverlays();
      }
    };
    $("svTextVal").onchange = () => pushUndo();
    $("svFontVal").onchange = (e) => {
      if (!selectedEl) return;
      const fam = e.target.value;
      const id = `gf-${fam.replace(/[^a-z0-9]+/gi, "-")}`;
      if (!document.getElementById(id)) {
        const link = document.createElement("link");
        link.id = id;
        link.rel = "stylesheet";
        link.href = `https://fonts.googleapis.com/css2?family=${encodeURIComponent(fam).replace(/%20/g, "+")}:wght@400;600;700;800&display=swap`;
        document.head.appendChild(link);
      }
      selectedEl.setAttribute("font-family", `${fam}, sans-serif`);
      pushUndo();
      renderOverlays();
    };
    $("svColorVal").oninput = (e) => {
      if (selectedEl) selectedEl.setAttribute("fill", e.target.value);
    };
    $("svColorVal").onchange = () => pushUndo();
    body.querySelectorAll("[data-quick-hex]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!selectedEl) return;
        const hex = btn.dataset.quickHex;
        selectedEl.setAttribute("fill", hex);
        $("svColorVal").value = normalizeHex(hex);
        pushUndo();
      });
    });
    $("svSizeVal").oninput = (e) => {
      if (selectedEl) {
        selectedEl.setAttribute("font-size", e.target.value);
        renderOverlays();
      }
    };
    $("svSizeVal").onchange = () => pushUndo();
    body.querySelectorAll("[data-sv-align]").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (!selectedEl) return;
        selectedEl.setAttribute("text-anchor", btn.dataset.svAlign);
        pushUndo();
        refreshInspector();
        renderOverlays();
      });
    });
    $("svXVal").oninput = (e) => {
      if (selectedEl) {
        moveElementTo(selectedEl, Number(e.target.value || 0), getElementAnchorXY(selectedEl).y);
        renderOverlays();
      }
    };
    $("svYVal").oninput = (e) => {
      if (selectedEl) {
        moveElementTo(selectedEl, getElementAnchorXY(selectedEl).x, Number(e.target.value || 0));
        renderOverlays();
      }
    };

    $("svToggleDepthBtn").onclick = toggleDepthBehindSubject;
    $("svAddTextBtn").onclick = addNewTextLayer;
    $("svAddLogoBtn").onclick = injectBrandLogoLayer;
    $("svSafeZoneBtn").onclick = () => {
      showSafeZone = !showSafeZone;
      $("svSafeZoneBtn").classList.toggle("active", showSafeZone);
      renderOverlays();
    };
    body.querySelectorAll("[data-lockup]").forEach((btn) => {
      btn.addEventListener("click", () => applyPresetLockup(btn.dataset.lockup));
    });

    $("svUndoBtn").onclick = () => {
      if (undoStack.length <= 1) return;
      redoStack.push(undoStack.pop());
      restoreSnapshot(undoStack[undoStack.length - 1]);
    };
    $("svRedoBtn").onclick = () => {
      if (!redoStack.length) return;
      const snap = redoStack.pop();
      undoStack.push(snap);
      restoreSnapshot(snap);
    };
    $("svSaveBtn").onclick = () => saveCurrentSvg().catch((err) => S().showToast(err.message));

    $("svPptxBtn").onclick = async () => {
      try {
        await saveCurrentSvg();
        const out = await S().apiFetch(`/api/typography/svgs/${encodeURIComponent(rec.id)}/export-pptx`, { method: "POST" });
        if (out.pptx_url) window.open(out.pptx_url, "_blank");
        S().showToast("Đã xuất .PPTX đa lớp (chỉnh sửa trực tiếp chữ & PNG).");
      } catch (err) {
        S().showToast(err.message);
      }
    };

    $("svMotionBtn").onclick = () => {
      openMotionModal("svg", rec.id, {
        headline: rec.headline || rec.title,
        subheadline: rec.subheadline,
        cta_text: rec.cta_text,
      });
    };

    $("svCanvaBtn").onclick = async () => {
      try {
        await saveCurrentSvg();
        S().showToast("Đang đẩy thiết kế đa lớp sang Canva...");
        const out = await S().apiFetch(`/api/canva/push/svg/${encodeURIComponent(rec.id)}`, { method: "POST" });
        if (out.edit_url) {
          window.open(out.edit_url, "_blank");
          S().showToast("Đã mở thiết kế chỉnh sửa trực tiếp trên Canva!");
        } else {
          S().showToast("Đã đẩy lên Canva.");
        }
      } catch (err) {
        S().showToast(err.message);
      }
    };

    let armed = false;
    $("svDeleteBtn").onclick = async (e) => {
      if (!armed) {
        armed = true;
        e.currentTarget.textContent = "Xác nhận xoá?";
        return;
      }
      try {
        await S().apiFetch(`/api/typography/svgs/${encodeURIComponent(rec.id)}`, { method: "DELETE" });
        dlg.close();
        await S().refreshLibrary();
        S().showToast("Đã xoá SVG.");
      } catch (err) {
        S().showToast(err.message);
      }
    };

    if (!dlg.open) dlg.showModal();
  }

  window.PfsStudioCanvas = {
    openDepthSvgStudio,
    openMotionModal,
  };
})();
