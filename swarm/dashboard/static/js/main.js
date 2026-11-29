import { apiGet, apiPost } from "./api.js";
import { renderLandingShell, renderWorkbenchShell, syncShellMetrics } from "./components/shell.js";
import { showToast } from "./components/toast.js";
import * as landingView from "./views/landing.js";
import * as liveView from "./views/live.js";
import * as chunksView from "./views/chunks.js";
import * as topologyView from "./views/topology.js";
import * as metricsView from "./views/metrics.js";
import * as inspectorView from "./views/inspector.js";
import * as controlView from "./views/control.js";
import * as resultsView from "./views/results.js";
import * as evidenceView from "./views/evidence.js";

const ROUTES = {
  landing: landingView,
  live: liveView,
  chunks: chunksView,
  topology: topologyView,
  metrics: metricsView,
  inspector: inspectorView,
  control: controlView,
  results: resultsView,
  evidence: evidenceView,
};

const THEME_KEY = "p2pswarm_theme";

// Reactive store shared across all views
export const store = {
  config: null,
  snapshot: null,
  messages: [],
  events: [],
  theme: "dark",
  listeners: new Set(),
  subscribe(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  },
  notify(kind, payload) {
    for (const fn of this.listeners) {
      try {
        fn(kind, payload, this);
      } catch (e) {
        console.error("store listener error:", e);
      }
    }
  },
};

let currentView = null;
let currentRoute = null;
let currentShellMode = null; // "landing" | "workbench"

function resolveRouteFromLocation() {
  // Support legacy #/route hashes transparently
  if (location.hash && location.hash.startsWith("#/")) {
    const hashRoute = location.hash.slice(2).split("?")[0];
    if (ROUTES[hashRoute]) {
      const targetPath = hashRoute === "landing" ? "/" : `/${hashRoute}`;
      history.replaceState(null, "", targetPath);
      return hashRoute;
    }
  }
  const clean = location.pathname.replace(/^\/+|\/+$/g, "");
  if (!clean) return "landing";
  return ROUTES[clean] ? clean : "landing";
}

export function navigate(pathOrHash) {
  let target = pathOrHash || "/";
  if (target.startsWith("#/")) {
    target = target === "#/landing" ? "/" : `/${target.slice(2)}`;
  }
  if (!target.startsWith("/")) target = `/${target}`;
  if (location.pathname !== target) {
    history.pushState(null, "", target);
  }
  renderRoute();
}

function applyTheme(nextTheme) {
  const valid = nextTheme === "light" ? "light" : "dark";
  store.theme = valid;
  document.documentElement.dataset.theme = valid;
  try {
    localStorage.setItem(THEME_KEY, valid);
  } catch (_) {}
  store.notify("theme", valid);
}

function toggleTheme() {
  applyTheme(store.theme === "dark" ? "light" : "dark");
  // Re-render shell button icon/label without losing current view state if possible,
  // or update the theme button directly.
  const btn = document.getElementById("btn-theme");
  if (btn) {
    const isDark = store.theme === "dark";
    const span = btn.querySelector("span");
    if (span) span.textContent = isDark ? "Blueprint" : "Slate";
  }
}

async function handleQuickDemo(btn) {
  if (btn) {
    btn.disabled = true;
  }
  try {
    const res = await apiPost("/api/run/start", { mode: "p2p", n: 8, cond: "base", quick: true });
    if (res.ok) {
      showToast("Quick Demo started (P2P N=8, 10 MB)", "green");
      navigate("/live");
    } else {
      showToast(res.message || "Could not start run", "red");
    }
  } catch (e) {
    showToast(`Error: ${e.message}`, "red");
  } finally {
    if (btn) btn.disabled = false;
  }
}

function handleDemoMode(on) {
  const appEl = document.getElementById("app");
  const kpiEl = document.getElementById("demo-kpis");
  if (appEl) appEl.classList.toggle("demo-mode", on);
  if (kpiEl) kpiEl.classList.toggle("hidden", !on);
  if (on && currentRoute !== "live") {
    navigate("/live");
  }
}

function connectSSE() {
  const es = new EventSource("/api/stream");
  es.addEventListener("snapshot", (e) => {
    const snap = JSON.parse(e.data);
    store.snapshot = snap;
    syncShellMetrics(snap, store.config);
    store.notify("snapshot", snap);
  });
  es.addEventListener("event", (e) => {
    const ev = JSON.parse(e.data);
    store.events.push(ev);
    if (store.events.length > 300) store.events.shift();
    if (ev.name === "completed") showToast(`${ev.node} completed in ${(ev.t_rel || 0).toFixed(1)} s`, "green");
    if (ev.name === "killed") showToast(`${ev.node} killed`, "red");
    if (ev.name === "hash_fail") showToast(`${ev.node}: hash fail on chunk ${ev.index}`, "amber");
    store.notify("event", ev);
  });
  es.addEventListener("msg", (e) => {
    const batch = JSON.parse(e.data);
    store.messages.push(...batch);
    if (store.messages.length > 1000) store.messages = store.messages.slice(-1000);
    store.notify("msg", batch);
  });
  es.onerror = () => {
    // EventSource reconnects automatically
  };
}

function renderRoute() {
  const route = resolveRouteFromLocation();
  if (route === currentRoute) return;

  if (currentView && currentView.unmount) currentView.unmount();

  const root = document.getElementById("app-root");
  const desiredShell = route === "landing" ? "landing" : "workbench";

  if (desiredShell !== currentShellMode) {
    currentShellMode = desiredShell;
    if (desiredShell === "landing") {
      renderLandingShell(root, {
        navigate,
        onQuickDemo: handleQuickDemo,
        onToggleTheme: toggleTheme,
        theme: store.theme,
      });
    } else {
      renderWorkbenchShell(root, {
        route,
        navigate,
        onQuickDemo: handleQuickDemo,
        onToggleTheme: toggleTheme,
        onToggleDemoMode: handleDemoMode,
        theme: store.theme,
      });
    }
  } else if (desiredShell === "workbench") {
    document.querySelectorAll(".nav-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.route === route);
    });
  }

  syncShellMetrics(store.snapshot, store.config);

  const container = document.getElementById("view-container");
  container.innerHTML = "";
  currentRoute = route;
  currentView = ROUTES[route];

  try {
    currentView.mount(container, store, { navigate });
  } catch (err) {
    console.error(`Error mounting view "${route}":`, err);
    container.innerHTML = `
      <div class="empty-state">
        <p style="color:var(--sig-coral);font-weight:600;">Failed to load view: <code>${route}</code></p>
        <pre class="mono small-text" style="text-align:left;max-width:600px;margin:12px auto;">${err.stack || err.message}</pre>
      </div>`;
  }
}

async function init() {
  // Restore persisted theme (default: Oscilloscope Slate dark)
  let saved = "dark";
  try {
    saved = localStorage.getItem(THEME_KEY) || "dark";
  } catch (_) {}
  applyTheme(saved);

  // Load config before mounting initial route
  try {
    store.config = await apiGet("/api/config");
  } catch (e) {
    console.warn("Failed to load config:", e);
    store.config = {};
  }

  connectSSE();

  window.addEventListener("popstate", renderRoute);
  window.addEventListener("hashchange", renderRoute);
  renderRoute();
}

init();
