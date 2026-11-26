import { SwarmGraph } from "../components/graph.js";
import { plotLayout } from "../components/charts.js";

let unsub = null;
let graph = null;
let selectedNode = null;

export function mount(container, store) {
  container.innerHTML = `
    <div id="live-layout" class="live-layout no-drawer">
      <div class="card" style="padding:12px;">
        <div class="card-title">
          <span>Swarm Topology &amp; Live Transfers</span>
          <span id="live-sub" class="small-text">Waiting for run...</span>
        </div>
        <div id="swarm-graph" class="graph-box"></div>
      </div>
      <div id="node-drawer" class="card hidden">
        <div class="card-title">
          <span id="drawer-title">Node</span>
          <button id="drawer-close" class="btn btn-ghost" style="padding:2px 8px;">x</button>
        </div>
        <div id="drawer-body" class="small-text"></div>
      </div>
    </div>
    <div class="grid-2" style="margin-top:16px;">
      <div class="card"><div id="chart-agg-tp" style="height:260px;"></div></div>
      <div class="card"><div id="chart-comp-timeline" style="height:260px;"></div></div>
    </div>
  `;

  graph = new SwarmGraph(document.getElementById("swarm-graph"), (nid) => {
    selectedNode = nid;
    document.getElementById("live-layout").classList.remove("no-drawer");
    document.getElementById("node-drawer").classList.remove("hidden");
    renderDrawer(store.snapshot);
  });

  document.getElementById("drawer-close").addEventListener("click", () => {
    selectedNode = null;
    document.getElementById("live-layout").classList.add("no-drawer");
    document.getElementById("node-drawer").classList.add("hidden");
  });

  const render = (snap) => {
    if (!snap || !snap.run_id) return;
    document.getElementById("live-sub").textContent = `${snap.run_id} (${snap.run_meta?.mode?.toUpperCase() || ""})`;
    graph.update(snap);
    renderDrawer(snap);
    renderCharts(snap);
  };

  unsub = store.subscribe((kind, payload) => {
    if (kind === "snapshot") render(payload);
  });
  if (store.snapshot) render(store.snapshot);
}

function renderDrawer(snap) {
  if (!selectedNode || !snap?.nodes?.[selectedNode]) return;
  const d = snap.nodes[selectedNode];
  document.getElementById("drawer-title").textContent = `${d.node} (${d.role})`;
  const pct = d.num_chunks ? ((d.have_count / d.num_chunks) * 100).toFixed(1) : 0;
  const conns = (d.conns || []).map((c) => `<li>${c.peer}: up ${(c.up_rate_bps / 1e6).toFixed(2)} / down ${(c.down_rate_bps / 1e6).toFixed(2)} Mbps</li>`).join("");
  document.getElementById("drawer-body").innerHTML = `
    <p><b>Group:</b> ${d.group} | <b>Progress:</b> ${d.have_count}/${d.num_chunks} (${pct}%)</p>
    <p><b>Uploaded:</b> ${(d.up_bytes / 1e6).toFixed(2)} MB (${(d.up_rate_bps / 1e6).toFixed(2)} Mbps)</p>
    <p><b>Downloaded:</b> ${(d.down_bytes / 1e6).toFixed(2)} MB (${(d.down_rate_bps / 1e6).toFixed(2)} Mbps)</p>
    <p><b>Hash fails:</b> ${d.hash_fail} | <b>Re-requests:</b> ${d.rerequests}</p>
    <p><b>Neighbours (${(d.conns || []).length}):</b></p>
    <ul style="padding-left:16px;margin:4px 0;">${conns || "<li>None</li>"}</ul>
  `;
}

function renderCharts(snap) {
  const s = snap.series || [];
  const t = s.map((p) => p.t_rel);
  Plotly.react("chart-agg-tp", [
    { x: t, y: s.map((p) => p.agg_down_mbps), name: "Aggregate Download", fill: "tozeroy", line: { color: "#22d3ee" } },
    { x: t, y: s.map((p) => p.agg_up_mbps), name: "Aggregate Upload", line: { color: "#34d399" } },
  ], plotLayout("Aggregate Throughput", "Time (s)", "Mbps"), { displayModeBar: false, responsive: true });

  const totalL = Object.keys(snap.nodes || {}).filter((k) => k.startsWith("l")).length || 1;
  Plotly.react("chart-comp-timeline", [
    { x: t, y: s.map((p) => p.completed_count), name: "Completed Peers", line: { shape: "hv", color: "#34d399" } },
  ], plotLayout(`Completion Timeline (Target: ${totalL})`, "Time (s)", "Peers"), { displayModeBar: false, responsive: true });
}

export function unmount() {
  if (unsub) unsub();
  if (graph) graph.destroy();
  unsub = null; graph = null; selectedNode = null;
}
