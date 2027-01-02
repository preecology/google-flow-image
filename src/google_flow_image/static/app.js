/* PFS v1.3.0 — Google Flow Labs Explore Showcase, Saved Library & Floating Omnibar Controller */
(() => {
  "use strict";

  const MODE_LABELS = {
    image: "Ảnh 2K",
    board: "Board 4 khung",
    svg: "Chữ sống SVG",
    layers: "Layer PNG",
  };

  const MODEL_SHORT_LABELS = {
    nano2: "Nano 2.1",
    nano3: "Nano 3",
    "nano2-lite": "Nano 2 Lite",
  };

  const MODEL_OPTIONS = [
    {
      id: "nano3",
      label: "Nano Banana 3",
      sub: "Mới nhất · Chi tiết cao · Chuẩn headless 9:16",
    },
    {
      id: "nano2",
      label: "Nano Banana 2.1",
      sub: "Đa tỉ lệ · Tạo 1–4 ảnh/lần (0 credit)",
    },
    {
      id: "nano2-lite",
      label: "Nano Banana 2 Lite",
      sub: "Tốc độ nhanh · Nhẹ máy (0 credit)",
    },
  ];

  const MODE_PLACEHOLDERS = {
    image: "Mô tả hình ảnh bạn muốn tạo...",
    board: "Mô tả concept / creative brief để tạo 4 khung đồng bộ...",
    svg: "Mô tả bối cảnh poster (tiêu đề sửa trực tiếp được sau khi tạo)...",
    layers: "Ghi chú tách lớp (tùy chọn) — thả hoặc chọn ảnh để tách PNG trong suốt...",
  };

  const STYLE_OPTIONS = [
    { id: "realistic", label: "Ảnh thật" },
    { id: "3d", label: "3D Render" },
    { id: "cinematic", label: "Điện ảnh" },
    { id: "sketch", label: "Phác thảo" },
    { id: "vector", label: "Vector" },
    { id: "anime", label: "Anime" },
    { id: "painting", label: "Tranh vẽ" },
    { id: "vintage", label: "Màu phim" },
  ];

  const ASPECTS = ["3:4", "16:9", "9:16", "1:1", "4:3"];

  const LIGHTING_OPTIONS = [
    { id: "auto", label: "Tự động" },
    { id: "morning", label: "Nắng sớm" },
    { id: "studio", label: "Studio" },
    { id: "golden", label: "Hoàng hôn" },
    { id: "neon", label: "Neon đêm" },
    { id: "dramatic", label: "Kịch tính" },
  ];

  const BOARD_TYPES = [
    { id: "moodboard", label: "Moodboard" },
    { id: "creative_board", label: "Key Visual (KV)" },
    { id: "treatment", label: "Treatment" },
  ];

  const TRENDING_REFERENCES = [
    {
      id: "nb3-editorial-fashion",
      title: "Áo Dài Lụa Sài Gòn Nắng Sớm",
      category: "portrait",
      categoryLabel: "Chân dung & Thời trang",
      image: "/static/showcase/fashion_nb3.webp",
      width: 540,
      height: 960,
      thumbClass: "is-vertical",
      model: "nano3",
      modelBadge: "Nano Banana 3",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "9:16",
      style: "realistic",
      lighting: "morning",
      prompt:
        "Chân dung thời trang biên tập cô gái Việt Nam mặc áo dài lụa màu ngà tối giản bước qua cửa chớp gỗ cổ điển Sài Gòn, vệt nắng sớm xuyên lá cây, ống kính 85mm f/1.4 xóa phông mịn, hạt phim nhẹ, chi tiết vải tự nhiên 2K.",
    },
    {
      id: "nb3-luxury-perfume",
      title: "Nước Hoa Thủ Công Đá Travertine",
      category: "product",
      categoryLabel: "Sản phẩm 2K",
      image: "/static/showcase/perfume_nb3.webp",
      width: 540,
      height: 960,
      thumbClass: "is-vertical",
      model: "nano3",
      modelBadge: "Nano Banana 3",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "9:16",
      style: "realistic",
      lighting: "morning",
      prompt:
        "Chụp sản phẩm thương mại macro chai nước hoa thủy tinh màu hổ phách chạm khắc đặt trên phiến đá travertine ẩm ướt cùng cánh hoa lan trắng, giọt sương và hiệu ứng tán sắc nắng sớm tự nhiên, nền sạch không chữ.",
    },
    {
      id: "nb3-cinema-saigon",
      title: "Đêm Mưa Điện Ảnh Hẻm Sài Gòn",
      category: "cinematic",
      categoryLabel: "Điện ảnh",
      image: "/static/showcase/cinema_nb3.webp",
      width: 540,
      height: 960,
      thumbClass: "is-vertical",
      model: "nano3",
      modelBadge: "Nano Banana 3",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "9:16",
      style: "cinematic",
      lighting: "neon",
      prompt:
        "Khung hình phim 35mm anamorphic dọc ghi lại chiếc Vespa cổ màu kem đỗ trước quán mì ấm ánh đèn vàng trong con hẻm Sài Gòn sau cơn mưa đêm, mặt đường ướt phản chiếu ánh sáng dịu, sương mỏng giàu chiều sâu.",
    },
    {
      id: "nb3-live-svg-poster",
      title: "Poster Triển Lãm Nghệ Thuật (Live SVG)",
      category: "svg",
      categoryLabel: "Poster chữ SVG",
      image: "/static/showcase/poster_svg.webp",
      width: 720,
      height: 960,
      thumbClass: "is-vertical",
      model: "nano3",
      runModel: "nano2",
      modelBadge: "Nano Banana 3",
      capabilityBadge: "Chữ sống SVG",
      mode: "svg",
      aspect: "3:4",
      style: "realistic",
      lighting: "dramatic",
      svgHeadline: "CHẠM VÀO TĨNH LẶNG",
      svgSub: "Triển lãm Gốm & Ánh sáng Đương đại · Quận 1",
      svgCta: "MỞ CỬA TỰ DO · 2027",
      prompt:
        "Poster triển lãm tối giản với tác phẩm điêu khắc gốm trắng nguyên bản dưới ánh đèn rọi đỉnh đầu trên nền tường vữa xám than, chừa khoảng trống rộng trên và dưới để chèn chữ SVG tiếng Việt sắc nét.",
    },
    {
      id: "nb2-iced-phin-coffee",
      title: "Cà Phê Phin Sữa Đá Thủ Công",
      category: "product",
      categoryLabel: "Sản phẩm 2K",
      image: "/static/showcase/coffee_nb2.webp",
      width: 720,
      height: 960,
      thumbClass: "is-vertical",
      model: "nano2",
      modelBadge: "Nano Banana 2.1",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "3:4",
      style: "realistic",
      lighting: "morning",
      prompt:
        "Ảnh hero thương mại ly cà phê sữa đá Việt Nam hòa quyện vân sữa béo mịn cùng đá viên trong veo trên mặt bàn gỗ óc chó tối màu, giọt nước đọng quanh thành ly, ánh sáng viền buổi sáng ấm áp 2K.",
    },
    {
      id: "nb2-3d-robot-mascot",
      title: "Mascot Robot Vinyl 3D Studio",
      category: "3d",
      categoryLabel: "3D & Mascot",
      image: "/static/showcase/mascot_3d.webp",
      width: 840,
      height: 840,
      thumbClass: "is-square",
      model: "nano2",
      modelBadge: "Nano Banana 2.1",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "1:1",
      style: "3d",
      lighting: "studio",
      prompt:
        "Mô hình art toy vinyl 3D chú cún robot thiết kế tối giản màu xanh xám kim loại mờ kết hợp kính chắn khói bóng loáng, khớp đen nhám, ánh sáng studio global illumination mềm mịn trên phông trắng xám trung tính.",
    },
    {
      id: "nb2-japandi-villa",
      title: "Không Gian Sống Tropical Japandi",
      category: "architecture",
      categoryLabel: "Kiến trúc",
      image: "/static/showcase/arch_japandi.webp",
      width: 960,
      height: 540,
      thumbClass: "is-landscape",
      model: "nano2",
      modelBadge: "Nano Banana 2.1",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "16:9",
      style: "realistic",
      lighting: "golden",
      prompt:
        "Ảnh nội thất kiến trúc phong cách Japandi tối giản với hệ tủ gỗ sồi sáng, tường vữa kem mịn, cây xanh trong chậu gốm thủ công và khung tranh nghệ thuật tối giản đón ánh nắng chiều êm dịu.",
    },
    {
      id: "board-matcha-campaign",
      title: "Moodboard Chiến Dịch Matcha Kyoto",
      category: "board",
      categoryLabel: "Board 4 khung",
      image: "/static/showcase/board_matcha.webp",
      width: 960,
      height: 540,
      thumbClass: "is-landscape",
      model: "nano2",
      modelBadge: "Nano Banana 2.1",
      capabilityBadge: "Board · 4 khung",
      mode: "board",
      boardType: "moodboard",
      boardTitle: "Kyoto Uji Matcha Campaign",
      boardHeadline: "Tĩnh lặng trong từng ngụm xanh",
      aspect: "16:9",
      style: "realistic",
      lighting: "morning",
      prompt:
        "Chiến dịch trà matcha Uji Kyoto cao cấp tông xanh rêu đậm, gốm sứ thủ công, khay gỗ trầm và rừng thông buổi sớm đầy sương mù đồng bộ bảng màu #3A6B42 · #8FB388 · #E6DFD3.",
    },
    {
      id: "layers-rgba-pack",
      title: "Tách Lớp Chủ Thể & Nền Trong Suốt (RGBA)",
      category: "layers",
      categoryLabel: "Tách Layer PNG",
      image: "/static/showcase/layers_rgba.webp",
      width: 960,
      height: 720,
      thumbClass: "is-landscape",
      model: "nano3",
      runModel: "nano2",
      modelBadge: "Flow Layer AI",
      capabilityBadge: "RGBA Layers",
      mode: "layers",
      aspect: "3:4",
      style: "3d",
      lighting: "studio",
      attachSampleUrl: "/static/showcase/mascot_3d.webp",
      attachSampleName: "mascot_3d_sample.webp",
      prompt:
        "Tách sạch chủ thể mascot khỏi nền studio thành các lớp PNG trong suốt (Backdrop, Subject RGBA và Matte Mask) để ghép poster nhanh.",
    },
    {
      id: "nb2-botanical-sketch",
      title: "Tranh Phong Cảnh Cổ Điển & Màu Nước",
      category: "illustration",
      categoryLabel: "Minh hoạ",
      image: "/static/showcase/botanical_sketch.webp",
      width: 720,
      height: 960,
      thumbClass: "is-vertical",
      model: "nano2",
      modelBadge: "Nano Banana 2.1",
      capabilityBadge: "2K",
      mode: "image",
      aspect: "3:4",
      style: "sketch",
      lighting: "studio",
      prompt:
        "Tranh minh họa màu nước và nét phác cổ điển dãy núi đá vôi hùng vĩ cùng hàng cây ven đường đất vàng nhạt trên nền giấy mỹ thuật mịn, bảng màu phấn dịu chuẩn triển lãm.",
    },
  ];

  const state = {
    meta: null,
    activeView: "explore", // explore | library
    trendCategory: "all",
    trendModel: "all",
    filter: "all", // all | image | board | svg | layers
    search: "",
    mode: "image", // image | board | svg | layers
    boardType: "moodboard",
    aspect: "3:4",
    style: "realistic",
    lighting: "auto",
    upscale: "2k", // 2k | none
    count: 1,
    model: "nano2",
    batchMode: false,
    brandKitId: "",
    layerEngine: "neural",
    attachment: null, // { name, thumbUrl, recordId?, sourceFilePath?, base64?, filename? }
    svgBaseRecordId: null,
    authStatus: null,
    authBannerDismissed: false,
    waitingForLogin: false,
    demoMode: false,
    keepOriginal: true,
    jobs: [],
    images: [],
    boards: [],
    svgs: [],
    layerSets: [],
    brandKits: [],
    openMenuId: null,
    theme: loadStoredTheme(),
  };

  let _pollTimer = null;

  const $ = (id) => document.getElementById(id);

  function loadStoredTheme() {
    try {
      const v = localStorage.getItem("pfs-theme");
      if (v === "light" || v === "dark" || v === "system") return v;
    } catch {}
    return "dark";
  }

  function effectiveTheme() {
    if (state.theme === "light" || state.theme === "dark") return state.theme;
    return window.matchMedia?.("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }

  function applyTheme(mode, persist = true) {
    state.theme = mode;
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (mode === "system") {
      delete document.documentElement.dataset.theme;
      if (meta) meta.content = "light dark";
      if (persist) try { localStorage.removeItem("pfs-theme"); } catch {}
    } else {
      document.documentElement.dataset.theme = mode;
      if (meta) meta.content = mode;
      if (persist) try { localStorage.setItem("pfs-theme", mode); } catch {}
    }
    document.querySelectorAll("[data-set-theme]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.setTheme === mode);
    });
  }

  function toggleThemeQuick() {
    const next = effectiveTheme() === "dark" ? "light" : "dark";
    applyTheme(next, true);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function mediaUrl(u) {
    const s = String(u || "");
    return s.startsWith("/files/") ? `/static/media/${s.slice("/files/".length)}` : s;
  }

  function showToast(msg) {
    const el = $("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => el.classList.add("hidden"), 2800);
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

  function getSettingsPayload() {
    return {
      profile: ($("profileInput")?.value || "").trim() || null,
      visibility: $("visibilitySelect")?.value || "headless",
      project_id: ($("projectIdInput")?.value || "").trim() || null,
      demo: state.demoMode,
    };
  }

  function readFileAsDataUrl(file) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result || ""));
      r.onerror = () => reject(new Error("Không đọc được file ảnh."));
      r.readAsDataURL(file);
    });
  }

  function applyPlatformLabels() {
    const fm = getFileManagerLabel();
    const isWin = state.meta?.os_family === "windows";
    const openBtn = $("openFolderBtn");
    if (openBtn) {
      openBtn.title = `Mở thư mục lưu ảnh trong ${fm}`;
      openBtn.setAttribute("aria-label", `Mở thư mục lưu ảnh trong ${fm}`);
    }
    const driveInput = $("driveCustomPathInput");
    if (driveInput) {
      driveInput.placeholder = isWin
        ? "VD: G:\\My Drive"
        : "VD: ~/Library/CloudStorage/GoogleDrive-.../My Drive";
    }
  }

  function initDialogLightDismissFallback() {
    if ("closedBy" in HTMLDialogElement.prototype) return;
    document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
      const outside = (e) => {
        const r = dialog.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      dialog.addEventListener("pointerdown", (e) => {
        pressedOutside = outside(e);
      });
      dialog.addEventListener("pointerup", (e) => {
        if (pressedOutside && outside(e)) dialog.close();
      });
    });
  }

  // ==================== Auth & Status ====================
  function updateAuthUI() {
    const chip = $("statusChip");
    const chipText = $("statusChipText");
    const setTitle = $("setAuthTitle");
    const setSub = $("setAuthSub");
    const setLogin = $("setLoginBtn");
    const setDone = $("setDoneLoginBtn");
    const banner = $("authBanner");
    const bannerText = $("authBannerText");
    const bannerLogin = $("bannerLoginBtn");
    const bannerDone = $("bannerDoneLoginBtn");

    const authed = Boolean(state.authStatus?.authenticated);
    const popupOpen = Boolean(state.authStatus?.popup_open) || state.waitingForLogin;

    chip.classList.remove("status-ok", "status-warn", "status-demo");
    if (state.demoMode) {
      chip.classList.add("status-demo");
      chipText.textContent = "Chế độ thử";
      setTitle.textContent = "Chế độ xem thử Offline";
      setSub.textContent = "Đang tạo dữ liệu mẫu cục bộ, không gọi Google Flow.";
      banner.classList.add("hidden");
    } else if (authed) {
      chip.classList.add("status-ok");
      chipText.textContent = "Đã kết nối";
      setTitle.textContent = "Đã kết nối Google Flow";
      setSub.textContent = state.authStatus?.profile ? `Hồ sơ: ${state.authStatus.profile}` : "Sẵn sàng tạo ảnh 2K (0 credit).";
      setLogin.textContent = "Đăng nhập lại";
      setDone.classList.add("hidden");
      state.waitingForLogin = false;
      banner.classList.add("hidden");
    } else if (popupOpen) {
      chip.classList.add("status-warn");
      chipText.textContent = "Đang đăng nhập...";
      setTitle.textContent = "Đang mở cửa sổ đăng nhập Google";
      setSub.textContent = "Đăng nhập xong vào trang Flow thì bấm Xác nhận.";
      setDone.classList.remove("hidden");
      bannerText.innerHTML = "<strong>Đã mở cửa sổ đăng nhập Google.</strong> Đăng nhập xong rồi bấm nút xác nhận.";
      bannerLogin.classList.add("hidden");
      bannerDone.classList.remove("hidden");
      banner.classList.remove("hidden");
    } else {
      chip.classList.add("status-warn");
      chipText.textContent = "Đăng nhập";
      setTitle.textContent = "Chưa kết nối Google Flow";
      setSub.textContent = state.authStatus?.message || "Đăng nhập 1 lần để dùng miễn phí 0 credit.";
      setLogin.textContent = "Đăng nhập";
      setDone.classList.add("hidden");
      bannerText.innerHTML = "<strong>Kết nối Google một lần</strong> để tạo ảnh 2K miễn phí, hoặc thử chế độ Offline.";
      bannerLogin.classList.remove("hidden");
      bannerDone.classList.add("hidden");
    }
  }

  async function refreshAuthStatus({ silent = false, force = false } = {}) {
    try {
      const qs = force ? "?refresh=true" : "";
      state.authStatus = await apiFetch(`/api/status${qs}`);
      if (state.authStatus.authenticated) state.waitingForLogin = false;
      updateAuthUI();
    } catch (err) {
      if (!silent) showToast(err.message);
    }
  }

  async function startGoogleLogin() {
    try {
      const profile = ($("profileInput")?.value || "").trim();
      const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
      await apiFetch(`/api/auth/login${qs}`, { method: "POST" });
      state.waitingForLogin = true;
      state.authBannerDismissed = false;
      updateAuthUI();
      kickPolling();
      showToast("Đã mở cửa sổ đăng nhập Google.");
    } catch (err) {
      showToast(err.message);
    }
  }

  async function completeGoogleLogin() {
    try {
      const profile = ($("profileInput")?.value || "").trim();
      const qs = profile ? `?profile=${encodeURIComponent(profile)}` : "";
      state.authStatus = await apiFetch(`/api/auth/login/complete${qs}`, { method: "POST" });
      state.waitingForLogin = false;
      updateAuthUI();
      showToast(state.authStatus.authenticated ? "Đã kết nối Google Flow." : "Chưa thấy phiên đăng nhập, thử lại nhé.");
    } catch (err) {
      showToast(err.message);
    }
  }

  // ==================== Adaptive Zero-Idle Polling ====================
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
        await refreshJobs();
        if (state.waitingForLogin) await refreshAuthStatus({ silent: true });
      } catch {
        // transient
      } finally {
        scheduleNextPoll(1500);
      }
    }, delayMs);
  }

  function kickPolling() {
    scheduleNextPoll(350);
  }

  // ==================== Data Refresh ====================
  async function refreshLibrary() {
    const [g, b, s, l, k] = await Promise.all([
      apiFetch("/api/gallery"),
      apiFetch("/api/boards"),
      apiFetch("/api/typography/svgs"),
      apiFetch("/api/typography/layers"),
      apiFetch("/api/brand-kits"),
    ]);
    state.images = g.images || [];
    state.boards = b.boards || [];
    state.svgs = s.svgs || [];
    state.layerSets = l.layer_sets || [];
    state.brandKits = k.kits || [];
    updateBrandLabels();
    renderStream();
  }

  async function refreshJobs() {
    const prevDone = new Set(state.jobs.filter((j) => j.status === "done").map((j) => j.id));
    const data = await apiFetch("/api/jobs?limit=16");
    state.jobs = data.jobs || [];
    const newlyDone = state.jobs.some((j) => j.status === "done" && !prevDone.has(j.id));
    if (newlyDone) {
      await refreshLibrary();
    }
    renderActiveJobs();
    if (_pollTimer === null && !document.hidden && hasActivePollingWork()) {
      scheduleNextPoll(1500);
    }
  }

  function updateBrandLabels() {
    const active = state.brandKits.find((k) => k.id === state.brandKitId) || null;
    const dot = $("topBrandDot");
    const topLabel = $("topBrandLabel");
    const chipLabel = $("chipBrandLabel");
    const chipBtn = $("chipBrandBtn");
    if (active) {
      if (dot) dot.style.background = active.primary_hex || "var(--primary)";
      if (topLabel) topLabel.textContent = active.name;
      if (chipLabel) chipLabel.textContent = active.name;
      if (chipBtn) chipBtn.classList.add("active");
    } else {
      if (dot) dot.style.background = "var(--muted)";
      if (topLabel) topLabel.textContent = "Brand Kit";
      if (chipLabel) chipLabel.textContent = "Brand";
      if (chipBtn) chipBtn.classList.remove("active");
    }
  }

  // ==================== Active Jobs Rendering ====================
  function renderActiveJobs() {
    const grid = $("activeJobsGrid");
    const visible = state.jobs.filter((j) => j.status === "queued" || j.status === "running" || j.status === "error").slice(0, 6);
    if (!visible.length) {
      grid.classList.add("hidden");
      grid.innerHTML = "";
      return;
    }
    grid.classList.remove("hidden");
    const kindLabels = {
      generate: "Tạo ảnh",
      upscale: "Nâng nét 2K",
      board: "Board 4 khung",
      svg: "Chữ sống SVG",
      layers: "Tách Layer PNG",
    };
    grid.innerHTML = visible
      .map((j) => {
        const isErr = j.status === "error";
        const isRefusal = isErr && /refused|cooldown|headed|từ chối/i.test(`${j.error || ""} ${j.hint || ""}`);
        const pct = Math.max(4, Math.min(100, Number(j.progress || 0)));
        return `
          <article class="job-card ${isErr ? "is-error" : "is-running"}" data-job-id="${escapeHtml(j.id)}">
            <div class="job-top">
              <span class="job-kind">${escapeHtml(kindLabels[j.kind] || j.kind)}</span>
              ${
                j.status === "queued"
                  ? `<button type="button" class="btn btn-ghost btn-sm" data-cancel-job="${escapeHtml(j.id)}">Huỷ</button>`
                  : isErr
                    ? `<button type="button" class="btn btn-ghost btn-sm" data-dismiss-err="${escapeHtml(j.id)}">Ẩn</button>`
                    : `<span class="muted">${pct}%</span>`
              }
            </div>
            <div class="job-title">${escapeHtml(j.display_title || j.prompt)}</div>
            ${
              isErr
                ? `<div class="job-error-box">${escapeHtml(j.error || "Tác vụ không thành công.")}</div>
                   ${j.hint ? `<div class="job-hint-text">${escapeHtml(j.hint)}</div>` : ""}
                   ${
                     j.kind === "layers" && isRefusal
                       ? `<div class="job-actions">
                            <button type="button" class="btn btn-secondary btn-sm" data-retry-layer="local">Tách nhanh Offline</button>
                            <button type="button" class="btn btn-ghost btn-sm" data-retry-layer="headed">Mở trình duyệt thử lại</button>
                          </div>`
                       : ""
                   }`
                : `<div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
                   <div class="job-stage">${escapeHtml(j.stage || "Đang xử lý...")}</div>`
            }
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll("[data-cancel-job]").forEach((b) => {
      b.addEventListener("click", async () => {
        try {
          await apiFetch(`/api/jobs/${b.dataset.cancelJob}/cancel`, { method: "POST" });
          await refreshJobs();
        } catch (err) {
          showToast(err.message);
        }
      });
    });
    grid.querySelectorAll("[data-dismiss-err]").forEach((b) => {
      b.addEventListener("click", () => {
        state.jobs = state.jobs.filter((j) => j.id !== b.dataset.dismissErr);
        renderActiveJobs();
      });
    });
    grid.querySelectorAll("[data-retry-layer]").forEach((b) => {
      b.addEventListener("click", () => {
        const mode = b.dataset.retryLayer;
        if (state.attachment) {
          submitLayers(mode === "local" ? "local" : "flow", mode === "headed" ? "headed" : "headless");
        } else if (state.images[0]) {
          decomposeFromRecord(state.images[0], mode === "local" ? "local" : "flow", mode === "headed" ? "headed" : "headless");
        } else {
          showToast("Hãy chọn lại 1 ảnh để tách lớp.");
        }
      });
    });
  }

  // ==================== Unified Canvas Stream ====================
  function buildStreamItems() {
    const items = [];
    for (const img of state.images) {
      items.push({ kind: "image", id: img.id, createdAt: img.created_at || "", title: img.subject || img.prompt || "Ảnh", data: img });
    }
    for (const b of state.boards) {
      items.push({ kind: "board", id: b.id, createdAt: b.created_at || "", title: b.title || "Board", data: b });
    }
    for (const s of state.svgs) {
      items.push({ kind: "svg", id: s.id, createdAt: s.created_at || "", title: s.title || s.headline || "SVG", data: s });
    }
    for (const ls of state.layerSets) {
      items.push({ kind: "layers", id: ls.id, createdAt: ls.created_at || "", title: ls.label || "Layer Set", data: ls });
    }
    items.sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)));

    const q = state.search.trim().toLowerCase();
    return items.filter((it) => {
      if (state.filter !== "all" && it.kind !== state.filter) return false;
      if (!q) return true;
      return `${it.title} ${it.data.prompt || ""} ${it.data.brief || ""} ${it.data.headline || ""}`.toLowerCase().includes(q);
    });
  }

  // ==================== Primary View Tabs (Explore Home vs Saved Library) ====================
  function switchMainView(view, { focusTab = false } = {}) {
    const next = view === "library" ? "library" : "explore";
    state.activeView = next;

    const tabExplore = $("tabExplore");
    const tabLibrary = $("tabLibrary");
    const explorePanel = $("explorePanel");
    const libraryPanel = $("libraryPanel");

    const isExplore = next === "explore";
    if (tabExplore) {
      tabExplore.setAttribute("aria-selected", isExplore ? "true" : "false");
      tabExplore.tabIndex = isExplore ? 0 : -1;
    }
    if (tabLibrary) {
      tabLibrary.setAttribute("aria-selected", !isExplore ? "true" : "false");
      tabLibrary.tabIndex = !isExplore ? 0 : -1;
    }
    if (explorePanel) explorePanel.hidden = !isExplore;
    if (libraryPanel) libraryPanel.hidden = isExplore;

    if (focusTab) {
      (isExplore ? tabExplore : tabLibrary)?.focus();
    }
  }

  // ==================== Explore Trending Visual Reference Gallery ====================
  function renderTrending() {
    const grid = $("trendingGrid");
    if (!grid) return;

    const filtered = TRENDING_REFERENCES.filter((item) => {
      if (state.trendCategory !== "all" && item.category !== state.trendCategory) return false;
      if (state.trendModel !== "all" && item.model !== state.trendModel) return false;
      return true;
    });

    if (!filtered.length) {
      grid.innerHTML = `<div class="trend-empty">Không có mẫu xu hướng nào khớp bộ lọc hiện tại. Hãy thử chọn "Mọi model" hoặc "Nổi bật".</div>`;
      return;
    }

    grid.innerHTML = filtered
      .map((item, idx) => {
        const priorityAttr = idx < 2 ? `fetchpriority="high"` : idx >= 4 ? `loading="lazy"` : "";
        const isNb3 = item.model === "nano3";
        return `
          <article class="trend-card" tabindex="0" data-trend-id="${escapeHtml(item.id)}">
            <div class="trend-thumb ${escapeHtml(item.thumbClass || "is-vertical")}">
              <img src="${escapeHtml(item.image)}" alt="${escapeHtml(item.title)}" width="${item.width}" height="${item.height}" ${priorityAttr} />
              <div class="card-badges">
                <span class="card-badge ${isNb3 ? "is-nb3" : ""}">${escapeHtml(item.modelBadge)}</span>
                ${item.capabilityBadge ? `<span class="card-badge">${escapeHtml(item.capabilityBadge)}</span>` : ""}
              </div>
              <div class="trend-hover-scrim">
                <p class="trend-prompt-snippet">${escapeHtml(item.prompt)}</p>
                <div class="trend-scrim-actions">
                  <button type="button" class="overlay-btn is-primary" data-use-trend="${escapeHtml(item.id)}">Dùng mẫu này</button>
                  <button type="button" class="overlay-btn" data-view-trend="${escapeHtml(item.id)}">Chi tiết</button>
                </div>
              </div>
            </div>
            <div class="trend-foot">
              <div class="trend-foot-main">
                <span class="trend-title">${escapeHtml(item.title)}</span>
                <span class="trend-cat-label">${escapeHtml(item.categoryLabel)}</span>
              </div>
              <span class="trend-aspect">${escapeHtml(item.aspect)}</span>
            </div>
          </article>`;
      })
      .join("");

    grid.querySelectorAll(".trend-card").forEach((card) => {
      card.addEventListener("click", (e) => {
        if (e.target.closest("button, a")) return;
        const ref = TRENDING_REFERENCES.find((r) => r.id === card.dataset.trendId);
        if (ref) openTrendingViewer(ref);
      });
      card.addEventListener("keydown", (e) => {
        if ((e.key === "Enter" || e.key === " ") && !e.target.closest("button, a")) {
          e.preventDefault();
          const ref = TRENDING_REFERENCES.find((r) => r.id === card.dataset.trendId);
          if (ref) openTrendingViewer(ref);
        }
      });
    });

    grid.querySelectorAll("[data-use-trend]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const ref = TRENDING_REFERENCES.find((r) => r.id === btn.dataset.useTrend);
        if (ref) applyTrendingReference(ref, { autoRun: false });
      });
    });

    grid.querySelectorAll("[data-view-trend]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const ref = TRENDING_REFERENCES.find((r) => r.id === btn.dataset.viewTrend);
        if (ref) openTrendingViewer(ref);
      });
    });
  }

  async function applyTrendingReference(ref, { autoRun = false } = {}) {
    state.mode = ref.mode || "image";
    state.model = ref.runModel || ref.model || "nano2";
    state.aspect = ref.aspect || "3:4";
    state.style = ref.style || "realistic";
    state.lighting = ref.lighting || "auto";
    state.upscale = "2k";
    if (state.model === "nano3") state.count = 1;
    if (ref.boardType) state.boardType = ref.boardType;

    const modelSel = $("modelSelect");
    if (modelSel) modelSel.value = state.model;

    state.svgBaseRecordId = null;
    if (ref.mode === "layers" && ref.attachSampleUrl) {
      try {
        const resp = await fetch(ref.attachSampleUrl);
        const blob = await resp.blob();
        const file = new File([blob], ref.attachSampleName || "sample.webp", { type: blob.type || "image/webp" });
        const dataUrl = await readFileAsDataUrl(file);
        state.attachment = {
          name: file.name,
          thumbUrl: dataUrl,
          base64: dataUrl,
          filename: file.name,
        };
      } catch {
        state.attachment = null;
      }
    } else {
      state.attachment = null;
    }

    syncOmnibarUI();
    $("promptInput").value = ref.prompt || "";

    if (ref.mode === "board") {
      if ($("ctxBoardTitle") && ref.boardTitle) $("ctxBoardTitle").value = ref.boardTitle;
      if ($("ctxBoardHeadline") && ref.boardHeadline) $("ctxBoardHeadline").value = ref.boardHeadline;
    } else if (ref.mode === "svg") {
      if ($("ctxSvgHeadline") && ref.svgHeadline) $("ctxSvgHeadline").value = ref.svgHeadline;
      if ($("ctxSvgSub") && ref.svgSub) $("ctxSvgSub").value = ref.svgSub;
      if ($("ctxSvgCta") && ref.svgCta) $("ctxSvgCta").value = ref.svgCta;
    }

    autoResizePrompt();
    const omni = $("omnibarForm");
    if (omni) {
      omni.classList.remove("is-flash");
      void omni.offsetWidth;
      omni.classList.add("is-flash");
      clearTimeout(applyTrendingReference._t);
      applyTrendingReference._t = setTimeout(() => omni.classList.remove("is-flash"), 700);
    }

    if (autoRun) {
      await handleOmnibarSubmit();
    } else {
      $("promptInput").focus();
      showToast(`Đã nạp công thức "${ref.title}" (${MODEL_SHORT_LABELS[state.model] || state.model} · ${state.aspect}).`);
    }
  }

  function openTrendingViewer(ref) {
    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = ref.title || "Mẫu tham chiếu";
    $("viewerHeadActions").innerHTML = "";
    const styleObj = STYLE_OPTIONS.find((s) => s.id === ref.style);
    const lightObj = LIGHTING_OPTIONS.find((l) => l.id === ref.lighting);
    const body = $("viewerContent");
    body.innerHTML = `
      <div class="viewer-split">
        <div class="viewer-stage">
          <img src="${escapeHtml(ref.image)}" alt="${escapeHtml(ref.title)}" width="${ref.width}" height="${ref.height}" />
        </div>
        <aside class="viewer-side">
          <div class="viewer-meta-line">
            <span class="pill-tag">${escapeHtml(ref.modelBadge)}</span>
            <span class="pill-tag">${escapeHtml(ref.capabilityBadge || MODE_LABELS[ref.mode] || "2K")}</span>
            <span class="pill-tag">${escapeHtml(ref.aspect)}</span>
            ${styleObj ? `<span class="pill-tag">${escapeHtml(styleObj.label)}</span>` : ""}
            ${lightObj && lightObj.id !== "auto" ? `<span class="pill-tag">${escapeHtml(lightObj.label)}</span>` : ""}
          </div>

          <div class="field">
            <span>Công thức câu lệnh (Prompt)</span>
            <p class="viewer-prompt">${escapeHtml(ref.prompt)}</p>
          </div>

          <div class="action-stack">
            <button type="button" class="btn btn-primary" id="tvUseBtn">Dùng mẫu này</button>
            <button type="button" class="btn btn-secondary" id="tvRunNowBtn">Tạo ngay 2K</button>
            <button type="button" class="btn btn-ghost btn-sm" id="tvCopyBtn">Sao chép câu lệnh</button>
          </div>

          <p class="muted" style="margin:4px 0 0;line-height:1.45;">
            Khi bấm "Tạo ngay 2K", tác phẩm mới sẽ tự chuyển sang tab <strong>Thư viện</strong> để giữ trang <strong>Khám phá</strong> luôn gọn gàng.
          </p>
        </aside>
      </div>
    `;

    $("tvUseBtn").addEventListener("click", async () => {
      dlg.close();
      await applyTrendingReference(ref, { autoRun: false });
    });
    $("tvRunNowBtn").addEventListener("click", async () => {
      dlg.close();
      await applyTrendingReference(ref, { autoRun: true });
    });
    $("tvCopyBtn").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(ref.prompt);
        showToast("Đã sao chép câu lệnh.");
      } catch {
        showToast("Không sao chép được.");
      }
    });

    if (!dlg.open) dlg.showModal();
  }

  function renderStream() {
    const grid = $("streamGrid");
    const empty = $("emptyState");
    const items = buildStreamItems();
    const totalAll = state.images.length + state.boards.length + state.svgs.length + state.layerSets.length;
    const badge = $("libraryCountBadge");
    if (badge) badge.textContent = String(totalAll);

    if (!items.length && totalAll === 0) {
      grid.innerHTML = "";
      empty.classList.remove("hidden");
      return;
    }
    empty.classList.add("hidden");

    if (!items.length) {
      grid.innerHTML = `<div class="muted" style="grid-column:1/-1;text-align:center;padding:48px 0;">Không có kết quả khớp bộ lọc hiện tại.</div>`;
      return;
    }

    grid.innerHTML = items.map(renderCardHtml).join("");

    grid.querySelectorAll(".media-card").forEach((card) => {
      card.addEventListener("click", (e) => {
        if (e.target.closest("button, a")) return;
        const { kind, id } = card.dataset;
        openItemViewer(kind, id);
      });
      card.addEventListener("keydown", (e) => {
        if ((e.key === "Enter" || e.key === " ") && !e.target.closest("button, a")) {
          e.preventDefault();
          openItemViewer(card.dataset.kind, card.dataset.id);
        }
      });
    });

    // Quick 1-click contextual actions right on each image
    grid.querySelectorAll("[data-act]").forEach((btn) => {
      btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const act = btn.dataset.act;
        const id = btn.dataset.id;
        if (act === "split") {
          const rec = state.images.find((r) => r.id === id);
          if (rec) await decomposeFromRecord(rec, "neural", "headless");
        } else if (act === "svg") {
          const rec = state.images.find((r) => r.id === id);
          if (rec) attachRecordForSvg(rec);
        } else if (act === "upscale") {
          await upscaleRecord(id);
        } else if (act === "remix") {
          const rec = state.images.find((r) => r.id === id);
          if (rec) remixRecord(rec);
        }
      });
    });
  }

  function renderCardHtml(item) {
    if (item.kind === "image") {
      const r = item.data;
      const isPortrait = r.aspect === "3:4" || r.aspect === "9:16";
      const scaleBadge = (r.scale || "1k").toUpperCase();
      return `
        <article class="media-card" tabindex="0" data-kind="image" data-id="${escapeHtml(r.id)}">
          <div class="media-thumb ${isPortrait ? "is-portrait" : ""}">
            <img src="${escapeHtml(mediaUrl(r.url))}" alt="${escapeHtml(item.title)}" loading="lazy" />
            <div class="card-badges">
              <span class="card-badge">${escapeHtml(scaleBadge)}</span>
              ${r.aspect ? `<span class="card-badge">${escapeHtml(r.aspect)}</span>` : ""}
            </div>
            <div class="card-overlay-actions">
              <button type="button" class="overlay-btn" data-act="split" data-id="${escapeHtml(r.id)}">Tách 4 lớp</button>
              <button type="button" class="overlay-btn" data-act="svg" data-id="${escapeHtml(r.id)}">Chữ SVG</button>
              ${r.scale !== "2k" ? `<button type="button" class="overlay-btn" data-act="upscale" data-id="${escapeHtml(r.id)}">Lên 2K</button>` : ""}
              <a class="overlay-btn" href="${escapeHtml(r.url)}" download>Tải về</a>
            </div>
          </div>
          <div class="media-meta">
            <span class="media-title">${escapeHtml(item.title)}</span>
            <span class="media-sub">Ảnh</span>
          </div>
        </article>`;
    }

    if (item.kind === "board") {
      const b = item.data;
      const imgs = (b.frames || []).filter((f) => f.image_url).slice(0, 4);
      const thumb = b.sheet_url
        ? `<img src="${escapeHtml(mediaUrl(b.sheet_url))}" alt="${escapeHtml(item.title)}" loading="lazy" />`
        : imgs.length
          ? `<div class="media-thumb-grid4">${imgs.map((f) => `<img src="${escapeHtml(mediaUrl(f.image_url))}" alt="" loading="lazy" />`).join("")}</div>`
          : `<div class="media-thumb-placeholder">Đang dựng 4 khung...</div>`;
      return `
        <article class="media-card" tabindex="0" data-kind="board" data-id="${escapeHtml(b.id)}">
          <div class="media-thumb">
            ${thumb}
            <div class="card-badges"><span class="card-badge">Board · 4 khung</span></div>
            <div class="card-overlay-actions">
              ${b.sheet_url ? `<a class="overlay-btn" href="${escapeHtml(b.sheet_url)}" download>Tải Board 2K</a>` : ""}
            </div>
          </div>
          <div class="media-meta">
            <span class="media-title">${escapeHtml(item.title)}</span>
            <span class="media-sub">Board</span>
          </div>
        </article>`;
    }

    if (item.kind === "svg") {
      const s = item.data;
      return `
        <article class="media-card" tabindex="0" data-kind="svg" data-id="${escapeHtml(s.id)}">
          <div class="media-thumb">
            <img src="${escapeHtml(mediaUrl(s.svg_url))}" alt="${escapeHtml(item.title)}" loading="lazy" />
            <div class="card-badges"><span class="card-badge">Chữ Depth SVG</span></div>
            <div class="card-overlay-actions">
              <a class="overlay-btn" href="${escapeHtml(s.svg_url)}" download>Tải .SVG</a>
            </div>
          </div>
          <div class="media-meta">
            <span class="media-title">${escapeHtml(item.title)}</span>
            <span class="media-sub">SVG</span>
          </div>
        </article>`;
    }

    const ls = item.data;
    const preview = (ls.layers || []).find((l) => l.index === 1)?.url || ls.layers?.[0]?.url || ls.source_url || "";
    const engBadge = ls.engine === "neural" ? "Neural 4-Layer" : `${(ls.layers || []).length} lớp PNG`;
    return `
      <article class="media-card" tabindex="0" data-kind="layers" data-id="${escapeHtml(ls.id)}">
        <div class="media-thumb is-checker">
          ${preview ? `<img src="${escapeHtml(mediaUrl(preview))}" alt="${escapeHtml(item.title)}" loading="lazy" />` : `<div class="media-thumb-placeholder">RGBA Layers</div>`}
          <div class="card-badges"><span class="card-badge">${escapeHtml(engBadge)}</span></div>
          <div class="card-overlay-actions">
            <a class="overlay-btn" href="/api/typography/layers/${encodeURIComponent(ls.id)}/zip" download>Tải .ZIP</a>
          </div>
        </div>
        <div class="media-meta">
          <span class="media-title">${escapeHtml(item.title)}</span>
          <span class="media-sub">Layer</span>
        </div>
      </article>`;
  }

  // ==================== Image Viewer & Contextual Actions ====================
  function openItemViewer(kind, id) {
    if (kind === "image") {
      const r = state.images.find((x) => x.id === id);
      if (r) openImageViewer(r);
      return;
    }
    window.FlowAgency?.openViewer?.(kind, id);
  }

  function openImageViewer(r) {
    const dlg = $("viewerDialog");
    $("viewerTitle").textContent = r.subject || "Chi tiết ảnh";
    $("viewerHeadActions").innerHTML = "";
    const fm = getFileManagerLabel();
    const body = $("viewerContent");
    body.innerHTML = `
      <div class="viewer-split">
        <div class="viewer-stage">
          <img src="${escapeHtml(mediaUrl(r.url))}" alt="${escapeHtml(r.subject || r.prompt)}" />
        </div>
        <aside class="viewer-side">
          <div class="viewer-meta-line">
            <span class="pill-tag">${escapeHtml((r.scale || "1k").toUpperCase())}</span>
            <span class="pill-tag">${escapeHtml(r.aspect || "")}</span>
            ${r.width && r.height ? `<span class="pill-tag">${r.width}×${r.height}</span>` : ""}
          </div>

          <div class="action-stack">
            <a class="btn btn-primary" href="${escapeHtml(r.url)}" download>Tải ảnh về máy</a>
            <div class="action-row-2">
              <button type="button" class="btn btn-secondary btn-sm" id="vSplitNeuralBtn">Tách 4 lớp AI</button>
              <button type="button" class="btn btn-secondary btn-sm" id="vSplitFlowBtn">Tách qua Flow</button>
            </div>
            <div class="action-row-2">
              <button type="button" class="btn btn-secondary btn-sm" id="vSvgBtn">Chèn chữ SVG</button>
              <button type="button" class="btn btn-secondary btn-sm" id="vRemixBtn">Tạo tương tự</button>
            </div>
            ${r.scale !== "2k" ? `<button type="button" class="btn btn-ghost btn-sm" id="vUpscaleBtn">Nâng nét 2K (miễn phí)</button>` : ""}
            <div class="action-row-2">
              <button type="button" class="btn btn-ghost btn-sm" id="vDriveBtn">Lưu Drive</button>
              <button type="button" class="btn btn-ghost btn-sm" id="vRevealBtn">Mở ${escapeHtml(fm)}</button>
            </div>
          </div>

          <details class="details-clean">
            <summary><span>Câu lệnh &amp; chi tiết</span></summary>
            <div class="details-body">
              <p class="viewer-prompt">${escapeHtml(r.prompt)}</p>
              <button type="button" class="btn btn-ghost btn-sm" id="vCopyPromptBtn">Sao chép câu lệnh</button>
            </div>
          </details>

          <button type="button" class="btn btn-danger btn-sm" id="vDeleteBtn">Xoá ảnh khỏi thư viện</button>
        </aside>
      </div>
    `;

    $("vSplitNeuralBtn").addEventListener("click", async () => {
      dlg.close();
      await decomposeFromRecord(r, "neural", "headless");
    });
    $("vSplitFlowBtn").addEventListener("click", async () => {
      dlg.close();
      await decomposeFromRecord(r, "flow", "headless");
    });
    $("vSvgBtn").addEventListener("click", () => {
      dlg.close();
      attachRecordForSvg(r);
    });
    $("vRemixBtn").addEventListener("click", () => {
      dlg.close();
      remixRecord(r);
    });
    $("vUpscaleBtn")?.addEventListener("click", async () => {
      dlg.close();
      await upscaleRecord(r.id);
    });
    $("vDriveBtn").addEventListener("click", async () => {
      try {
        await apiFetch(`/api/drive/sync/image/${encodeURIComponent(r.id)}`, { method: "POST" });
        showToast("Đã lưu ảnh vào Google Drive.");
      } catch (err) {
        showToast(err.message);
      }
    });
    $("vRevealBtn").addEventListener("click", async () => {
      try {
        await apiFetch(`/api/gallery/${encodeURIComponent(r.id)}/reveal`, { method: "POST" });
        showToast(`Đã mở trong ${fm}.`);
      } catch (err) {
        showToast(err.message);
      }
    });
    $("vCopyPromptBtn").addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(r.prompt);
        showToast("Đã sao chép câu lệnh.");
      } catch {
        showToast("Không sao chép được.");
      }
    });
    let armed = false;
    $("vDeleteBtn").addEventListener("click", async (e) => {
      if (!armed) {
        armed = true;
        e.currentTarget.textContent = "Bấm lần nữa để xoá";
        return;
      }
      try {
        await apiFetch(`/api/gallery/${encodeURIComponent(r.id)}`, { method: "DELETE" });
        dlg.close();
        await refreshLibrary();
        showToast("Đã xoá ảnh.");
      } catch (err) {
        showToast(err.message);
      }
    });

    if (!dlg.open) dlg.showModal();
  }

  // ==================== Omnibar Composer ====================
  function syncOmnibarUI() {
    $("chipModeLabel").textContent = MODE_LABELS[state.mode] || "Ảnh 2K";
    if ($("chipModelLabel")) {
      $("chipModelLabel").textContent = MODEL_SHORT_LABELS[state.model] || state.model;
    }
    if ($("modelSelect") && $("modelSelect").value !== state.model) {
      $("modelSelect").value = state.model;
    }
    $("chipAspectLabel").textContent = state.aspect;
    const sty = STYLE_OPTIONS.find((s) => s.id === state.style);
    $("chipStyleLabel").textContent = sty ? sty.label : "Ảnh thật";
    $("promptInput").placeholder = state.batchMode && state.mode === "image"
      ? "Mỗi dòng 1 ý tưởng ảnh (Cmd/Ctrl + Enter để tạo)..."
      : MODE_PLACEHOLDERS[state.mode] || MODE_PLACEHOLDERS.image;
    $("omnibarHint").textContent = state.batchMode && state.mode === "image" ? "⌘/Ctrl+Enter để tạo loạt" : "Enter để tạo";

    // Show/hide aspect/style chips when in layers mode
    $("chipAspectBtn").classList.toggle("hidden", state.mode === "layers");
    $("chipStyleBtn").classList.toggle("hidden", state.mode === "layers" || state.mode === "svg");
    $("chipModelBtn")?.classList.toggle("hidden", state.mode === "layers");

    const ctx = $("composerContextBar");
    if (state.mode === "svg") {
      ctx.classList.remove("hidden");
      ctx.innerHTML = `
        <input id="ctxSvgHeadline" class="context-input" type="text" placeholder="Tiêu đề chính (Headline)" />
        <input id="ctxSvgSub" class="context-input" type="text" placeholder="Mô tả phụ (tuỳ chọn)" />
        <input id="ctxSvgCta" class="context-input" type="text" placeholder="Nút / CTA (tuỳ chọn)" />
      `;
    } else if (state.mode === "board") {
      ctx.classList.remove("hidden");
      ctx.innerHTML = `
        <select id="ctxBoardType" class="context-input">
          ${BOARD_TYPES.map((t) => `<option value="${t.id}" ${t.id === state.boardType ? "selected" : ""}>${t.label}</option>`).join("")}
        </select>
        <input id="ctxBoardTitle" class="context-input" type="text" placeholder="Tên Board / Chiến dịch" />
        <input id="ctxBoardHeadline" class="context-input" type="text" placeholder="Headline / Nhân vật (tuỳ chọn)" />
      `;
      $("ctxBoardType")?.addEventListener("change", (e) => {
        state.boardType = e.target.value;
      });
    } else {
      ctx.classList.add("hidden");
      ctx.innerHTML = "";
    }

    const att = $("composerAttachment");
    if (state.attachment) {
      att.classList.remove("hidden");
      $("attachmentThumb").src = state.attachment.thumbUrl;
      $("attachmentName").textContent = state.attachment.name;
      $("attachmentRole").textContent =
        state.mode === "layers"
          ? "Ảnh nguồn để tách Layer PNG trong suốt"
          : state.mode === "svg"
            ? "Ảnh nền cho poster chữ sống SVG"
            : "Ảnh đính kèm · bấm Tách Layer PNG để tách ngay";
    } else {
      att.classList.add("hidden");
    }
    updateBrandLabels();
  }

  function autoResizePrompt() {
    const ta = $("promptInput");
    ta.style.height = "auto";
    ta.style.height = `${Math.min(150, ta.scrollHeight)}px`;
  }

  function attachRecordForSvg(rec) {
    state.mode = "svg";
    state.svgBaseRecordId = rec.id;
    state.attachment = { name: rec.subject || "Ảnh nền", thumbUrl: rec.url, recordId: rec.id };
    syncOmnibarUI();
    $("ctxSvgHeadline")?.focus();
    showToast("Nhập tiêu đề chính để tạo poster chữ sống trên ảnh này.");
  }

  function remixRecord(rec) {
    state.mode = "image";
    if (rec.aspect) state.aspect = rec.aspect;
    if (rec.style) state.style = rec.style;
    $("promptInput").value = rec.subject || rec.prompt || "";
    syncOmnibarUI();
    autoResizePrompt();
    $("promptInput").focus();
  }

  function ensureAuthBeforeRun() {
    if (state.demoMode || state.authStatus?.authenticated) return true;
    $("authBanner").classList.remove("hidden");
    showToast("Hãy đăng nhập Google 1 lần hoặc bật chế độ Offline để chạy.");
    return false;
  }

  async function upscaleRecord(id) {
    if (!ensureAuthBeforeRun()) return;
    try {
      const s = getSettingsPayload();
      await apiFetch(`/api/gallery/${encodeURIComponent(id)}/upscale`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ scale: "2k", profile: s.profile, visibility: s.visibility }),
      });
      switchMainView("library");
      window.scrollTo({ top: 0, behavior: "smooth" });
      await refreshJobs();
      kickPolling();
    } catch (err) {
      showToast(err.message);
    }
  }

  async function decomposeFromRecord(rec, engine = "neural", visibility = "headless") {
    const isLocal = engine === "neural" || engine === "local";
    if (!isLocal && !ensureAuthBeforeRun()) return;
    try {
      const s = getSettingsPayload();
      await apiFetch("/api/typography/layers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          record_id: rec.id,
          engine,
          profile: s.profile,
          visibility,
          demo: state.demoMode && engine === "flow",
        }),
      });
      switchMainView("library");
      window.scrollTo({ top: 0, behavior: "smooth" });
      await refreshJobs();
      kickPolling();
      showToast(engine === "neural" ? "Đang tách 4 lớp Neural AI & inpaint nền sạch..." : isLocal ? "Đang tách lớp Offline..." : "Đang tách lớp qua Google Flow AI...");
    } catch (err) {
      showToast(err.message);
    }
  }

  async function submitLayers(engine = null, visibility = null) {
    const useEngine = engine || state.layerEngine || "neural";
    const isLocal = useEngine === "neural" || useEngine === "local";
    if (!isLocal && !ensureAuthBeforeRun()) return;
    if (!state.attachment) {
      showToast("Hãy đính kèm hoặc kéo thả 1 ảnh vào thanh tạo để tách Layer.");
      $("attachFileInput").click();
      return;
    }
    const s = getSettingsPayload();
    const payload = {
      prompt: $("promptInput").value.trim() || null,
      engine: useEngine,
      profile: s.profile,
      visibility: visibility || s.visibility,
      demo: state.demoMode && useEngine === "flow",
    };
    if (state.attachment.base64) {
      payload.upload_base64 = state.attachment.base64;
      payload.upload_filename = state.attachment.filename || state.attachment.name;
    } else if (state.attachment.recordId) {
      payload.record_id = state.attachment.recordId;
    }
    try {
      await apiFetch("/api/typography/layers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      $("promptInput").value = "";
      autoResizePrompt();
      switchMainView("library");
      window.scrollTo({ top: 0, behavior: "smooth" });
      await refreshJobs();
      kickPolling();
      showToast(useEngine === "neural" ? "Đang tách 4 lớp Neural AI & inpaint nền sạch..." : isLocal ? "Đang tách nhanh Offline..." : "Đang tách các lớp PNG qua Google Flow...");
    } catch (err) {
      showToast(err.message);
    }
  }

  async function handleOmnibarSubmit(e) {
    if (e) e.preventDefault();
    const text = $("promptInput").value.trim();

    if (state.mode === "layers") {
      await submitLayers();
      return;
    }

    if (!ensureAuthBeforeRun()) return;
    const s = getSettingsPayload();

    try {
      if (state.mode === "image") {
        if (!text) {
          $("promptInput").focus();
          return;
        }
        const body = {
          style: state.style,
          lighting: state.lighting,
          aspect: state.aspect,
          upscale: state.upscale,
          count: state.count,
          model: state.model,
          keep_original: state.keepOriginal,
          brand_kit_id: state.brandKitId || null,
          profile: s.profile,
          project_id: s.project_id,
          visibility: s.visibility,
          demo: state.demoMode,
        };
        if (state.batchMode && text.includes("\n")) {
          body.prompts = text.split("\n").map((l) => l.trim()).filter(Boolean);
        } else {
          body.subject = text;
        }
        await apiFetch("/api/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
      } else if (state.mode === "board") {
        if (!text) {
          showToast("Nhập concept / brief để tạo Board 4 khung.");
          $("promptInput").focus();
          return;
        }
        await apiFetch("/api/boards/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            board_type: state.boardType,
            title: ($("ctxBoardTitle")?.value || "").trim() || text.slice(0, 42),
            brief: text,
            headline: ($("ctxBoardHeadline")?.value || "").trim(),
            brand_kit_id: state.brandKitId || null,
            style: state.style,
            lighting: state.lighting,
            aspect: state.aspect,
            model: state.model,
            upscale: state.upscale,
            profile: s.profile,
            visibility: s.visibility,
            demo: state.demoMode,
          }),
        });
      } else if (state.mode === "svg") {
        const headline = ($("ctxSvgHeadline")?.value || "").trim();
        if (!text && !headline) {
          showToast("Nhập tiêu đề hoặc mô tả poster.");
          $("ctxSvgHeadline")?.focus();
          return;
        }
        await apiFetch("/api/typography/svg", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            title: headline || text.slice(0, 42),
            prompt: text || headline,
            headline,
            subheadline: ($("ctxSvgSub")?.value || "").trim(),
            cta_text: ($("ctxSvgCta")?.value || "").trim(),
            aspect: state.aspect,
            brand_kit_id: state.brandKitId || null,
            base_record_id: state.svgBaseRecordId || null,
            profile: s.profile,
            project_id: s.project_id,
            visibility: s.visibility,
            demo: state.demoMode,
          }),
        });
        state.svgBaseRecordId = null;
      }

      $("promptInput").value = "";
      autoResizePrompt();
      switchMainView("library");
      window.scrollTo({ top: 0, behavior: "smooth" });
      await refreshJobs();
      kickPolling();
    } catch (err) {
      showToast(err.message);
    }
  }

  // ==================== Anchored Popover Chip Menus ====================
  function closeChipMenu() {
    const menu = $("chipMenu");
    menu.classList.add("hidden");
    menu.innerHTML = "";
    ["chipModeBtn", "chipModelBtn", "chipAspectBtn", "chipStyleBtn", "chipBrandBtn", "chipTuneBtn"].forEach((id) => {
      $(id)?.setAttribute("aria-expanded", "false");
    });
    state.openMenuId = null;
  }

  function openChipMenu(triggerId, html, onBind) {
    if (state.openMenuId === triggerId) {
      closeChipMenu();
      return;
    }
    closeChipMenu();
    const trigger = $(triggerId);
    const menu = $("chipMenu");
    menu.innerHTML = html;
    menu.classList.remove("hidden");
    trigger.setAttribute("aria-expanded", "true");
    state.openMenuId = triggerId;

    const r = trigger.getBoundingClientRect();
    const mw = menu.offsetWidth || 220;
    const left = Math.max(12, Math.min(window.innerWidth - mw - 12, r.left));
    menu.style.left = `${left}px`;
    menu.style.bottom = `${window.innerHeight - r.top + 8}px`;
    menu.style.top = "auto";
    if (onBind) onBind(menu);
  }

  async function handleAttachFile(file) {
    if (!file || !file.type.startsWith("image/")) {
      showToast("Chỉ hỗ trợ file ảnh PNG, JPG hoặc WebP.");
      return;
    }
    try {
      const dataUrl = await readFileAsDataUrl(file);
      state.attachment = { name: file.name, thumbUrl: dataUrl, base64: dataUrl, filename: file.name };
      if (state.mode === "image" && !$("promptInput").value.trim()) {
        state.mode = "layers";
      }
      syncOmnibarUI();
      showToast("Đã đính kèm ảnh. Bấm Tách Layer PNG hoặc gõ yêu cầu.");
    } catch (err) {
      showToast(err.message);
    }
  }

  // ==================== Event Wiring ====================
  function wireEvents() {
    initDialogLightDismissFallback();
    applyTheme(state.theme, false);

    $("themeToggleBtn").addEventListener("click", toggleThemeQuick);
    document.querySelectorAll("[data-set-theme]").forEach((btn) => {
      btn.addEventListener("click", () => applyTheme(btn.dataset.setTheme, true));
    });

    $("brandHomeBtn").addEventListener("click", () => {
      state.trendCategory = "all";
      state.trendModel = "all";
      document.querySelectorAll("#trendingCategoryNav .cat-pill").forEach((p) => p.classList.toggle("active", p.dataset.trendCat === "all"));
      document.querySelectorAll("#trendingModelNav .filter-pill").forEach((p) => p.classList.toggle("active", p.dataset.trendModel === "all"));
      renderTrending();
      switchMainView("explore");
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // Primary Topbar Tabs (Explore Home vs Saved Library) with keyboard support
    const tabList = document.querySelector(".primary-tabs");
    if (tabList) {
      const tabs = Array.from(tabList.querySelectorAll('[role="tab"]'));
      tabs.forEach((tab) => {
        tab.addEventListener("click", () => switchMainView(tab.dataset.view));
      });
      tabList.addEventListener("keydown", (e) => {
        const idx = tabs.indexOf(document.activeElement);
        if (idx === -1) return;
        let nextIdx = -1;
        if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
        else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
        else if (e.key === "Home") nextIdx = 0;
        else if (e.key === "End") nextIdx = tabs.length - 1;
        if (nextIdx >= 0) {
          e.preventDefault();
          switchMainView(tabs[nextIdx].dataset.view, { focusTab: true });
        }
      });
    }

    $("goExploreFromEmptyBtn")?.addEventListener("click", () => {
      switchMainView("explore");
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    // Trending Showcase Filters
    document.querySelectorAll("#trendingModelNav .filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.trendModel = pill.dataset.trendModel || "all";
        document.querySelectorAll("#trendingModelNav .filter-pill").forEach((p) => p.classList.toggle("active", p === pill));
        renderTrending();
      });
    });

    document.querySelectorAll("#trendingCategoryNav .cat-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.trendCategory = pill.dataset.trendCat || "all";
        document.querySelectorAll("#trendingCategoryNav .cat-pill").forEach((p) => p.classList.toggle("active", p === pill));
        pill.scrollIntoView({ block: "nearest", inline: "nearest" });
        renderTrending();
      });
    });

    document.querySelectorAll("#streamFilterNav .filter-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.filter = pill.dataset.filter;
        document.querySelectorAll("#streamFilterNav .filter-pill").forEach((p) => p.classList.toggle("active", p === pill));
        renderStream();
      });
    });

    $("searchInput").addEventListener("input", (e) => {
      state.search = e.target.value;
      renderStream();
    });

    // Top bar actions
    $("openBrandDrawerBtn").addEventListener("click", () => window.FlowAgency?.openBrandDrawer?.());
    $("statusChip").addEventListener("click", () => $("settingsDialog").showModal());
    $("openSettingsBtn").addEventListener("click", () => {
      $("settingsDialog").showModal();
      window.FlowAgency?.refreshDriveStatus?.();
      window.FlowAgency?.refreshCanvaStatus?.();
    });
    $("openFolderBtn").addEventListener("click", async () => {
      try {
        await apiFetch("/api/system/open-folder", { method: "POST" });
        showToast(`Đã mở thư mục trong ${getFileManagerLabel()}.`);
      } catch (err) {
        showToast(err.message);
      }
    });

    // Auth banner & settings auth
    $("bannerLoginBtn").addEventListener("click", startGoogleLogin);
    $("bannerDoneLoginBtn").addEventListener("click", completeGoogleLogin);
    $("bannerDemoBtn").addEventListener("click", () => {
      state.demoMode = true;
      $("demoSwitch").checked = true;
      updateAuthUI();
      showToast("Đã bật chế độ xem thử Offline.");
    });
    $("bannerDismissBtn").addEventListener("click", () => {
      state.authBannerDismissed = true;
      $("authBanner").classList.add("hidden");
    });
    $("setLoginBtn").addEventListener("click", startGoogleLogin);
    $("setDoneLoginBtn").addEventListener("click", completeGoogleLogin);
    $("setCheckBtn").addEventListener("click", () => refreshAuthStatus({ force: true }));

    // Settings switches
    $("demoSwitch").addEventListener("change", (e) => {
      state.demoMode = e.target.checked;
      updateAuthUI();
    });
    $("keepOrigSwitch").addEventListener("change", (e) => {
      state.keepOriginal = e.target.checked;
    });
    $("modelSelect").addEventListener("change", (e) => {
      state.model = e.target.value;
      if (state.model === "nano3") {
        state.count = 1;
        if (state.mode === "image" && ($("visibilitySelect")?.value || "headless") === "headless") {
          state.aspect = "9:16";
        }
      }
      syncOmnibarUI();
    });

    // Omnibar input & drag-drop
    $("omnibarForm").addEventListener("submit", handleOmnibarSubmit);
    $("promptInput").addEventListener("input", autoResizePrompt);
    $("promptInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.isComposing) {
        if (state.batchMode && state.mode === "image") {
          if (e.metaKey || e.ctrlKey) {
            e.preventDefault();
            handleOmnibarSubmit();
          }
        } else if (!e.shiftKey) {
          e.preventDefault();
          handleOmnibarSubmit();
        }
      }
    });

    $("attachBtn").addEventListener("click", () => $("attachFileInput").click());
    $("attachFileInput").addEventListener("change", (e) => {
      const f = e.target.files?.[0];
      if (f) handleAttachFile(f);
      e.target.value = "";
    });
    $("attachmentClearBtn").addEventListener("click", () => {
      state.attachment = null;
      state.svgBaseRecordId = null;
      syncOmnibarUI();
    });
    $("attachmentQuickSplitBtn").addEventListener("click", () => submitLayers("neural", "headless"));

    const omni = $("omnibarForm");
    omni.addEventListener("dragover", (e) => {
      e.preventDefault();
      omni.classList.add("is-dragover");
    });
    omni.addEventListener("dragleave", () => omni.classList.remove("is-dragover"));
    omni.addEventListener("drop", (e) => {
      e.preventDefault();
      omni.classList.remove("is-dragover");
      const f = e.dataTransfer?.files?.[0];
      if (f) handleAttachFile(f);
    });

    // Chip Popovers
    $("chipModeBtn").addEventListener("click", () => {
      const html = `
        <div class="menu-section-label">Chế độ tạo</div>
        ${Object.entries(MODE_LABELS)
          .map(
            ([id, label]) =>
              `<button type="button" class="menu-item ${state.mode === id ? "active" : ""}" data-pick-mode="${id}"><span>${label}</span></button>`
          )
          .join("")}
      `;
      openChipMenu("chipModeBtn", html, (menu) => {
        menu.querySelectorAll("[data-pick-mode]").forEach((b) => {
          b.addEventListener("click", () => {
            state.mode = b.dataset.pickMode;
            syncOmnibarUI();
            closeChipMenu();
          });
        });
      });
    });

    $("chipModelBtn")?.addEventListener("click", () => {
      const html = `
        <div class="menu-section-label">Thế hệ Model Google Flow</div>
        ${MODEL_OPTIONS.map(
          (m) => `
            <button type="button" class="menu-item ${state.model === m.id ? "active" : ""}" data-pick-model="${m.id}">
              <span style="display:flex;flex-direction:column;gap:2px;">
                <span>${escapeHtml(m.label)}</span>
                <span class="menu-item-sub">${escapeHtml(m.sub)}</span>
              </span>
            </button>`
        ).join("")}
      `;
      openChipMenu("chipModelBtn", html, (menu) => {
        menu.querySelectorAll("[data-pick-model]").forEach((b) => {
          b.addEventListener("click", () => {
            state.model = b.dataset.pickModel;
            if (state.model === "nano3") {
              state.count = 1;
              if (state.mode === "image" && ($("visibilitySelect")?.value || "headless") === "headless") {
                state.aspect = "9:16";
              }
            }
            syncOmnibarUI();
            closeChipMenu();
          });
        });
      });
    });

    $("chipAspectBtn").addEventListener("click", () => {
      const html = `<div class="menu-section-label">Tỉ lệ khung hình</div>${ASPECTS.map(
        (a) => `<button type="button" class="menu-item ${state.aspect === a ? "active" : ""}" data-pick-aspect="${a}"><span>${a}</span></button>`
      ).join("")}`;
      openChipMenu("chipAspectBtn", html, (menu) => {
        menu.querySelectorAll("[data-pick-aspect]").forEach((b) => {
          b.addEventListener("click", () => {
            state.aspect = b.dataset.pickAspect;
            syncOmnibarUI();
            closeChipMenu();
          });
        });
      });
    });

    $("chipStyleBtn").addEventListener("click", () => {
      const html = `<div class="menu-section-label">Phong cách hình ảnh</div>${STYLE_OPTIONS.map(
        (s) => `<button type="button" class="menu-item ${state.style === s.id ? "active" : ""}" data-pick-style="${s.id}"><span>${s.label}</span></button>`
      ).join("")}`;
      openChipMenu("chipStyleBtn", html, (menu) => {
        menu.querySelectorAll("[data-pick-style]").forEach((b) => {
          b.addEventListener("click", () => {
            state.style = b.dataset.pickStyle;
            syncOmnibarUI();
            closeChipMenu();
          });
        });
      });
    });

    $("chipBrandBtn").addEventListener("click", () => {
      const html = `
        <div class="menu-section-label">Brand Kit</div>
        <button type="button" class="menu-item ${!state.brandKitId ? "active" : ""}" data-pick-brand=""><span>Không gắn Brand</span></button>
        ${state.brandKits
          .map(
            (k) =>
              `<button type="button" class="menu-item ${state.brandKitId === k.id ? "active" : ""}" data-pick-brand="${escapeHtml(k.id)}">
                <span>${escapeHtml(k.name)}</span>
                <span class="brand-dot" style="background:${escapeHtml(k.primary_hex || "#a8c7fa")}"></span>
              </button>`
          )
          .join("")}
        <div class="menu-divider"></div>
        <button type="button" class="menu-item" data-open-bk="1"><span>Quản lý Brand Kit...</span></button>
      `;
      openChipMenu("chipBrandBtn", html, (menu) => {
        menu.querySelectorAll("[data-pick-brand]").forEach((b) => {
          b.addEventListener("click", () => {
            state.brandKitId = b.dataset.pickBrand;
            updateBrandLabels();
            closeChipMenu();
          });
        });
        menu.querySelector("[data-open-bk]")?.addEventListener("click", () => {
          closeChipMenu();
          window.FlowAgency?.openBrandDrawer?.();
        });
      });
    });

    $("chipTuneBtn").addEventListener("click", () => {
      const html = `
        <div class="tune-grid">
          <div class="tune-row">
            <span>Số ảnh</span>
            <div class="seg-pills">${[1, 2, 3, 4]
              .map((n) => `<button type="button" class="seg-pill ${state.count === n ? "active" : ""}" data-tune-count="${n}">${n}</button>`)
              .join("")}</div>
          </div>
          <div class="tune-row">
            <span>Độ nét</span>
            <div class="seg-pills">
              <button type="button" class="seg-pill ${state.upscale === "2k" ? "active" : ""}" data-tune-up="2k">2K (0đ)</button>
              <button type="button" class="seg-pill ${state.upscale === "none" ? "active" : ""}" data-tune-up="none">1K Nhanh</button>
            </div>
          </div>
          <div class="tune-row">
            <span>Ánh sáng</span>
            <select id="tuneLightSel" class="select" style="height:30px;padding:0 8px;">
              ${LIGHTING_OPTIONS.map((l) => `<option value="${l.id}" ${state.lighting === l.id ? "selected" : ""}>${l.label}</option>`).join("")}
            </select>
          </div>
          <div class="tune-row">
            <span>Tách Layer mặc định</span>
            <div class="seg-pills">
              <button type="button" class="seg-pill ${state.layerEngine === "neural" ? "active" : ""}" data-tune-le="neural">Neural 4-Layer</button>
              <button type="button" class="seg-pill ${state.layerEngine === "flow" ? "active" : ""}" data-tune-le="flow">Flow AI</button>
            </div>
          </div>
          <div class="tune-row">
            <label style="display:flex;align-items:center;justify-content:space-between;cursor:pointer;">
              <span>Nhiều dòng (Batch)</span>
              <input id="tuneBatchChk" type="checkbox" class="switch" ${state.batchMode ? "checked" : ""} />
            </label>
          </div>
        </div>
      `;
      openChipMenu("chipTuneBtn", html, (menu) => {
        menu.querySelectorAll("[data-tune-count]").forEach((b) =>
          b.addEventListener("click", () => {
            state.count = Number(b.dataset.tuneCount);
            menu.querySelectorAll("[data-tune-count]").forEach((x) => x.classList.toggle("active", x === b));
          })
        );
        menu.querySelectorAll("[data-tune-up]").forEach((b) =>
          b.addEventListener("click", () => {
            state.upscale = b.dataset.tuneUp;
            menu.querySelectorAll("[data-tune-up]").forEach((x) => x.classList.toggle("active", x === b));
          })
        );
        menu.querySelectorAll("[data-tune-le]").forEach((b) =>
          b.addEventListener("click", () => {
            state.layerEngine = b.dataset.tuneLe;
            menu.querySelectorAll("[data-tune-le]").forEach((x) => x.classList.toggle("active", x === b));
          })
        );
        menu.querySelector("#tuneLightSel")?.addEventListener("change", (e) => (state.lighting = e.target.value));
        menu.querySelector("#tuneBatchChk")?.addEventListener("change", (e) => {
          state.batchMode = e.target.checked;
          syncOmnibarUI();
        });
      });
    });

    document.addEventListener("click", (e) => {
      if (!state.openMenuId) return;
      if (!e.target.closest("#chipMenu") && !e.target.closest(".chip")) {
        closeChipMenu();
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && state.openMenuId) closeChipMenu();
    });

    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && hasActivePollingWork()) kickPolling();
      else if (document.hidden && _pollTimer !== null) {
        clearTimeout(_pollTimer);
        _pollTimer = null;
      }
    });
    window.addEventListener("focus", () => {
      if (hasActivePollingWork()) kickPolling();
    });
  }

  window.FlowStudio = {
    state,
    apiFetch,
    showToast,
    escapeHtml,
    mediaUrl,
    getFileManagerLabel,
    getSettingsPayload,
    readFileAsDataUrl,
    refreshLibrary,
    refreshJobs,
    kickPolling,
    updateBrandLabels,
    decomposeFromRecord,
    switchMainView,
  };

  async function init() {
    wireEvents();
    syncOmnibarUI();
    switchMainView("explore");
    renderTrending();
    try {
      state.meta = await apiFetch("/api/meta");
      applyPlatformLabels();
    } catch (err) {
      showToast(`Không tải được cấu hình: ${err.message}`);
    }
    await Promise.all([refreshAuthStatus({ silent: true }), refreshJobs(), refreshLibrary()]);
    if (window.FlowAgency?.init) await window.FlowAgency.init();
    scheduleNextPoll(1500);
  }

  init();
})();
