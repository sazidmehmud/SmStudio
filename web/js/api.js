/* ==========================================================================
   SmStudio v2.0 — api.js
   ========================================================================== */
(function () {
  "use strict";

  async function request(path, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    if (opts.body && typeof opts.body !== "string") {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    const resp = await fetch(path, opts);
    let data = null;
    const text = await resp.text();
    if (text) {
      try { data = JSON.parse(text); } catch (_) { data = { detail: text }; }
    }
    if (!resp.ok) {
      const msg = (data && (data.detail || data.message)) || `HTTP ${resp.status}`;
      throw new Error(msg);
    }
    return data;
  }

  const API = {
    health: () => request("/api/health"),
    systemInfo: () => request("/api/system/info"),
    updateYtdlp: () => request("/api/system/update-ytdlp", { method: "POST" }),
    getServerSettings: () => request("/api/settings"),
    updateServerSettings: (payload) => request("/api/settings", { method: "POST", body: payload }),

    analyzeUrl: (url) => request("/api/analyze", { method: "POST", body: { url } }),
    startDownload: (payload) => request("/api/download", { method: "POST", body: payload }),
    getDownloads: () => request("/api/downloads"),
    clearHistory: () => request("/api/downloads", { method: "DELETE" }),
    deleteDownloadTask: (id) => request(`/api/downloads/${encodeURIComponent(id)}`, { method: "DELETE" }),
    cancelDownload: (id) => request(`/api/downloads/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
    retryDownload: (id) => request(`/api/downloads/${encodeURIComponent(id)}/retry`, { method: "POST" }),

    getFiles: () => request("/api/files"),
    getStorage: () => request("/api/storage"),
    getFileMeta: (name) => request(`/api/files/meta/${encodeURIComponent(name)}`),
    deleteFile: (name) => request(`/api/files/${encodeURIComponent(name)}`, { method: "DELETE" }),
    renameFile: (name, newName) => request(`/api/files/${encodeURIComponent(name)}/rename`, {
      method: "POST",
      body: { new_name: newName },
    }),

    streamUrl: (name) => `/api/files/stream/${encodeURIComponent(name)}`,
    downloadUrl: (name) => `/api/files/download/${encodeURIComponent(name)}`,
    thumbUrl: (name) => `/api/files/thumb/${encodeURIComponent(name)}`,

    connectDownloadStream(onTasks, onStatus) {
      let es = null;
      let closed = false;

      function connect() {
        if (closed) return;
        try {
          es = new EventSource("/api/downloads/stream");
        } catch (_) {
          if (onStatus) onStatus(false);
          return;
        }
        es.onopen = () => { if (onStatus) onStatus(true); };
        es.onmessage = (ev) => {
          try {
            const data = JSON.parse(ev.data);
            if (data && Array.isArray(data.tasks) && onTasks) onTasks(data.tasks);
            if (onStatus) onStatus(true);
          } catch (_) {}
        };
        es.onerror = () => {
          if (onStatus) onStatus(false);
          try { es.close(); } catch (_) {}
          if (!closed) setTimeout(connect, 2500);
        };
      }
      connect();
      return { close() { closed = true; try { if (es) es.close(); } catch (_) {} } };
    },
  };

  window.API = API;
})();
