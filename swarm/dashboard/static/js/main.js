import { apiGet } from "./api.js";
import { showToast } from "./components/toast.js";
import * as liveView from "./views/live.js";
import * as chunksView from "./views/chunks.js";
import * as topologyView from "./views/topology.js";
import * as metricsView from "./views/metrics.js";
import * as inspectorView from "./views/inspector.js";
import * as controlView from "./views/control.js";
import * as resultsView from "./views/results.js";
import * as evidenceView from "./views/evidence.js";

const ROUTES = {
  live: liveView,
  chunks: chunksView,
  topology: topologyView,
  metrics: metricsView,
  inspector: inspectorView,
  control: controlView,
  results: resultsView,
  evidence: evidenceView,
};

export const store = {
  config: null,
  snapshot: null,
  messages: [],
  events: [],
  listeners: new Set(),
  subscribe(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  },
  notify(kind, payload) {
    for (const fn of this.listeners) {
      try { fn(kind, payload, this); } catch (e) { console.error(e); }
    }
  },
};

let currentView = null;
let currentRoute = null;

function updateTopBar(snap) {
  if (!snap) return;
  const pill = document.getElementById("status-pill");
  const timer = document.getElementById("elapsed-timer");
  const runIdEl = document.getElementById("sidebar-run-id");
  const st = snap.status || "idle";
  pill.textContent = st.toUpperCase();
  pill.className = `pill pill-${st}`;
  timer.textContent = `${(snap.elapsed_s || 0).toFixed(1)} s`;
  runIdEl.textContent = snap.run_id || "None";

  // Demo KPIs
  const nodes = Object.values(snap.nodes || {});
  const leechers = nodes.filter((n) => n.node.startsWith("l"));
  const doneCount = leechers.filter((n) => n.completed_at).length;
  const aggMbps = nodes.reduce((a, n) => a + (n.up_rate_bps || 0), 0) / 1e6;
  const lastSeries = (snap.series || []).slice(-1)[0];
  const seedShare = lastSeries ? `${(lastSeries.seed_share * 100).toFixed(1)}%` : "100%";

  document.getElementById("kpi-elapsed").textContent = `${(snap.elapsed_s || 0).toFixed(1)} s`;
  document.getElementById("kpi-completed").textContent = `${doneCount} / ${leechers.length}`;
  document.getElementById("kpi-rate").textContent = `${aggMbps.toFixed(1)} Mbps`;
  document.getElementById("kpi-seed-share").textContent = seedShare;
}

function connectSSE() {
  const es = new EventSource("/api/stream");
  es.addEventListener("snapshot", (e) => {
    const snap = JSON.parse(e.data);
    store.snapshot = snap;
    updateTopBar(snap);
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
}

function renderRoute() {
  const hash = (location.hash || "#/live").replace(/^#\//, "");
  const route = ROUTES[hash] ? hash : "live";
  if (route === currentRoute) return;

  if (currentView && currentView.unmount) currentView.unmount();
  const container = document.getElementById("view-container");
  container.innerHTML = "";
  document.querySelectorAll(".nav-item").forEach((el) => {
    el.classList.toggle("active", el.dataset.route === route);
  });
  currentRoute = route;
  currentView = ROUTES[route];
  currentView.mount(container, store);
}

async function init() {
  try {
    store.config = await apiGet("/api/config");
    const badge = document.getElementById("backend-badge");
    const isMn = store.config.backend === "mininet";
    badge.textContent = isMn ? "MININET" : "EMULATED";
    badge.className = `badge ${isMn ? "badge-green" : "badge-amber"}`;
  } catch (e) {
    console.error("Failed to load config", e);
  }

  document.getElementById("btn-theme").addEventListener("click", (e) => {
    const html = document.documentElement;
    const next = html.dataset.theme === "dark" ? "light" : "dark";
    html.dataset.theme = next;
    e.target.textContent = next === "dark" ? "Light" : "Dark";
  });

  const toggleDemo = (on) => {
    document.getElementById("app").classList.toggle("demo-mode", on);
    document.getElementById("demo-kpis").classList.toggle("hidden", !on);
    if (on) location.hash = "#/live";
  };
  document.getElementById("btn-demo-mode").addEventListener("click", () => toggleDemo(true));
  document.getElementById("btn-exit-demo").addEventListener("click", () => toggleDemo(false));

  window.addEventListener("hashchange", renderRoute);
  connectSSE();
  renderRoute();
}

init();
