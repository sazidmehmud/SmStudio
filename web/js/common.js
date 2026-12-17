/* ==========================================================================
   SmStudio v2.0 — common.js
   Global utilities (Sm namespace): formatters, toast, haptics, network,
   splash, install prompt, selection block, shared settings.
   ========================================================================== */
(function () {
  "use strict";

  const SETTINGS_KEY = "smstudio_settings_v1";
  const defaultSettings = {
    quality: "best",
    concurrency: "2",
    haptics: true,
    autoplay: true,
    miniPlayer: true,
    fileView: "list",
  };

  function loadSettings() {
    try {
      const raw = localStorage.getItem(SETTINGS_KEY);
      if (!raw) return Object.assign({}, defaultSettings);
      const parsed = JSON.parse(raw);
      return Object.assign(
        {},
        defaultSettings,
        parsed && typeof parsed === "object" ? parsed : {}
      );
    } catch (_) {
      return Object.assign({}, defaultSettings);
    }
  }

  function persistSettings(s) {
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(s));
    } catch (_) {}
  }

  const state = {
    settings: loadSettings(),
    online: navigator.onLine !== false,
    installPrompt: null,
  };

  window.SmSettings = state.settings;

  // ---------- DOM helpers ----------
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) =>
    Array.from((root || document).querySelectorAll(sel));

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function icon(name, extraClass) {
    return `<svg class="icon${
      extraClass ? " " + extraClass : ""
    }" aria-hidden="true"><use href="/icons/ui-sprite.svg#i-${name}"/></svg>`;
  }

  // ---------- Formatters ----------
  function formatBytes(n) {
    if (n == null || isNaN(n) || n < 0) return "—";
    n = Number(n);
    const units = ["B", "KB", "MB", "GB", "TB"];
    let i = 0;
    while (n >= 1024 && i < units.length - 1) {
      n /= 1024;
      i++;
    }
    return i === 0
      ? `${Math.round(n)} ${units[i]}`
      : `${n.toFixed(2)} ${units[i]}`;
  }

  function formatSpeed(bps) {
    if (!bps || bps <= 0) return "—";
    return formatBytes(bps) + "/s";
  }

  function formatEta(sec) {
    if (sec == null || sec < 0) return "—";
    sec = Math.floor(sec);
    if (sec < 60) return `${sec}s`;
    const m = Math.floor(sec / 60),
      s = sec % 60;
    if (m < 60) return `${m}m ${s}s`;
    const h = Math.floor(m / 60),
      mm = m % 60;
    return `${h}h ${mm}m`;
  }

  function formatDuration(sec) {
    if (sec == null || isNaN(sec)) return "—";
    sec = Math.floor(sec);
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    const pad = (x) => String(x).padStart(2, "0");
    return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
  }

  function formatDate(ts) {
    if (!ts) return "—";
    try {
      return new Date(ts * 1000).toLocaleString();
    } catch (_) {
      return "—";
    }
  }

  function debounce(fn, ms) {
    let t;
    return function () {
      const args = arguments;
      clearTimeout(t);
      t = setTimeout(() => fn.apply(this, args), ms);
    };
  }

  function getQuery(name) {
    try {
      return new URLSearchParams(location.search).get(name);
    } catch (_) {
      return null;
    }
  }

  // ---------- Toast ----------
  let toastContainerEl = null;

  function ensureToastContainer() {
    if (toastContainerEl && toastContainerEl.isConnected)
      return toastContainerEl;
    toastContainerEl = document.getElementById("toastContainer");
    if (!toastContainerEl) {
      toastContainerEl = document.createElement("div");
      toastContainerEl.id = "toastContainer";
      toastContainerEl.className = "toast-container";
      document.body.appendChild(toastContainerEl);
    }
    return toastContainerEl;
  }

  function toast(message, type, opts) {
    const container = ensureToastContainer();
    const text = String(message == null ? "" : message);
    if (
      Array.from(container.children).some((c) => c.textContent === text)
    )
      return;

    const el = document.createElement("div");
    el.className = "toast" + (type ? " " + type : "");
    el.textContent = text;
    container.appendChild(el);

    if (type === "error") vibrate([10, 40, 10]);
    else if (type === "success") vibrate(12);
    else if (type === "warn") vibrate([15]);

    const dur = (opts && opts.duration) || 2800;
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      el.style.transition = "all 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, dur);
  }

  // ---------- Haptics ----------
  function vibrate(pattern) {
    if (!state.settings.haptics) return;
    try {
      if (navigator.vibrate) navigator.vibrate(pattern);
    } catch (_) {}
  }

  // ---------- Network ----------
  function updateNetworkUI(online) {
    state.online = !!online;
    const dot = document.getElementById("connDot");
    const text = document.getElementById("connText");
    if (dot) dot.classList.toggle("offline", !online);
    if (text) text.textContent = online ? "Online" : "Offline";

    let banner = document.getElementById("networkBanner");
    if (!online) {
      if (!banner) {
        banner = document.createElement("div");
        banner.id = "networkBanner";
        banner.className = "network-banner";
        banner.innerHTML =
          icon("wifi-off", "icon-sm") +
          "<span>Offline — check your connection</span>";
        document.body.appendChild(banner);
      }
      requestAnimationFrame(() => banner.classList.add("show"));
    } else if (banner) {
      banner.classList.remove("show");
      setTimeout(() => {
        if (banner && banner.parentNode) banner.remove();
      }, 320);
    }
  }

  // ---------- Splash ----------
  function hideSplash() {
    const splash = document.getElementById("splashScreen");
    if (!splash) return;
    splash.classList.add("splash-hide");
    setTimeout(() => {
      if (splash && splash.parentNode) splash.remove();
    }, 460);
  }

  // ---------- Install prompt ----------
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    state.installPrompt = e;
    const btn = document.getElementById("installBtn");
    if (btn) btn.classList.remove("hidden");
    const drawerInstall = document.getElementById("drawerInstall");
    if (drawerInstall) drawerInstall.classList.remove("hidden");
  });

  window.addEventListener("appinstalled", () => {
    state.installPrompt = null;
    toast("SmStudio installed successfully", "success");
    const btn = document.getElementById("installBtn");
    if (btn) btn.classList.add("hidden");
    const drawerInstall = document.getElementById("drawerInstall");
    if (drawerInstall) drawerInstall.classList.add("hidden");
  });

  async function promptInstall() {
    const ev = state.installPrompt;
    if (!ev) {
      toast("Install prompt unavailable — use browser menu", "warn");
      return false;
    }
    try {
      ev.prompt();
      const choice = await ev.userChoice;
      const accepted = !!(choice && choice.outcome === "accepted");
      state.installPrompt = null;
      const btn = document.getElementById("installBtn");
      if (btn) btn.classList.add("hidden");
      if (accepted) toast("Installing SmStudio...", "success");
      return accepted;
    } catch (_) {
      return false;
    }
  }

  // ---------- Selection / context-menu protection ----------
  function isEditableTarget(target) {
    if (!target) return false;
    const tag = target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    if (target.isContentEditable) return true;
    if (target.closest && target.closest(".selectable")) return true;
    return false;
  }

  function blockSelection() {
    document.addEventListener(
      "contextmenu",
      (e) => {
        if (isEditableTarget(e.target)) return;
        e.preventDefault();
      },
      { passive: false }
    );

    document.addEventListener(
      "selectstart",
      (e) => {
        if (isEditableTarget(e.target)) return;
        e.preventDefault();
      },
      { passive: false }
    );

    document.addEventListener(
      "copy",
      (e) => {
        const sel = window.getSelection && window.getSelection();
        if (sel && sel.anchorNode) {
          let node = sel.anchorNode;
          while (node) {
            if (node.nodeType === 1) {
              if (isEditableTarget(node)) return;
              if (node.classList && node.classList.contains("selectable"))
                return;
            }
            node = node.parentNode;
          }
        }
        if (isEditableTarget(e.target)) return;
        e.preventDefault();
      },
      { passive: false }
    );
  }

  // ---------- Settings ----------
  function getSettings() {
    return state.settings;
  }

  function setSetting(key, value) {
    state.settings[key] = value;
    persistSettings(state.settings);
  }

  // ---------- Init ----------
  function init() {
    blockSelection();
    updateNetworkUI(navigator.onLine !== false);
    window.addEventListener("online", () => updateNetworkUI(true));
    window.addEventListener("offline", () => updateNetworkUI(false));

    if (document.readyState === "complete") {
      setTimeout(hideSplash, 250);
    } else {
      window.addEventListener("load", () => setTimeout(hideSplash, 350));
    }
  }

  window.Sm = {
    $,
    $$,
    esc,
    icon,
    formatBytes,
    formatSpeed,
    formatEta,
    formatDuration,
    formatDate,
    debounce,
    getQuery,
    toast,
    vibrate,
    getSettings,
    setSetting,
    promptInstall,
    hideSplash,
    updateNetworkUI,
    state,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
