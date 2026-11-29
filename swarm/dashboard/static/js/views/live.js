// Precision Signal Lab — Live Swarm Theater (/live)
import { apiPost } from "../api.js";
import { plotLayout, readCssVar } from "../components/charts.js";
import { SwarmGraph } from "../components/graph.js";
import { icon } from "../components/icons.js";
import { showToast } from "../components/toast.js";
import { confirmAction, escapeHtml } from "../components/overlay.js";

let unsub = null;
let graph = null;
let selectedNode = null;
let tickerOpen = true;

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });
  const hasRun = !!(store.snapshot && store.snapshot.run_id);

  container.innerHTML = `
    <div class="theater-shell">
      <div id="live-layout" class="live-layout no-drawer">
        <!-- Full-Bleed Swarm Canvas -->
        <div class="theater-stage">
          <div class="theater-toolbar">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
              <span class="mono" style="font-size:12px;font-weight:600;">SWARM TOPOLOGY</span>
              <span id="live-sub" class="badge badge-cyan" style="display:${hasRun ? "inline-flex" : "none"}"></span>
            </div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <div class="segmented-group" id="live-filter-group">
                <button type="button" class="segmented-btn active" data-filter="all">All</button>
                <button type="button" class="segmented-btn" data-filter="active">Active</button>
                <button type="button" class="segmented-btn" data-filter="seeds">Seeds</button>
                <button type="button" class="segmented-btn" data-filter="faulted">Faulted</button>
              </div>
              <button id="btn-reset-zoom" class="btn btn-ghost" title="Reset Zoom & Pan" style="padding:5px 9px;">
                ${icon("refresh", 14)}
              </button>
            </div>
          </div>

          <div class="theater-canvas-wrap">
            <div id="swarm-graph" class="graph-box" style="height:440px;"></div>

            <!-- Floating Legend -->
            <div class="theater-legend mono">
              <span><i class="leg-dot" style="background:var(--sig-emerald);"></i>Seed</span>
              <span><i class="leg-dot" style="background:var(--sig-teal);"></i>Leecher</span>
              <span><i class="leg-dot" style="background:var(--sig-indigo);"></i>Tracker</span>
              <span><i class="leg-dot" style="background:var(--sig-coral);"></i>Killed</span>
            </div>

            <!-- Empty State Overlay -->
            <div id="live-empty" class="theater-empty" style="display:${hasRun ? "none" : "flex"};">
              <div class="eyebrow">${icon("activity", 14)}<span>NO ACTIVE SWARM</span></div>
              <h2 style="margin:0 0 8px;font-size:20px;">Ready to Observe Live P2P Transfers</h2>
              <p class="small-text" style="max-width:380px;margin:0 0 18px;">
                Launch a quick 8-peer emulation run to watch real-time chunk propagation, rarest-first exchanges, and particle bandwidth flow.
              </p>
              <div style="display:flex;gap:10px;flex-wrap:wrap;justify-content:center;">
                <button id="live-btn-demo" class="btn btn-primary">${icon("zap", 14)}<span>Launch Quick Demo (N=8)</span></button>
                <a href="/control" data-nav="/control" class="btn">${icon("sliders", 14)}<span>Open Run Control</span></a>
              </div>
            </div>
          </div>
        </div>

        <!-- Docked Peer Inspector Drawer -->
        <aside id="node-drawer" class="theater-drawer hidden">
          <div class="drawer-header">
            <span id="drawer-title" class="mono" style="font-weight:700;font-size:13px;">Node</span>
            <button id="drawer-close" class="btn btn-ghost" style="padding:3px 7px;">${icon("x", 14)}</button>
          </div>
          <div id="drawer-body" class="drawer-body small-text"></div>
        </aside>
      </div>

      <!-- Collapsible Event Ticker Strip -->
      <div class="event-ticker-bar">
        <button id="btn-toggle-ticker" class="ticker-header" type="button">
          <span class="mono" style="font-size:11px;font-weight:600;display:inline-flex;align-items:center;gap:6px;">
            ${icon("activity", 13)}
            <span>SWARM EVENT STREAM</span>
            <span id="ticker-count" class="badge badge-cyan">0</span>
          </span>
          <span id="ticker-chevron">${icon("chevronDown", 14)}</span>
        </button>
        <div id="ticker-list" class="ticker-list mono"></div>
      </div>

      <!-- Synchronized Live Mini-Charts -->
      <div class="grid-2" style="margin-top:16px;">
        <div class="card" style="padding:12px 14px;"><div id="chart-agg-tp" style="height:240px;"></div></div>
        <div class="card" style="padding:12px 14px;"><div id="chart-comp-timeline" style="height:240px;"></div></div>
      </div>
    </div>
  `;

  container.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  const graphBox = document.getElementById("swarm-graph");
  graph = new SwarmGraph(graphBox, (nid) => {
    selectedNode = nid;
    document.getElementById("live-layout").classList.remove("no-drawer");
    document.getElementById("node-drawer").classList.remove("hidden");
    renderDrawer(store.snapshot);
  });

  document.getElementById("btn-reset-zoom").addEventListener("click", () => graph?.resetZoom());

  document.getElementById("live-filter-group").querySelectorAll(".segmented-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("live-filter-group").querySelectorAll(".segmented-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      graph?.setFilter(btn.dataset.filter);
    });
  });

  document.getElementById("drawer-close").addEventListener("click", () => {
    selectedNode = null;
    document.getElementById("live-layout").classList.add("no-drawer");
    document.getElementById("node-drawer").classList.add("hidden");
  });

  document.getElementById("btn-toggle-ticker").addEventListener("click", () => {
    tickerOpen = !tickerOpen;
    document.getElementById("ticker-list").classList.toggle("hidden", !tickerOpen);
    document.getElementById("ticker-chevron").innerHTML = icon(tickerOpen ? "chevronDown" : "chevronUp", 14);
  });

  const demoBtn = document.getElementById("live-btn-demo");
  if (demoBtn) {
    demoBtn.addEventListener("click", async () => {
      demoBtn.disabled = true;
      try {
        const res = await apiPost("/api/run/start", { mode: "p2p", n: 8, cond: "base", quick: true });
        showToast(res.ok ? "Quick Demo started (P2P N=8, 10 MB)" : (res.message || "Run busy"), res.ok ? "green" : "amber");
      } catch (e) {
        showToast(`Error: ${e.message}`, "red");
        demoBtn.disabled = false;
      }
    });
  }

  const renderEvents = () => {
    const evs = (store.events || []).slice(-30).reverse();
    const countEl = document.getElementById("ticker-count");
    const listEl = document.getElementById("ticker-list");
    if (countEl) countEl.textContent = String((store.events || []).length);
    if (!listEl) return;
    listEl.innerHTML = evs.length
      ? evs.map((ev) => {
          const cls = ev.name === "completed" ? "badge-green" : ev.name === "killed" ? "badge-red" : "badge-amber";
          const detail = ev.index !== undefined ? `chunk #${ev.index}` : ev.name;
          return `<div class="ticker-row"><span>${(ev.t_rel ?? 0).toFixed(1)}s</span><span class="badge ${cls}">${ev.name}</span><span>${ev.node}</span><span class="small-text">${detail}</span></div>`;
        }).join("")
      : `<div class="small-text" style="padding:8px 12px;">No swarm events emitted yet.</div>`;
  };

  const render = (snap) => {
    if (!snap || !snap.run_id) return;
    const emptyEl = document.getElementById("live-empty");
    const subEl = document.getElementById("live-sub");
    if (emptyEl) emptyEl.style.display = "none";
    if (subEl) {
      subEl.style.display = "inline-flex";
      subEl.textContent = `${snap.run_id} · ${(snap.run_meta?.mode || "").toUpperCase()} · N=${snap.run_meta?.n || "?"}`;
    }
    graph.update(snap);
    renderDrawer(snap);
    renderCharts(snap);
  };

  unsub = store.subscribe((kind, payload) => {
    if (kind === "snapshot") render(payload);
    if (kind === "event") renderEvents();
    if (kind === "theme" && store.snapshot) {
      graph._drawClusters();
      render(store.snapshot);
    }
  });

  renderEvents();
  if (store.snapshot) render(store.snapshot);
}

