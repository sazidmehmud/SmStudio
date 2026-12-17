/* ==========================================================================
   SmStudio v2.0 — player.js
   MediaSession (lock-screen), speed control, skip, resume, mini-player.
   ========================================================================== */
(function () {
  "use strict";

  const modal = document.getElementById("playerModal");
  if (!modal) return;

  const titleEl = document.getElementById("playerTitle");
  const videoEl = document.getElementById("playerVideo");
  const audioEl = document.getElementById("playerAudio");
  const imageEl = document.getElementById("playerImage");

  const btnPlay = document.getElementById("playerPlay");
  const btnSkipBack = document.getElementById("playerSkipBack");
  const btnSkipFwd = document.getElementById("playerSkipFwd");
  const btnSpeed = document.getElementById("playerSpeed");
  const btnFull = document.getElementById("playerFullscreen");
  const ctrlBar = document.getElementById("playerControls");

  const mini = document.getElementById("miniPlayer");
  const miniTitle = document.getElementById("miniPlayerTitle");
  const miniBar = document.getElementById("miniPlayerBar");
  const miniToggle = document.getElementById("miniPlayerToggle");
  const miniClose = document.getElementById("miniPlayerClose");
  const miniExpand = document.getElementById("miniPlayerExpand");
  const miniThumb = document.getElementById("miniPlayerThumb");

  const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 2];
  let speedIdx = 2;

  let current = null;
  let modalOpen = false;
  let modalInHistory = false;
  let resumeSaveTimer = null;

  function iconHref(name) { return `/icons/ui-sprite.svg#i-${name}`; }

  function setMiniIcon(name) {
    if (!miniThumb) return;
    const use = miniThumb.querySelector("use");
    if (use) use.setAttribute("href", iconHref(name));
  }

  function updateMiniToggle() {
    if (!miniToggle) return;
    const use = miniToggle.querySelector("use");
    if (!use) return;
    const playing = !!(current && current.mediaEl && !current.mediaEl.paused);
    use.setAttribute("href", iconHref(playing ? "pause" : "play"));
  }

  function updateModalPlayButton() {
    if (!btnPlay) return;
    const use = btnPlay.querySelector("use");
    if (!use) return;
    const playing = !!(current && current.mediaEl && !current.mediaEl.paused);
    use.setAttribute("href", iconHref(playing ? "pause" : "play"));
  }

  function updateMiniProgress(forcePct) {
    if (!miniBar) return;
    let pct = 0;
    if (typeof forcePct === "number") pct = forcePct;
    else if (current && current.mediaEl && isFinite(current.mediaEl.duration) && current.mediaEl.duration > 0) {
      pct = (current.mediaEl.currentTime / current.mediaEl.duration) * 100;
    }
    miniBar.style.width = Math.max(0, Math.min(100, pct)) + "%";
  }

  function isPlayable(file) {
    return !!file && (file.kind === "audio" || file.kind === "video");
  }

  function clearMediaElements() {
    try { videoEl.pause(); } catch (_) {}
    try { audioEl.pause(); } catch (_) {}
    videoEl.removeAttribute("src");
    audioEl.removeAttribute("src");
    imageEl.removeAttribute("src");
    try { videoEl.load(); } catch (_) {}
    try { audioEl.load(); } catch (_) {}
    videoEl.classList.add("hidden");
    audioEl.classList.add("hidden");
    imageEl.classList.add("hidden");
  }

  function updateMiniVisibility() {
    if (!mini) return;
    const settings = (window.Sm && Sm.getSettings()) || {};
    const allow = settings.miniPlayer !== false;
    const show = !!current && allow && !modalOpen && isPlayable(current.file) && !!current.mediaEl;
    if (show) {
      mini.classList.remove("hidden");
      document.body.classList.add("has-mini");
      if (miniTitle) miniTitle.textContent = current.file.name || "Media";
      setMiniIcon(current.file.kind === "video" ? "film" : "music");
      updateMiniToggle();
      updateMiniProgress();
    } else {
      mini.classList.add("hidden");
      document.body.classList.remove("has-mini");
    }
  }

  function resumeKey(name) { return "smstudio_resume_" + name; }
  function saveResume() {
    if (!current || !current.mediaEl) return;
    try {
      const t = current.mediaEl.currentTime;
      if (t > 3) localStorage.setItem(resumeKey(current.file.name), String(t));
    } catch (_) {}
  }
  function loadResume(name) {
    try {
      const v = localStorage.getItem(resumeKey(name));
      return v ? parseFloat(v) : 0;
    } catch (_) { return 0; }
  }
  function clearResume(name) {
    try { localStorage.removeItem(resumeKey(name)); } catch (_) {}
  }

  function setupMediaSession(file, mediaEl) {
    if (!("mediaSession" in navigator)) return;
    try {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: file.name || "Media",
        artist: "SmStudio",
        album: "SmStudio",
      });
      navigator.mediaSession.setActionHandler("play", () => { mediaEl.play().catch(() => {}); });
      navigator.mediaSession.setActionHandler("pause", () => { try { mediaEl.pause(); } catch (_) {} });
      navigator.mediaSession.setActionHandler("seekbackward", (d) => {
        const delta = (d && d.seekOffset) || 5;
        mediaEl.currentTime = Math.max(0, mediaEl.currentTime - delta);
      });
      navigator.mediaSession.setActionHandler("seekforward", (d) => {
        const delta = (d && d.seekOffset) || 5;
        mediaEl.currentTime = Math.min(mediaEl.duration || Infinity, mediaEl.currentTime + delta);
      });
      navigator.mediaSession.setActionHandler("seekto", (d) => {
        if (d && d.seekTime != null) mediaEl.currentTime = d.seekTime;
      });
      navigator.mediaSession.setActionHandler("stop", () => stopCurrent());
    } catch (_) {}
  }

  function clearMediaSession() {
    if (!("mediaSession" in navigator)) return;
    try {
      navigator.mediaSession.metadata = null;
      ["play", "pause", "seekbackward", "seekforward", "seekto", "stop"].forEach((a) => {
        try { navigator.mediaSession.setActionHandler(a, null); } catch (_) {}
      });
    } catch (_) {}
  }

  function applySpeed(speed) {
    if (!current || !current.mediaEl) return;
    try { current.mediaEl.playbackRate = speed; } catch (_) {}
    if (btnSpeed) btnSpeed.textContent = speed + "x";
  }

  function cycleSpeed() {
    speedIdx = (speedIdx + 1) % SPEEDS.length;
    applySpeed(SPEEDS[speedIdx]);
  }

  function skip(delta) {
    if (!current || !current.mediaEl) return;
    const el = current.mediaEl;
    try {
      el.currentTime = Math.max(0, Math.min(el.duration || Infinity, el.currentTime + delta));
    } catch (_) {}
  }

  function togglePlay() {
    if (!current || !current.mediaEl) return;
    const el = current.mediaEl;
    if (el.paused) el.play().catch(() => {});
    else try { el.pause(); } catch (_) {}
    setTimeout(() => { updateModalPlayButton(); updateMiniToggle(); }, 0);
  }

  function toggleFullscreen() {
    if (!current || current.file.kind !== "video") return;
    try {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (videoEl.requestFullscreen) videoEl.requestFullscreen();
      else if (videoEl.webkitEnterFullscreen) videoEl.webkitEnterFullscreen();
    } catch (_) {}
  }

  function stopCurrent() {
    if (current && current.mediaEl) {
      try { current.mediaEl.pause(); } catch (_) {}
    }
    clearMediaElements();
    clearMediaSession();
    current = null;
    modalOpen = false;
    modalInHistory = false;
    modal.classList.add("hidden");
    updateMiniVisibility();
  }

  function showModalVisual() {
    modalOpen = true;
    modal.classList.remove("hidden");
    updateMiniVisibility();
    updateModalPlayButton();
  }

  function ensureModalInHistory() {
    if (modalInHistory) return;
    if (!window.SmNav) return;
    modalInHistory = true;
    window.SmNav.openModal("playerModal", closeModalSilent);
  }

  function closeModalSilent() {
    modalOpen = false;
    modalInHistory = false;
    modal.classList.add("hidden");
    if (!current || !current.mediaEl || !isPlayable(current.file)) {
      clearMediaElements();
      clearMediaSession();
      current = null;
      updateMiniVisibility();
      return;
    }
    updateMiniVisibility();
  }

  function closeModal() {
    if (window.SmNav) window.SmNav.closeModalExplicit("playerModal", closeModalSilent);
    else closeModalSilent();
  }

  function openPlayer(file) {
    if (!file) return;
    if (current && current.file && current.file.name === file.name) {
      showModalVisual();
      ensureModalInHistory();
      return;
    }
    if (current && current.mediaEl) {
      try { current.mediaEl.pause(); } catch (_) {}
    }
    clearMediaElements();
    clearMediaSession();

    current = { file: file, mediaEl: null };
    if (titleEl) titleEl.textContent = file.name || "Media";
    const src = window.API.streamUrl(file.name);

    if (file.kind === "video") {
      videoEl.src = src;
      videoEl.classList.remove("hidden");
      current.mediaEl = videoEl;
    } else if (file.kind === "audio") {
      audioEl.src = src;
      audioEl.classList.remove("hidden");
      current.mediaEl = audioEl;
    } else if (file.kind === "image") {
      imageEl.src = src;
      imageEl.classList.remove("hidden");
    } else {
      if (titleEl) titleEl.textContent = `${file.name} (preview unavailable)`;
    }

    if (ctrlBar) ctrlBar.classList.toggle("hidden", !isPlayable(file));
    if (btnFull) btnFull.classList.toggle("hidden", file.kind !== "video");

    showModalVisual();
    ensureModalInHistory();

    if (current.mediaEl) {
      setupMediaSession(file, current.mediaEl);
      const settings = (window.Sm && Sm.getSettings()) || {};
      const autoplay = settings.autoplay !== false;
      applySpeed(SPEEDS[speedIdx]);

      const el = current.mediaEl;
      const onMeta = () => {
        el.removeEventListener("loadedmetadata", onMeta);
        const saved = loadResume(file.name);
        if (saved > 3 && el.duration && saved < el.duration - 3) {
          try { el.currentTime = saved; } catch (_) {}
        }
        if (autoplay) el.play().catch(() => {});
        else try { el.load(); } catch (_) {}
      };
      el.addEventListener("loadedmetadata", onMeta);
    }
  }

  modal.querySelectorAll("[data-close='playerModal']").forEach((el) => el.addEventListener("click", closeModal));
  if (miniToggle) miniToggle.addEventListener("click", togglePlay);
  if (miniClose) miniClose.addEventListener("click", stopCurrent);
  if (miniExpand) {
    miniExpand.addEventListener("click", () => {
      if (!current) return;
      showModalVisual();
      ensureModalInHistory();
    });
    miniExpand.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); miniExpand.click(); }
    });
  }
  if (btnPlay) btnPlay.addEventListener("click", togglePlay);
  if (btnSkipBack) btnSkipBack.addEventListener("click", () => skip(-5));
  if (btnSkipFwd) btnSkipFwd.addEventListener("click", () => skip(5));
  if (btnSpeed) btnSpeed.addEventListener("click", cycleSpeed);
  if (btnFull) btnFull.addEventListener("click", toggleFullscreen);

  [videoEl, audioEl].forEach((el) => {
    el.addEventListener("timeupdate", () => {
      if (current && current.mediaEl === el) {
        updateMiniProgress();
        if (!resumeSaveTimer) {
          resumeSaveTimer = setTimeout(() => { resumeSaveTimer = null; saveResume(); }, 1000);
        }
      }
    });
    el.addEventListener("play", () => {
      if (current && current.mediaEl === el) { updateMiniToggle(); updateModalPlayButton(); }
    });
    el.addEventListener("pause", () => {
      if (current && current.mediaEl === el) { updateMiniToggle(); updateModalPlayButton(); }
    });
    el.addEventListener("ended", () => {
      if (current && current.mediaEl === el) {
        updateMiniProgress(100);
        updateMiniToggle();
        updateModalPlayButton();
        clearResume(current.file.name);
      }
    });
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !modal.classList.contains("hidden")) closeModal();
  });

  window.Player = {
    open: openPlayer,
    close: closeModal,
    stop: stopCurrent,
    refreshMiniVisibility: updateMiniVisibility,
  };
})();
