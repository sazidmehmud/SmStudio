/* ==========================================================================
   SmStudio v2.0 — nav.js
   Android Back Button + History Layer Management + Exit Confirmation.
   Requires window.Sm (common.js).
   ========================================================================== */
(function () {
  "use strict";

  if (!window.Sm) {
    console.warn("SmNav: common.js must be loaded first");
    return;
  }

  const state = {
    currentTab: "downloader",
    lastExitAttempt: 0,
    exitTimer: null,
    overlayStack: [],
    tabHandler: null,
    initialized: false,
    isHomePage: false,
  };

  const ROUTES = {
    downloader: "/",
    downloads: "/?tab=downloads",
    files: "/?tab=files",
  };

  const TAB_NAMES = ["downloader", "downloads", "files"];

  // ---------- state helpers ----------
  function isRootState(st) {
    return !!(st && st.smstudio && st.root);
  }
  function isGuardState(st) {
    return !!(st && st.smstudio && st.guard);
  }
  function isTabState(st) {
    return !!(st && st.smstudio && st.tab && !st.root && !st.guard);
  }
  function isModalState(st) {
    return !!(st && st.smstudio && st.modal);
  }
  function isDrawerState(st) {
    return !!(st && st.smstudio && st.drawer);
  }

  // ---------- history push / replace ----------
  function pushStateTo(payload, url) {
    try {
      history.pushState(
        Object.assign({ smstudio: true }, payload),
        "",
        url || location.href
      );
    } catch (_) {}
  }

  function replaceStateTo(payload, url) {
    try {
      history.replaceState(
        Object.assign({ smstudio: true }, payload),
        "",
        url || location.href
      );
    } catch (_) {}
  }

  // ---------- init ----------
  function init() {
    if (state.initialized) return;
    state.initialized = true;

    state.isHomePage =
      location.pathname === "/" || location.pathname === "/index.html";

    if (!state.isHomePage) {
      // Subpages: let browser handle natural back navigation
      window.addEventListener("popstate", onPopStateSubpage);
      return;
    }

    const urlTab = Sm.getQuery("tab");
    const initialTab =
      urlTab === "files" || urlTab === "downloads" ? urlTab : "downloader";
    state.currentTab = initialTab;

    // Base history layout: [root, guard]
    replaceStateTo({ root: true }, "/");
    pushStateTo({ guard: true }, ROUTES[initialTab] || "/");

    // If landing on a non-home tab, push an explicit tab layer
    if (initialTab !== "downloader") {
      pushStateTo({ tab: initialTab }, ROUTES[initialTab]);
    }

    window.addEventListener("popstate", onPopState);
  }

  // ---------- tab switching ----------
  function switchTab(tabName, opts) {
    if (!tabName || !TAB_NAMES.includes(tabName)) return;
    const fromHistory = !!(opts && opts.fromHistory);
    if (tabName === state.currentTab && !fromHistory) return;

    state.currentTab = tabName;

    if (!fromHistory) {
      if (tabName === "downloader") {
        // Going home — reset to root state (no history pollution)
        replaceStateTo({ root: true }, ROUTES.downloader);
      } else {
        pushStateTo({ tab: tabName }, ROUTES[tabName]);
      }
    }

    if (state.tabHandler) {
      try {
        state.tabHandler(tabName, { fromHistory: fromHistory });
      } catch (_) {}
    }
  }

  function applyTab(tabName) {
    if (!TAB_NAMES.includes(tabName)) return;
    state.currentTab = tabName;
    if (state.tabHandler) {
      try {
        state.tabHandler(tabName, { fromHistory: true });
      } catch (_) {}
    }
  }

  // ---------- overlays (modals / sheets / drawer) ----------
  function openModal(id, closeFn) {
    pushStateTo({ modal: id });
    state.overlayStack.push({ type: "modal", id: id, closeFn: closeFn });
  }

  function openDrawer(closeFn) {
    pushStateTo({ drawer: true });
    state.overlayStack.push({ type: "drawer", id: "drawer", closeFn: closeFn });
  }

  function closeModalExplicit(id, closeFn) {
    const idx = state.overlayStack.findIndex(
      (o) => o.type === "modal" && o.id === id
    );
    if (idx < 0) {
      if (closeFn) closeFn();
      return;
    }
    if (idx === state.overlayStack.length - 1) {
      // Top of stack — let popstate close it
      history.back();
    } else {
      state.overlayStack.splice(idx, 1);
      if (closeFn) closeFn();
    }
  }

  function closeDrawerExplicit(closeFn) {
    const idx = state.overlayStack.findIndex((o) => o.type === "drawer");
    if (idx < 0) {
      if (closeFn) closeFn();
      return;
    }
    if (idx === state.overlayStack.length - 1) {
      history.back();
    } else {
      state.overlayStack.splice(idx, 1);
      if (closeFn) closeFn();
    }
  }

  function closeTopOverlaySilent() {
    if (state.overlayStack.length === 0) return false;
    const top = state.overlayStack.pop();
    if (top && top.closeFn) {
      try {
        top.closeFn();
      } catch (_) {}
    }
    return true;
  }

  // ---------- popstate (home page) ----------
  function onPopState(ev) {
    const st = ev.state;

    // 1. Overlay handling: if any overlay open and target doesn't match top → close it
    if (state.overlayStack.length > 0) {
      const top = state.overlayStack[state.overlayStack.length - 1];
      const topStillValid =
        (top.type === "modal" && isModalState(st) && st.modal === top.id) ||
        (top.type === "drawer" && isDrawerState(st));

      if (!topStillValid) {
        closeTopOverlaySilent();
        if (isTabState(st) && st.tab !== state.currentTab) {
          state.currentTab = st.tab;
          if (state.tabHandler) { try { state.tabHandler(st.tab, { fromHistory: true }); } catch (_) {} }
        } else if (isRootState(st) && state.currentTab !== "downloader") {
          state.currentTab = "downloader";
          if (state.tabHandler) { try { state.tabHandler("downloader", { fromHistory: true }); } catch (_) {} }
        }
        return;
      }
    }

    // 2. Tab state
    if (isTabState(st)) {
      if (st.tab !== state.currentTab) {
        state.currentTab = st.tab;
        if (state.tabHandler) { try { state.tabHandler(st.tab, { fromHistory: true }); } catch (_) {} }
      }
      return;
    }

    // 3. Guard state → implies downloader
    if (isGuardState(st)) {
      if (state.currentTab !== "downloader") {
        state.currentTab = "downloader";
        if (state.tabHandler) { try { state.tabHandler("downloader", { fromHistory: true }); } catch (_) {} }
      }
      return;
    }

    // 4. Root state
    if (isRootState(st)) {
      if (state.currentTab !== "downloader") {
        state.currentTab = "downloader";
        if (state.tabHandler) { try { state.tabHandler("downloader", { fromHistory: true }); } catch (_) {} }
        return;
      }
      handleExitAttempt(st);
      return;
    }

    // 5. Outside our app (null / external state) → exit attempt
    handleExitAttempt(st);
  }

  // Subpage popstate: only close overlays if any
  function onPopStateSubpage() {
    if (state.overlayStack.length > 0) {
      closeTopOverlaySilent();
    }
  }

  // ---------- exit confirmation ----------
  function handleExitAttempt(evState) {
    const now = Date.now();
    const goingOutside = !evState || !evState.smstudio;

    if (state.lastExitAttempt && now - state.lastExitAttempt < 2000) {
      // Second back within 2s → allow exit
      state.lastExitAttempt = 0;
      if (state.exitTimer) {
        clearTimeout(state.exitTimer);
        state.exitTimer = null;
      }
      return;
    }

    state.lastExitAttempt = now;
    Sm.toast("বের হতে আবার Back চাপুন", "warn");
    Sm.vibrate([15, 40, 15]);

    // Intercept only when about to leave app
    if (goingOutside) {
      pushStateTo({ guard: true });
    }

    if (state.exitTimer) clearTimeout(state.exitTimer);
    state.exitTimer = setTimeout(() => {
      state.lastExitAttempt = 0;
      state.exitTimer = null;
    }, 2000);
  }

  // ---------- page transition (external page nav) ----------
  function navigateTo(url) {
    document.body.classList.add("page-leaving");
    setTimeout(() => {
      location.href = url;
    }, 140);
  }

  function switchTabFromOverlay(tabName) {
    if (!TAB_NAMES.includes(tabName)) return;
    if (state.overlayStack.length > 0) {
      const top = state.overlayStack[state.overlayStack.length - 1];
      if (top && top.type === "drawer") {
        state.overlayStack.pop();
        if (top.closeFn) { try { top.closeFn(); } catch (_) {} }
      }
    }
    state.currentTab = tabName;
    if (tabName === "downloader") {
      replaceStateTo({ root: true }, ROUTES.downloader);
    } else {
      replaceStateTo({ tab: tabName }, ROUTES[tabName]);
    }
    if (state.tabHandler) {
      try { state.tabHandler(tabName, { fromHistory: false }); } catch (_) {}
    }
  }

  // ---------- export ----------
  window.SmNav = {
    init: init,
    switchTab: switchTab,
    openModal: openModal,
    openDrawer: openDrawer,
    closeModalExplicit: closeModalExplicit,
    closeDrawerExplicit: closeDrawerExplicit,
    closeTopOverlaySilent: closeTopOverlaySilent,
    navigateTo: navigateTo,
    switchTabFromOverlay: switchTabFromOverlay,
    registerTabHandler: function (fn) {
      state.tabHandler = fn;
    },
    getCurrentTab: function () {
      return state.currentTab;
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
