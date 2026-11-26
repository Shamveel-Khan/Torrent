import { apiGet } from "../api.js";
import { plotLayout } from "../components/charts.js";

export function mount(container) {
  container.innerHTML = `
    <div class="card">
      <div class="card-title">
        <span>Experiment Results</span>
        <div style="display:flex;gap:8px;align-items:center;">
          <select id="res-backend"><option value="all">All Backends</option><option value="mininet">Mininet</option><option value="emulation">Emulation</option></select>
          <select id="res-cond"><option value="base">base</option><option value="rtt100">rtt100</option><option value="rtt200">rtt200</option><option value="loss2">loss2</option><option value="loss5">loss5</option></select>
        </div>
      </div>
      <div class="grid-2">
        <div id="res-time-n" style="height:280px;"></div>
        <div id="res-seed-share" style="height:280px;"></div>
      </div>
    </div>
    <div class="card" style="margin-top:16px;">
      <div class="card-title">Recorded Runs (runs.csv)</div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Run ID</th><th>Backend</th><th>Mode</th><th>N</th><th>Cond</th><th>Size</th><th>Time (s)</th><th>Seed Share</th><th>Hash Fail</th></tr></thead>
          <tbody id="res-tbody"></tbody>
        </table>
      </div>
    </div>
  `;

  let cached = null;
  const draw = () => {
    if (!cached) return;
    const bFilter = document.getElementById("res-backend").value;
    const cFilter = document.getElementById("res-cond").value;
    const rows = (cached.runs || []).filter((r) => bFilter === "all" || r.backend === bFilter);

    document.getElementById("res-tbody").innerHTML = rows.slice().reverse().map((r) => `
      <tr>
        <td class="mono">${r.run_id}</td>
        <td><span class="badge ${r.backend === "mininet" ? "badge-green" : "badge-amber"}">${r.backend}</span></td>
        <td>${r.mode}</td><td>${r.n}</td><td>${r.cond}</td><td>${r.file_mb} MB</td>
        <td class="mono">${r.dist_time_s}</td><td class="mono">${(r.seed_share * 100).toFixed(1)}%</td><td class="mono">${r.hash_fail}</td>
      </tr>
    `).join("");

    const condRows = rows.filter((r) => r.cond === cFilter);
    const groupByN = (mode) => {
      const m = {};
      condRows.filter((r) => r.mode === mode).forEach((r) => { (m[r.n] ||= []).push(r.dist_time_s); });
      const ns = Object.keys(m).map(Number).sort((a, b) => a - b);
      const mean = ns.map((n) => m[n].reduce((a, b) => a + b, 0) / m[n].length);
      return { ns, mean };
    };
    const p2p = groupByN("p2p");
    const cs = groupByN("cs");

    Plotly.react("res-time-n", [
      { x: p2p.ns, y: p2p.mean, name: "P2P", mode: "lines+markers", line: { color: "#22d3ee" } },
      { x: cs.ns, y: cs.mean, name: "Client-Server", mode: "lines+markers", line: { color: "#f59e0b" } },
    ], plotLayout(`Distribution Time vs N (${cFilter})`, "Peers (N)", "Time (s)"), { displayModeBar: false, responsive: true });

    const p2pShare = {};
    condRows.filter((r) => r.mode === "p2p").forEach((r) => { (p2pShare[r.n] ||= []).push(r.seed_share * 100); });
    const sNs = Object.keys(p2pShare).map(Number).sort((a, b) => a - b);
    Plotly.react("res-seed-share", [{
      x: sNs,
      y: sNs.map((n) => p2pShare[n].reduce((a, b) => a + b, 0) / p2pShare[n].length),
      type: "bar",
      marker: { color: "#a78bfa" },
      name: "Seed Share %",
    }], plotLayout(`Seed Share vs N (${cFilter})`, "Peers (N)", "Seed Share (%)"), { displayModeBar: false, responsive: true });
  };

  document.getElementById("res-backend").addEventListener("change", draw);
  document.getElementById("res-cond").addEventListener("change", draw);
  apiGet("/api/results").then((data) => { cached = data; draw(); });
}

export function unmount() {}
