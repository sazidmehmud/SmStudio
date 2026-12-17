/* ==========================================================================
   SmStudio v2.0 — app.js
   Main application logic with SmNav integration, drawer, re-download,
   thumbnails, and all v1 features preserved.
   ========================================================================== */
// SmStudio app.js v2.0.7
(function () {
  "use strict";

  if (!window.Sm) { console.error("SmStudio: common.js not loaded"); return; }
  if (!window.API) { console.error("SmStudio: api.js not loaded"); return; }

  const $ = (id) => document.getElementById(id);
  const $$ = Sm.$$;
  const esc = Sm.esc;
  const icon = Sm.icon;
  const fmtBytes = Sm.formatBytes;
  const fmtSpeed = Sm.formatSpeed;
  const fmtEta = Sm.formatEta;
  const fmtDur = Sm.formatDuration;
  const fmtDate = Sm.formatDate;
  console.log("[SmStudio] app.js ready — $, API, SmNav loaded");
  const toast = Sm.toast;
  const vibrate = Sm.vibrate;

  const state = {
    media: null,
    filter: "all",
    downloadFilter: "all",
    tasks: [],
    files: [],
    fileSearch: "",
    renamingFile: null,
    analyzing: false,
    sse: null,
    redownloadFile: null,
    redownloadUrl: null,
  };

  let urlMsgTimer = null;
  let drawerOpen = false;

  // ---------- Inline URL message ----------
  function showUrlMessage(message, type) {
    const el = $("urlMessage");
    if (!el) return;
    clearTimeout(urlMsgTimer);
    el.textContent = message;
    el.className = "inline-message " + (type || "info");
    el.classList.remove("hidden");
    if (type === "error") vibrate([8, 28, 8]);
    urlMsgTimer = setTimeout(() => clearUrlMessage(), type === "success" ? 3500 : 5000);
  }
  function clearUrlMessage() {
    const el = $("urlMessage");
    if (!el) return;
    clearTimeout(urlMsgTimer);
    el.classList.add("hidden");
    el.textContent = "";
    el.className = "inline-message hidden";
  }

  let confirmState = null;

  function openConfirmModal(opts) {
    const modal = $("confirmModal");
    if (!modal) return;
    confirmState = opts || {};
    const titleEl = $("confirmTitle");
    const msgEl = $("confirmMessage");
    const fileEl = $("confirmFileName");
    const okBtn = $("confirmOkBtn");
    const okText = $("confirmOkText");
    if (titleEl) titleEl.textContent = confirmState.title || "Confirm";
    if (msgEl) msgEl.textContent = confirmState.message || "Are you sure?";
    if (fileEl) {
      if (confirmState.fileName) {
        fileEl.textContent = confirmState.fileName;
        fileEl.classList.remove("hidden");
      } else {
        fileEl.textContent = "";
        fileEl.classList.add("hidden");
      }
    }
    if (okText) okText.textContent = confirmState.confirmText || "Delete";
    if (okBtn) {
      okBtn.classList.remove("btn-primary", "btn-danger");
      okBtn.classList.add(confirmState.danger === false ? "btn-primary" : "btn-danger");
    }
    modal.classList.remove("hidden");
    if (window.SmNav) SmNav.openModal("confirmModal", closeConfirmSilent);
  }

  function closeConfirmSilent() {
    confirmState = null;
    const modal = $("confirmModal");
    if (modal) modal.classList.add("hidden");
  }

  function closeConfirm() {
    if (window.SmNav) SmNav.closeModalExplicit("confirmModal", closeConfirmSilent);
    else closeConfirmSilent();
  }

  async function acceptConfirm() {
    const st = confirmState;
    closeConfirm();
    if (st && typeof st.onConfirm === "function") {
      try { await st.onConfirm(); } catch (e) { toast(e.message || "Action failed", "error"); }
    }
  }

  // ---------- Tabs ----------
  function applyTab(tabName) {
    if (!tabName) return;
    $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    $$(".nav-item").forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === tabName));
    vibrate(6);
    if (tabName === "downloads") loadDownloads();
    if (tabName === "files") loadFiles();
  }

  // ---------- Drawer ----------
  function openDrawer() {
    if (drawerOpen) return;
    const drawer = $("drawer");
    if (!drawer) return;
    drawerOpen = true;
    drawer.classList.add("open");
    document.body.style.overflow = "hidden";
    if (window.SmNav) window.SmNav.openDrawer(closeDrawerVisual);
  }
  function closeDrawerVisual() {
    drawerOpen = false;
    const drawer = $("drawer");
    if (drawer) drawer.classList.remove("open");
    document.body.style.overflow = "";
  }
  function closeDrawer() {
    if (!drawerOpen) return;
    if (window.SmNav) window.SmNav.closeDrawerExplicit(closeDrawerVisual);
    else closeDrawerVisual();
  }
  function navigatePage(url) {
    if (!url) return;
    vibrate(6);
    if (drawerOpen) {
      closeDrawer();
      setTimeout(() => { location.href = url; }, 220);
    } else {
      location.href = url;
    }
  }

  // ---------- Health ----------
  async function checkHealth() {
    try {
      const res = await API.health();
      Sm.updateNetworkUI(true);
      const chip = document.querySelector(".version-chip");
      if (chip && res && res.version) chip.textContent = "v" + res.version;
    } catch (_) {
      Sm.updateNetworkUI(false);
    }
  }

  // ---------- Quality preference ----------
  function preferredOptionId(options) {
    const q = (Sm.getSettings().quality) || "best";
    if (q === "best") {
      const best = options.find((o) => o.id === "video_best") ||
        options.find((o) => /best video/i.test(o.label || ""));
      return best ? best.id : null;
    }
    if (q === "audio") {
      const mp3 = options.find((o) => o.id === "audio_mp3_192") ||
        options.find((o) => o.kind === "audio" && o.ext === "mp3");
      if (mp3) return mp3.id;
      const anyAudio = options.find((o) => o.kind === "audio");
      return anyAudio ? anyAudio.id : null;
    }
    const h = parseInt(q, 10);
    if (!isNaN(h)) {
      const match = options.find((o) => Number(o.height) === h);
      return match ? match.id : null;
    }
    return null;
  }

  // ---------- Analyze ----------
  function renderMediaInfo(media) {
    state.media = media;
    const section = $("analyzeSection");
    if (section) section.classList.remove("hidden");

    const thumb = $("mediaThumb");
    if (thumb) {
      if (media.thumbnail) {
        thumb.src = media.thumbnail;
        thumb.onerror = () => thumb.removeAttribute("src");
      } else {
        thumb.removeAttribute("src");
      }
    }
    const platform = $("mediaPlatform");
    if (platform) platform.textContent = media.platform || "Media";
    const title = $("mediaTitle");
    if (title) title.textContent = media.title || "Untitled";
    const uploader = $("mediaUploader");
    if (uploader) uploader.textContent = media.uploader ? `Uploader: ${media.uploader}` : "";
    const duration = $("mediaDuration");
    if (duration) duration.textContent = media.duration ? `Duration: ${fmtDur(media.duration)}` : "";

    renderQualityOptions();
  }

  function renderQualityOptions() {
    const list = $("qualityList");
    if (!list) return;
    list.innerHTML = "";
    if (!state.media || !Array.isArray(state.media.options)) return;

    const allOpts = state.media.options;
    const filtered = allOpts.filter((o) => state.filter === "all" || o.kind === state.filter);
    if (!filtered.length) {
      list.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><p>এই ফিল্টারে কোনো অপশন নেই।</p></div>`;
      return;
    }

    const prefId = preferredOptionId(allOpts);
    let ordered = filtered;
    if (prefId) {
      const pref = filtered.find((o) => o.id === prefId);
      if (pref) ordered = [pref].concat(filtered.filter((o) => o.id !== prefId));
    }

    ordered.forEach((opt) => {
      const card = document.createElement("div");
      card.className = "quality-card" + (opt.id === prefId ? " preferred" : "");
      const sizeText = opt.filesize ? `~ ${fmtBytes(opt.filesize)}` : "";
      const noteBase = opt.note || "";
      const note = opt.id === prefId ? `★ Default${noteBase ? " • " + noteBase : ""}` : noteBase;
      card.innerHTML = `
        <div class="q-top">
          <span class="q-badge ${esc(opt.kind)}">${esc(opt.kind)}</span>
          <span class="q-size">${esc(sizeText)}</span>
        </div>
        <div class="q-title">${esc(opt.label)}</div>
        <div class="q-note">${esc(note)}</div>
      `;
      card.addEventListener("click", () => { vibrate(10); startDownloadWithOption(opt); });
      list.appendChild(card);
    });
  }

  async function handleAnalyze() {
    const input = $("urlInput");
    const url = input ? input.value.trim() : "";
    if (!url) {
      showUrlMessage("আগে একটি লিংক দিন", "error");
      if (input) input.focus();
      return;
    }
    let parsed = null;
    try { parsed = new URL(url); } catch (_) { parsed = null; }
    if (!parsed || !/^https?:$/.test(parsed.protocol)) {
      showUrlMessage("সঠিক http/https লিংক দিন (যেমন: https://youtu.be/...)", "error");
      if (input) input.focus();
      return;
    }
    if (state.analyzing) return;
    state.analyzing = true;
    clearUrlMessage();
    vibrate(10);

    const btn = $("analyzeBtn");
    const labelSpan = btn ? btn.querySelector("span") : null;
    const oldText = labelSpan ? labelSpan.textContent : null;
    if (btn) btn.disabled = true;
    if (labelSpan) labelSpan.textContent = "বিশ্লেষণ চলছে...";

    const skeleton = $("analyzeSkeleton");
    const section = $("analyzeSection");
    if (skeleton) skeleton.classList.remove("hidden");
    if (section) section.classList.add("hidden");

    try {
      const res = await API.analyzeUrl(url);
      if (!res || !res.media) throw new Error("মিডিয়া তথ্য পাওয়া যায়নি");
      renderMediaInfo(res.media);
      if (skeleton) skeleton.classList.add("hidden");
      showUrlMessage("লিংক বিশ্লেষণ সফল — নিচ থেকে কোয়ালিটি সিলেক্ট করুন", "success");
    } catch (err) {
      if (skeleton) skeleton.classList.add("hidden");
      if (section) section.classList.add("hidden");
      showUrlMessage(err.message || "লিংক বিশ্লেষণ ব্যর্থ", "error");
    } finally {
      state.analyzing = false;
      if (btn) btn.disabled = false;
      if (labelSpan && oldText) labelSpan.textContent = oldText;
    }
  }

  async function startDownloadWithOption(option) {
    if (!state.media) return;
    try {
      await API.startDownload({ url: state.media.url, title: state.media.title, option: option });
      toast("ডাউনলোড কিউতে যোগ হয়েছে", "success");
      if (window.SmNav) SmNav.switchTab("downloads");
      else applyTab("downloads");
    } catch (err) {
      toast(err.message || "ডাউনলোড শুরু করা যায়নি", "error");
    }
  }

  // ---------- Re-download ----------
  function openRedownloadSheet(fileName, sourceUrl) {
    state.redownloadFile = fileName;
    state.redownloadUrl = sourceUrl;
    const modal = $("redownloadModal");
    if (!modal) return;
    const nameEl = $("redownloadFileName");
    if (nameEl) nameEl.textContent = fileName || "Media";
    const hint = $("redownloadHint");
    if (hint) hint.textContent = "Loading available formats...";
    const list = $("redownloadOptions");
    if (list) list.innerHTML = "";
    modal.classList.remove("hidden");
    if (window.SmNav) SmNav.openModal("redownloadModal", closeRedownloadSilent);
  }
  function closeRedownloadSilent() {
    state.redownloadFile = null;
    state.redownloadUrl = null;
    const modal = $("redownloadModal");
    if (modal) modal.classList.add("hidden");
  }
  function closeRedownload() {
    if (window.SmNav) SmNav.closeModalExplicit("redownloadModal", closeRedownloadSilent);
    else closeRedownloadSilent();
  }

  function renderRedownloadOptions(media) {
    const list = $("redownloadOptions");
    if (!list) return;
    const opts = (media.options || []);
    const hint = $("redownloadHint");
    if (!opts.length) {
      list.innerHTML = `<div class="empty-state" style="grid-column:1/-1"><p>No formats available.</p></div>`;
      return;
    }
    if (hint) hint.textContent = "Choose a format to download again:";
    list.innerHTML = "";
    opts.forEach((opt) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "redownload-opt";
      const sizeText = opt.filesize ? `~ ${fmtBytes(opt.filesize)}` : "";
      card.innerHTML = `
        <div class="q-top">
          <span class="q-badge ${esc(opt.kind)}">${esc(opt.kind)}</span>
          <span class="q-size">${esc(sizeText)}</span>
        </div>
        <div class="redownload-opt-title">${esc(opt.label)}</div>
        <div class="redownload-opt-sub">${esc(opt.note || "")}</div>
      `;
      card.addEventListener("click", async () => {
        vibrate(10);
        const url = state.redownloadUrl;
        const title = media.title || "Media";
        try {
          await API.startDownload({ url: url, title: title, option: opt });
          toast("Added to download queue", "success");
          closeRedownload();
          setTimeout(() => {
            if (window.SmNav) SmNav.switchTab("downloads");
            else applyTab("downloads");
          }, 300);
        } catch (err) {
          toast(err.message || "Download failed", "error");
        }
      });
      list.appendChild(card);
    });
  }

  async function openRedownloadFor(url, title) {
    if (!url) { toast("Source URL unavailable", "warn"); return; }
    openRedownloadSheet(title || "Media", url);
    try {
      const res = await API.analyzeUrl(url);
      if (!res || !res.media) throw new Error("No media info");
      renderRedownloadOptions(res.media);
    } catch (err) {
      toast(err.message || "Could not load formats", "error");
      setTimeout(() => closeRedownload(), 500);
    }
  }

  async function handleRedownloadClick(fileName) {
    vibrate(8);
    try {
      const meta = await API.getFileMeta(fileName);
      if (!meta || !meta.source_url) {
        toast("Source link unavailable for this file", "warn");
        return;
      }
      await openRedownloadFor(meta.source_url, fileName);
    } catch (err) {
      toast(err.message || "Failed to get file info", "error");
    }
  }

  // ---------- Downloads ----------
  function statusClass(status) { return "status-" + (status || "queued"); }

  function updateHeaderSpeed(tasks) {
    const totalSpeed = (tasks || []).reduce((acc, t) => {
      if (t.status === "downloading" && typeof t.speed === "number") return acc + t.speed;
      return acc;
    }, 0);
    const pill = $("headerSpeed");
    const txt = $("headerSpeedText");
    if (!pill || !txt) return;
    if (totalSpeed > 0) {
      pill.classList.remove("hidden");
      txt.textContent = fmtSpeed(totalSpeed);
    } else {
      pill.classList.add("hidden");
    }
  }

  function emptyDownloadsHtml() {
    const msg = state.downloadFilter === "all"
      ? `<p>এখনো কোনো ডাউনলোড নেই।</p><p class="muted">Downloader ট্যাব থেকে লিংক পেস্ট করে শুরু করুন।</p>`
      : `<p>এই ফিল্টারে কোনো ডাউনলোড নেই।</p><p class="muted">অন্য ফিল্টার বেছে দেখুন।</p>`;
    return `<div class="empty-state"><div class="empty-icon">${icon("download", "icon-lg")}</div>${msg}</div>`;
  }

  function renderDownloads(tasks) {
    state.tasks = tasks || [];
    updateHeaderSpeed(state.tasks);
    const list = $("downloadsList");
    if (!list) return;

    const activeCount = state.tasks.filter((t) => ["queued", "downloading", "processing"].includes(t.status)).length;
    const badge = $("activeBadge");
    if (badge) {
      if (activeCount > 0) { badge.textContent = String(activeCount); badge.classList.remove("hidden"); }
      else badge.classList.add("hidden");
    }

    const filtered = state.tasks.filter((t) => {
      if (state.downloadFilter === "active") return ["queued", "downloading", "processing"].includes(t.status);
      if (state.downloadFilter === "completed") return t.status === "completed";
      if (state.downloadFilter === "failed") return ["error", "cancelled"].includes(t.status);
      return true;
    });

    if (!filtered.length) { list.innerHTML = emptyDownloadsHtml(); return; }
    list.innerHTML = "";

    filtered.forEach((task) => {
      const card = document.createElement("div");
      card.className = "task-card";
      const progress = Math.max(0, Math.min(100, Number(task.progress) || 0));
      const fillClass = task.status === "error" ? "progress-fill error"
        : task.status === "cancelled" ? "progress-fill cancelled" : "progress-fill";

      const metaParts = [];
      if (task.downloaded_bytes || task.total_bytes) {
        metaParts.push(`${fmtBytes(task.downloaded_bytes || 0)} / ${task.total_bytes ? fmtBytes(task.total_bytes) : "?"}`);
      }
      if (task.speed) metaParts.push(`Speed: ${fmtSpeed(task.speed)}`);
      if (task.eta != null && task.status === "downloading") metaParts.push(`ETA: ${fmtEta(task.eta)}`);

      let actionsHtml = "";
      if (["queued", "downloading", "processing"].includes(task.status)) {
        actionsHtml += `<button class="btn btn-sm btn-danger" data-action="cancel" data-id="${esc(task.id)}">${icon("x", "icon-xs")}<span>Cancel</span></button>`;
      }
      if (["error", "cancelled"].includes(task.status)) {
        actionsHtml += `<button class="btn btn-sm" data-action="retry" data-id="${esc(task.id)}">${icon("refresh", "icon-xs")}<span>Retry</span></button>`;
      }
      if (task.status === "completed" && task.filename) {
        actionsHtml += `<button class="btn btn-sm btn-primary" data-action="open-file" data-name="${esc(task.filename)}">${icon("play", "icon-xs")}<span>Play</span></button>`;
        actionsHtml += `<a class="btn btn-sm" href="${API.downloadUrl(task.filename)}" download>${icon("download", "icon-xs")}<span>Save</span></a>`;
        if (task.url) {
          actionsHtml += `<button class="btn btn-sm" data-action="redownload" data-url="${esc(task.url)}" data-title="${esc(task.title || task.filename)}">${icon("refresh", "icon-xs")}<span>Re-download</span></button>`;
        }
      }
      if (["completed", "error", "cancelled"].includes(task.status)) {
        actionsHtml += `<button class="btn btn-sm btn-ghost" data-action="delete-history" data-id="${esc(task.id)}" data-title="${esc(task.title || task.filename || "Task")}" title="Clear from list">${icon("trash", "icon-xs")}<span>Clear</span></button>`;
      }

      card.innerHTML = `
        <div class="task-head">
          <div>
            <div class="task-title">${esc(task.title || "Untitled")}</div>
            <div class="task-kind">${esc(task.kind || "file")} • ${esc(task.ext || "")}</div>
          </div>
          <span class="task-status-badge ${statusClass(task.status)}">${esc(task.status)}</span>
        </div>
        <div class="progress-track"><div class="${fillClass}" style="width:${progress.toFixed(1)}%"></div></div>
        <div class="task-meta-row">
          <span>${esc(metaParts.join(" • "))}</span>
          <span>${progress.toFixed(1)}%</span>
        </div>
        ${task.error ? `<div class="task-error">${esc(task.error)}</div>` : ""}
        <div class="task-actions">${actionsHtml}</div>
      `;

      card.querySelectorAll("[data-action]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const action = btn.dataset.action;
          const id = btn.dataset.id;
          const name = btn.dataset.name;
          vibrate(8);
          if (action === "cancel") {
            try { await API.cancelDownload(id); toast("ক্যান্সেল রিকোয়েস্ট পাঠানো হয়েছে", "warn"); }
            catch (e) { toast(e.message, "error"); }
          } else if (action === "retry") {
            try { await API.retryDownload(id); toast("আবার কিউতে যোগ হয়েছে", "success"); }
            catch (e) { toast(e.message, "error"); }
          } else if (action === "open-file" && name) {
            const file = state.files.find((f) => f.name === name) || { name: name, kind: guessKind(name), size: 0, mtime: 0 };
            if (window.Player) window.Player.open(file);
          } else if (action === "redownload") {
            const url = btn.dataset.url;
            const title = btn.dataset.title;
            await openRedownloadFor(url, title);
          } else if (action === "delete-history") {
            const title = btn.dataset.title || "Task";
            openConfirmModal({
              title: "ডাউনলোড লিস্ট থেকে মুছবেন?",
              message: "শুধু ডাউনলোড হিস্ট্রি/লিস্ট থেকে মুছে যাবে। ফোনের স্টোরেজের আসল ফাইলটি (/sdcard/SmStudio) থাকবে।",
              fileName: title,
              confirmText: "Clear from List",
              danger: true,
              onConfirm: async () => {
                await API.deleteDownloadTask(id);
                toast("ডাউনলোড লিস্ট থেকে মুছে ফেলা হয়েছে", "success");
                await loadDownloads();
              },
            });
          }
        });
      });
      list.appendChild(card);
    });
  }

  function guessKind(name) {
    const low = (name || "").toLowerCase();
    if (/\.(mp4|mkv|webm|mov|avi|m4v|3gp|ts)$/.test(low)) return "video";
    if (/\.(mp3|m4a|wav|opus|ogg|flac|aac)$/.test(low)) return "audio";
    if (/\.(jpg|jpeg|png|webp|gif|bmp)$/.test(low)) return "image";
    return "other";
  }

  async function loadDownloads() {
    try {
      const res = await API.getDownloads();
      renderDownloads(res.tasks || []);
      Sm.updateNetworkUI(true);
    } catch (err) {
      Sm.updateNetworkUI(false);
      toast(err.message || "ডাউনলোড লিস্ট আনা যায়নি", "error");
    }
  }

  // ---------- Files ----------
  function kindIconName(kind) {
    if (kind === "video") return "film";
    if (kind === "audio") return "music";
    if (kind === "image") return "image";
    return "file";
  }

  function applyFileView() {
    const list = $("filesList");
    if (!list) return;
    const isGrid = Sm.getSettings().fileView === "grid";
    list.classList.toggle("view-grid", isGrid);
    list.classList.toggle("view-list", !isGrid);
    const iconUse = document.querySelector("#fileViewIcon use");
    if (iconUse) iconUse.setAttribute("href", `/icons/ui-sprite.svg#i-${isGrid ? "list" : "grid"}`);
  }

  async function shareFile(file) {
    const url = window.location.origin + API.downloadUrl(file.name);
    try {
      if (navigator.share) {
        if (file.size && file.size <= 20 * 1024 * 1024) {
          try {
            const resp = await fetch(API.streamUrl(file.name));
            const blob = await resp.blob();
            const f = new File([blob], file.name, { type: blob.type || "application/octet-stream" });
            if (navigator.canShare && navigator.canShare({ files: [f] })) {
              await navigator.share({ files: [f], title: file.name });
              return;
            }
          } catch (_) {}
        }
        await navigator.share({ title: file.name, text: file.name, url: url });
        return;
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
    toast("Share is not supported on this device", "warn");
  }

  function renderFiles() {
    const list = $("filesList");
    if (!list) return;
    const q = state.fileSearch.trim().toLowerCase();
    const files = state.files.filter((f) => !q || f.name.toLowerCase().includes(q));

    if (!files.length) {
      list.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">${icon("folder", "icon-lg")}</div>
          <p>${q ? "সার্চের সাথে মিলে এমন ফাইল নেই।" : "কোনো ফাইল নেই।"}</p>
        </div>`;
      return;
    }

    list.innerHTML = "";
    files.forEach((file) => {
      const card = document.createElement("div");
      card.className = "file-card";
      card.dataset.kind = file.kind || "other";
      const hasThumb = !!(file.thumbnail && (file.kind === "video" || file.kind === "audio"));
      const iconHtml = `${icon(kindIconName(file.kind))}${
        hasThumb
          ? `<img src="${esc(file.thumbnail)}" alt="" loading="lazy" onerror="this.remove();this.parentNode.classList.remove('has-thumb');">`
          : ""
      }`;
      const canRedownload = (file.kind === "video" || file.kind === "audio");

      card.innerHTML = `
        <div class="file-top">
          <div style="display:flex;gap:10px;align-items:flex-start;min-width:0">
            <div class="file-kind-icon${hasThumb ? " has-thumb" : ""}">${iconHtml}</div>
            <div style="min-width:0">
              <div class="file-name">${esc(file.name)}</div>
              <div class="file-meta">${fmtBytes(file.size)} • ${fmtDate(file.mtime)}</div>
            </div>
          </div>
        </div>
        <div class="file-actions">
          <button class="btn btn-sm btn-primary" data-action="play">${icon("play", "icon-xs")}<span>Play</span></button>
          <a class="btn btn-sm" href="${API.downloadUrl(file.name)}" download>${icon("download", "icon-xs")}<span>Download</span></a>
          <button class="btn btn-sm" data-action="share">${icon("share", "icon-xs")}<span>Share</span></button>
          ${canRedownload ? `<button class="btn btn-sm" data-action="redownload">${icon("refresh", "icon-xs")}<span>Re-download</span></button>` : ""}
          <button class="btn btn-sm" data-action="rename">${icon("edit", "icon-xs")}<span>Rename</span></button>
          <button class="btn btn-sm btn-danger" data-action="delete">${icon("trash", "icon-xs")}<span>Delete</span></button>
        </div>
      `;

      card.querySelector('[data-action="play"]').addEventListener("click", () => {
        vibrate(10);
        if (window.Player) window.Player.open(file);
      });
      card.querySelector('[data-action="share"]').addEventListener("click", () => {
        vibrate(10); shareFile(file);
      });
      const reBtn = card.querySelector('[data-action="redownload"]');
      if (reBtn) reBtn.addEventListener("click", () => handleRedownloadClick(file.name));
      card.querySelector('[data-action="rename"]').addEventListener("click", () => {
        vibrate(8); openRenameModal(file.name);
      });
      card.querySelector('[data-action="delete"]').addEventListener("click", () => {
        vibrate(10);
        openConfirmModal({
          title: "ফাইল ডিলিট করবেন?",
          message: "এই ফাইলটি আপনার ফোনের স্টোরেজ (/sdcard/SmStudio) থেকে স্থায়ীভাবে মুছে যাবে।",
          fileName: file.name,
          confirmText: "Delete from Storage",
          danger: true,
          onConfirm: async () => {
            await API.deleteFile(file.name);
            toast("ফাইল ফোনের স্টোরেজ থেকে ডিলিট হয়েছে", "success");
            loadFiles();
          },
        });
      });

      list.appendChild(card);
    });

    applyFileView();
  }

  async function loadFiles() {
    try {
      const [filesRes, storageRes] = await Promise.all([API.getFiles(), API.getStorage()]);
      state.files = filesRes.files || [];
      renderFiles();

      const dir = $("storageDir");
      if (dir) dir.textContent = storageRes.directory || "—";
      const count = $("storageCount");
      if (count) count.textContent = String(storageRes.file_count ?? state.files.length);
      const used = $("storageUsed");
      if (used) used.textContent = storageRes.total_human || fmtBytes(storageRes.total_bytes);
      const free = $("storageFree");
      if (free) free.textContent = storageRes.free_human || (storageRes.free_bytes != null ? fmtBytes(storageRes.free_bytes) : "—");
      const bar = $("storageBarFill");
      if (bar) {
        const pct = Number(storageRes.disk_percent);
        bar.style.width = `${isFinite(pct) ? Math.max(0, Math.min(100, pct)) : 0}%`;
      }
      Sm.updateNetworkUI(true);
    } catch (err) {
      Sm.updateNetworkUI(false);
      toast(err.message || "ফাইল লিস্ট আনা যায়নি", "error");
    }
  }

  // ---------- Rename ----------
  function openRenameModal(name) {
    state.renamingFile = name;
    const input = $("renameInput");
    const modal = $("renameModal");
    if (input) input.value = name;
    if (modal) {
      modal.classList.remove("hidden");
      if (window.SmNav) SmNav.openModal("renameModal", closeRenameSilent);
    }
    setTimeout(() => { if (input) input.focus(); }, 50);
  }
  function closeRenameSilent() {
    state.renamingFile = null;
    const modal = $("renameModal");
    if (modal) modal.classList.add("hidden");
  }
  function closeRenameModal() {
    if (window.SmNav) SmNav.closeModalExplicit("renameModal", closeRenameSilent);
    else closeRenameSilent();
  }
  async function saveRename() {
    if (!state.renamingFile) return;
    const input = $("renameInput");
    const newName = input ? input.value.trim() : "";
    if (!newName) { toast("নতুন নাম দিন", "warn"); return; }
    try {
      await API.renameFile(state.renamingFile, newName);
      toast("রিনেম সফল", "success");
      closeRenameModal();
      loadFiles();
    } catch (e) {
      toast(e.message || "রিনেম ব্যর্থ", "error");
    }
  }

  // ---------- Bind events ----------
  function bindEvents() {
    // Bottom nav
    $$(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (window.SmNav) SmNav.switchTab(btn.dataset.tab);
        else applyTab(btn.dataset.tab);
      });
    });

    // Header menu
    const menuBtn = $("menuBtn");
    if (menuBtn) menuBtn.addEventListener("click", openDrawer);

    // Drawer
    const drawer = $("drawer");
    if (drawer) {
      drawer.querySelectorAll("[data-drawer-tab]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const tab = btn.dataset.drawerTab;
          vibrate(6);
          if (window.SmNav && SmNav.switchTabFromOverlay) {
            SmNav.switchTabFromOverlay(tab);
          } else {
            closeDrawerVisual();
            applyTab(tab);
          }
        });
      });
      drawer.querySelectorAll("[data-close-drawer]").forEach((el) => {
        el.addEventListener("click", closeDrawer);
      });
    }

    // Generic page nav (header settings link, drawer page links)
    $$("[data-nav-page]").forEach((el) => {
      el.addEventListener("click", (e) => {
        e.preventDefault();
        const url = el.getAttribute("href");
        navigatePage(url);
      });
    });

    // Drawer install & clear
    const drawerInstall = $("drawerInstall");
    if (drawerInstall) drawerInstall.addEventListener("click", () => {
      closeDrawer();
      setTimeout(() => Sm.promptInstall(), 250);
    });
    const drawerClear = $("drawerClearHistory");
    if (drawerClear) drawerClear.addEventListener("click", () => {
      closeDrawer();
      setTimeout(() => {
        openConfirmModal({
          title: "Clear Download History?",
          message: "শুধু সম্পন্ন/ব্যর্থ/বাতিল হওয়া ডাউনলোড লিস্ট থেকে মুছে যাবে। ফোনের স্টোরেজের ফাইলগুলো থাকবে।",
          confirmText: "Clear History",
          danger: true,
          onConfirm: async () => {
            const res = await API.clearHistory();
            toast(res.message || "History cleared", "success");
            await loadDownloads();
          },
        });
      }, 250);
    });

    // Header install button
    const installBtn = $("installBtn");
    if (installBtn) installBtn.addEventListener("click", () => Sm.promptInstall());

    // Quality filters
    $$(".filter-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        $$(".filter-chip").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.filter = btn.dataset.kind || "all";
        vibrate(6);
        renderQualityOptions();
      });
    });

    // Analyze
    const analyzeBtn = $("analyzeBtn");
    if (analyzeBtn) analyzeBtn.addEventListener("click", handleAnalyze);
    const urlInput = $("urlInput");
    if (urlInput) {
      urlInput.addEventListener("keydown", (e) => { if (e.key === "Enter") handleAnalyze(); });
      urlInput.addEventListener("input", clearUrlMessage);
    }
    const pasteBtn = $("pasteBtn");
    if (pasteBtn) pasteBtn.addEventListener("click", async () => {
      try {
        const text = await navigator.clipboard.readText();
        if (text && urlInput) { urlInput.value = text.trim(); toast("ক্লিপবোর্ড থেকে লিংক পেস্ট হয়েছে", "success"); }
        else toast("ক্লিপবোর্ড খালি", "warn");
      } catch (_) { toast("ক্লিপবোর্ড অ্যাক্সেস করা যায়নি—ম্যানুয়ালি পেস্ট করুন", "warn"); }
    });
    const clearBtn = $("clearUrlBtn");
    if (clearBtn) clearBtn.addEventListener("click", () => {
      if (urlInput) urlInput.value = "";
      clearUrlMessage();
      const section = $("analyzeSection"); if (section) section.classList.add("hidden");
      const skeleton = $("analyzeSkeleton"); if (skeleton) skeleton.classList.add("hidden");
      state.media = null;
    });

    // Downloads refresh + filter
    const refreshDl = $("refreshDownloadsBtn");
    if (refreshDl) refreshDl.addEventListener("click", loadDownloads);
    $$("#downloadFilterBar .segment-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        $$("#downloadFilterBar .segment-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.downloadFilter = btn.dataset.filter || "all";
        vibrate(6);
        renderDownloads(state.tasks);
      });
    });

    // Files refresh + search + view toggle
    const refreshFiles = $("refreshFilesBtn");
    if (refreshFiles) refreshFiles.addEventListener("click", loadFiles);
    const fileSearch = $("fileSearch");
    if (fileSearch) fileSearch.addEventListener("input", (e) => { state.fileSearch = e.target.value || ""; renderFiles(); });
    const fileViewToggle = $("fileViewToggle");
    if (fileViewToggle) fileViewToggle.addEventListener("click", () => {
      const cur = Sm.getSettings().fileView;
      Sm.setSetting("fileView", cur === "grid" ? "list" : "grid");
      applyFileView();
      vibrate(6);
    });

    // Rename modal
    const renameCancel = $("renameCancelBtn");
    if (renameCancel) renameCancel.addEventListener("click", closeRenameModal);
    const renameSave = $("renameSaveBtn");
    if (renameSave) renameSave.addEventListener("click", saveRename);
    const renameInput = $("renameInput");
    if (renameInput) renameInput.addEventListener("keydown", (e) => { if (e.key === "Enter") saveRename(); });
    const renameModal = $("renameModal");
    if (renameModal) renameModal.querySelectorAll("[data-close='renameModal']").forEach((el) => el.addEventListener("click", closeRenameModal));

    // Re-download modal close
    const redownloadModal = $("redownloadModal");
    if (redownloadModal) redownloadModal.querySelectorAll("[data-close='redownloadModal']").forEach((el) => el.addEventListener("click", closeRedownload));

    // Confirm modal
    const confirmCancel = $("confirmCancelBtn");
    if (confirmCancel) confirmCancel.addEventListener("click", closeConfirm);
    const confirmOk = $("confirmOkBtn");
    if (confirmOk) confirmOk.addEventListener("click", acceptConfirm);
    const confirmModal = $("confirmModal");
    if (confirmModal) confirmModal.querySelectorAll("[data-close='confirmModal']").forEach((el) => el.addEventListener("click", closeConfirm));

    // Online/offline
    window.addEventListener("online", () => { Sm.updateNetworkUI(true); loadDownloads(); loadFiles(); });
    window.addEventListener("offline", () => Sm.updateNetworkUI(false));
  }

  // ---------- Init ----------
  async function init() {
    bindEvents();

    let initialTab = "downloader";
    if (window.SmNav) {
      SmNav.registerTabHandler((tabName) => applyTab(tabName));
      if (SmNav.getCurrentTab) {
        initialTab = SmNav.getCurrentTab() || "downloader";
      }
    }

    // Apply the visual tab state to match the initial URL (?tab=...)
    if (initialTab && initialTab !== "downloader") {
      applyTab(initialTab);
    }

    await checkHealth();
    await loadDownloads();
    await loadFiles();

    state.sse = API.connectDownloadStream(
      (tasks) => renderDownloads(tasks),
      (connected) => { if (connected) Sm.updateNetworkUI(true); }
    );

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }

    setInterval(checkHealth, 15000);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
// END_APP_JS