function renderDrawer(snap) {
  if (!selectedNode || !snap?.nodes?.[selectedNode]) return;
  const d = snap.nodes[selectedNode];
  document.getElementById("drawer-title").textContent = `${d.node} · ${d.role.toUpperCase()}`;
  const pct = d.num_chunks ? ((d.have_count / d.num_chunks) * 100).toFixed(1) : "0.0";
  const conns = (d.conns || []).map((c) => `
    <div class="conn-row mono">
      <span>${c.peer}</span>
      <span>↑${(c.up_rate_bps / 1e6).toFixed(1)} / ↓${(c.down_rate_bps / 1e6).toFixed(1)} Mbps</span>
    </div>`).join("");

  const statusBadge = d.killed
    ? `<span class="badge badge-red">KILLED</span>`
    : d.completed_at
      ? `<span class="badge badge-green">COMPLETED</span>`
      : `<span class="badge badge-cyan">ACTIVE</span>`;

  const canKill = d.node.startsWith("l") && !d.killed && !d.completed_at && snap.status === "running";

  document.getElementById("drawer-body").innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
      ${statusBadge}
      <span class="mono">Group ${d.group}</span>
    </div>
    <div class="mono" style="display:flex;justify-content:space-between;margin-bottom:4px;">
      <span>Chunks</span><span>${d.have_count} / ${d.num_chunks} (${pct}%)</span>
    </div>
    <div class="progress-track" style="margin-bottom:14px;">
      <div class="progress-fill" style="width:${pct}%;background:${d.killed ? "var(--sig-coral)" : d.completed_at ? "var(--sig-emerald)" : "var(--sig-teal)"};"></div>
    </div>
    <div class="drawer-kv mono">
      <div><span>Uploaded</span><b>${(d.up_bytes / 1e6).toFixed(2)} MB (${(d.up_rate_bps / 1e6).toFixed(2)} Mbps)</b></div>
      <div><span>Downloaded</span><b>${(d.down_bytes / 1e6).toFixed(2)} MB (${(d.down_rate_bps / 1e6).toFixed(2)} Mbps)</b></div>
      <div><span>Hash Fails</span><b>${d.hash_fail}</b></div>
      <div><span>Re-requests</span><b>${d.rerequests}</b></div>
    </div>
    ${canKill ? `<button id="drawer-kill-btn" class="btn btn-danger drawer-kill">${icon("skull", 14)}<span>Kill ${escapeHtml(d.node)}</span></button>` : ""}
    <div class="meta-label" style="margin-top:12px;">Neighbours (${(d.conns || []).length})</div>
    <div class="conn-list">${conns || '<div class="small-text">No active peer links</div>'}</div>
  `;

  const killBtn = document.getElementById("drawer-kill-btn");
  if (killBtn) {
    killBtn.addEventListener("click", async () => {
      const confirmed = await confirmAction({
        title: `Kill ${d.node}?`,
        message: `This disconnects ${d.node}. Remaining peers continue and the run record will show the fault.`,
        confirmLabel: `Kill ${d.node}`,
      });
      if (!confirmed) return;
      killBtn.disabled = true;
      const r = await apiPost("/api/run/kill-peer", { peer_id: d.node });
      showToast(r.ok ? `Killed ${d.node}` : (r.error || "Kill failed"), r.ok ? "red" : "amber");
    });
  }
}

function renderCharts(snap) {
  const s = snap.series || [];
  const t = s.map((p) => p.t_rel);
  const sigTeal = readCssVar("--sig-teal", "#2dd4bf");
  const sigEmerald = readCssVar("--sig-emerald", "#22c55e");

  Plotly.react("chart-agg-tp", [
    { x: t, y: s.map((p) => p.agg_down_mbps), name: "Aggregate Download", fill: "tozeroy", line: { color: sigTeal, width: 2 } },
    { x: t, y: s.map((p) => p.agg_up_mbps), name: "Aggregate Upload", line: { color: sigEmerald, width: 2 } },
  ], plotLayout("Aggregate Throughput", "Time (s)", "Mbps"), { displayModeBar: false, responsive: true });

  const totalL = Object.keys(snap.nodes || {}).filter((k) => k.startsWith("l")).length || 1;
  Plotly.react("chart-comp-timeline", [
    { x: t, y: s.map((p) => p.completed_count), name: "Completed Peers", line: { shape: "hv", color: sigEmerald, width: 2 } },
  ], plotLayout(`Completion Timeline (Target: ${totalL})`, "Time (s)", "Peers"), { displayModeBar: false, responsive: true });
}

export function unmount() {
  if (unsub) unsub();
  if (graph) graph.destroy();
  unsub = null; graph = null; selectedNode = null;
}
