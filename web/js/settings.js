(function () {
  "use strict";
  if (!window.Sm || !window.API) return;
  const $ = Sm.$;

  function setStatus(id, text, cls) {
    const el = $(id);
    if (!el) return;
    el.textContent = text || "—";
    el.className = "status-card-value" + (cls ? " " + cls : "");
  }

  async function loadSystemInfo() {
    try {
      const info = await API.systemInfo();
      setStatus("#stApp", info.version ? "v" + info.version : info.app, "ok");
      const py = $("#stPython");
      if (py) py.textContent = "Python " + (info.python || "—");
      setStatus("#stYtdlp", info.yt_dlp || "Not installed", info.yt_dlp ? "ok" : "bad");
      setStatus("#stFfmpeg", info.ffmpeg || "Not installed", info.ffmpeg ? "ok" : "bad");
      const fp = $("#stFfprobe");
      if (fp) fp.textContent = "ffprobe " + (info.ffprobe || "—");
      setStatus("#stAria", info.aria2c || "Not installed", info.aria2c ? "ok" : "warn");
      const dir = $("#serverDownloadDir");
      if (dir) dir.textContent = info.download_dir || "—";
      const ver = $("#settingsVersion");
      if (ver && info.version) ver.textContent = "v" + info.version;
      Sm.updateNetworkUI(true);
    } catch (err) {
      Sm.updateNetworkUI(false);
      Sm.toast(err.message || "Failed to load system info", "error");
    }
  }

  async function loadServerSettings() {
    try {
      const s = await API.getServerSettings();
      const q = $("#serverQuality");
      if (q && s.default_quality) q.value = s.default_quality;
      const c = $("#serverConcurrency");
      if (c && s.max_downloads) c.value = String(s.max_downloads);
      if (s.default_quality) Sm.setSetting("quality", s.default_quality);
    } catch (_) {}
  }

  function syncClientControls() {
    const s = Sm.getSettings();
    const h = $("#clientHaptics"); if (h) h.checked = s.haptics !== false;
    const a = $("#clientAutoplay"); if (a) a.checked = s.autoplay !== false;
    const m = $("#clientMiniPlayer"); if (m) m.checked = s.miniPlayer !== false;
  }

  function bindEvents() {
    const q = $("#serverQuality");
    if (q) q.addEventListener("change", async () => {
      try {
        await API.updateServerSettings({ default_quality: q.value });
        Sm.setSetting("quality", q.value);
        Sm.toast("Default quality saved", "success");
      } catch (e) { Sm.toast(e.message, "error"); }
    });

    const c = $("#serverConcurrency");
    if (c) c.addEventListener("change", async () => {
      try {
        await API.updateServerSettings({ max_downloads: parseInt(c.value, 10) });
        Sm.setSetting("concurrency", c.value);
        Sm.toast("Concurrency updated", "success");
      } catch (e) { Sm.toast(e.message, "error"); }
    });

    const updateBtn = $("#updateYtdlpBtn");
    if (updateBtn) updateBtn.addEventListener("click", async () => {
      updateBtn.disabled = true;
      const span = updateBtn.querySelector("span");
      const old = span ? span.textContent : "";
      if (span) span.textContent = "Updating...";
      try {
        const res = await API.updateYtdlp();
        Sm.toast(res.message || "yt-dlp updated", "success");
        await loadSystemInfo();
      } catch (e) {
        Sm.toast(e.message || "Update failed", "error");
      } finally {
        updateBtn.disabled = false;
        if (span) span.textContent = old;
      }
    });

    const clearBtn = $("#clearHistoryBtn");
    if (clearBtn) clearBtn.addEventListener("click", async () => {
      if (!confirm("Clear completed/failed/cancelled download history?")) return;
      try {
        const res = await API.clearHistory();
        Sm.toast(res.message || "History cleared", "success");
      } catch (e) { Sm.toast(e.message || "Failed", "error"); }
    });

    const h = $("#clientHaptics");
    if (h) h.addEventListener("change", () => { Sm.setSetting("haptics", h.checked); if (h.checked) Sm.vibrate(15); });
    const a = $("#clientAutoplay");
    if (a) a.addEventListener("change", () => Sm.setSetting("autoplay", a.checked));
    const m = $("#clientMiniPlayer");
    if (m) m.addEventListener("change", () => Sm.setSetting("miniPlayer", m.checked));
  }

  function init() {
    bindEvents();
    syncClientControls();
    loadSystemInfo();
    loadServerSettings();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
