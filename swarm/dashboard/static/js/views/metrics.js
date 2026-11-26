import { plotLayout } from "../components/charts.js";

let unsub = null;

export function mount(container, store) {
  container.innerHTML = `
    <div class="grid-3" style="margin-bottom:16px;">
      <div class="card"><div class="meta-label">Seed Share</div><div id="m-seed-share" class="kpi-val mono">100%</div></div>
      <div class="card"><div class="meta-label">Hash Failures</div><div id="m-hash-fail" class="kpi-val mono" style="color:var(--red);">0</div></div>
      <div class="card"><div class="meta-label">Re-requests</div><div id="m-rereq" class="kpi-val mono" style="color:var(--amber);">0</div></div>
    </div>
    <div class="grid-2">
      <div class="card"><div id="chart-upload-contrib" style="height:280px;"></div></div>
      <div class="card"><div id="chart-seed-share" style="height:280px;"></div></div>
    </div>
    <div class="card" style="margin-top:16px;">
      <div id="chart-peer-rates" style="height:280px;"></div>
    </div>
  `;

  const render = (snap) => {
    const s = snap?.series || [];
    const t = s.map((p) => p.t_rel);
    const last = s[s.length - 1];
    if (last) {
      document.getElementById("m-seed-share").textContent = `${(last.seed_share * 100).toFixed(1)}%`;
      document.getElementById("m-hash-fail").textContent = `${last.hash_fail}`;
      document.getElementById("m-rereq").textContent = `${last.rerequests}`;
    }

    Plotly.react("chart-upload-contrib", [
      { x: t, y: s.map((p) => p.seed_up_mbps), name: "Seed Upload", stackgroup: "one", line: { color: "#a78bfa" } },
      { x: t, y: s.map((p) => p.leecher_up_mbps), name: "Leechers Upload", stackgroup: "one", line: { color: "#22d3ee" } },
    ], plotLayout("Upload Contribution Over Time", "Time (s)", "Mbps"), { displayModeBar: false, responsive: true });

    Plotly.react("chart-seed-share", [
      { x: t, y: s.map((p) => p.seed_share * 100), name: "Seed Share %", line: { color: "#f59e0b" } },
    ], plotLayout("Seed Share Drop Over Time", "Time (s)", "Seed Share (%)"), { displayModeBar: false, responsive: true });

    const nodes = Object.values(snap?.nodes || {}).filter((n) => n.node.startsWith("l")).sort((a, b) => a.node.localeCompare(b.node));
    Plotly.react("chart-peer-rates", [{
      x: nodes.map((n) => n.node),
      y: nodes.map((n) => (n.down_rate_bps || 0) / 1e6),
      type: "bar",
      marker: { color: "#22d3ee" },
      name: "Download Mbps",
    }], plotLayout("Current Per-Peer Download Rate", "Peer", "Mbps"), { displayModeBar: false, responsive: true });
  };

  unsub = store.subscribe((k, p) => { if (k === "snapshot") render(p); });
  if (store.snapshot) render(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
