// Precision Signal Lab — Benchmark Notebook & Run Replay (/results)
import { apiGet } from "../api.js";
import { plotLayout, readCssVar } from "../components/charts.js";
import { icon } from "../components/icons.js";

let unsub = null;

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });

  container.innerHTML = `
    <div class="results-workbench">
      <!-- Summary Delta Banner -->
      <div class="kpi-ledger" style="margin-bottom:16px;">
        <div class="ledger-cell">
          <div class="spec-item-label">Recorded Runs</div>
          <div id="res-total-runs" class="ledger-val">0</div>
        </div>
        <div class="ledger-cell">
          <div class="spec-item-label">Latest P2P Time</div>
          <div id="res-latest-p2p" class="ledger-val" style="color:var(--sig-teal);">—</div>
        </div>
        <div class="ledger-cell">
          <div class="spec-item-label">Latest CS Time</div>
          <div id="res-latest-cs" class="ledger-val" style="color:var(--sig-amber);">—</div>
        </div>
        <div class="ledger-cell">
          <div class="spec-item-label">P2P Seed Share</div>
          <div id="res-latest-share" class="ledger-val" style="color:var(--sig-emerald);">—</div>
        </div>
      </div>

      <!-- Charts & Filter Bar -->
      <div class="card" style="margin-bottom:16px;">
        <div class="card-title">
          <span>Measured vs Kurose-Ross Theory</span>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <select id="res-size" class="inline-select">
              <option value="10">10 MB (Quick)</option>
              <option value="50">50 MB (Full)</option>
            </select>
            <select id="res-backend" class="inline-select">
              <option value="all">All Backends</option>
              <option value="mininet">Mininet</option>
              <option value="emulation">Emulation</option>
            </select>
            <select id="res-cond" class="inline-select">
              <option value="base">base</option>
              <option value="rtt100">rtt100</option>
              <option value="rtt200">rtt200</option>
              <option value="loss2">loss2</option>
              <option value="loss5">loss5</option>
            </select>
          </div>
        </div>
        <div class="grid-2">
          <div id="res-time-n" style="height:290px;"></div>
          <div id="res-seed-share" style="height:290px;"></div>
        </div>
      </div>

      <!-- Theory Reference Table -->
      <div class="card" style="margin-bottom:16px;">
        <div class="card-title">
          <span>Analytical Bounds Table</span>
          <span id="theory-size-label" class="mono small-text">10 MB payload</span>
        </div>
        <div id="theory-table-wrap" class="table-wrap"></div>
      </div>

      <!-- Runs CSV Ledger + Replay Split -->
      <div class="results-ledger-split" id="results-ledger-split">
        <div class="card">
          <div class="card-title">
            <span>Recorded Runs (results/runs.csv)</span>
            <span class="mono small-text">Click any row to replay telemetry</span>
          </div>
          <div id="res-empty" class="empty-state" style="display:none;">
            <p>No benchmark runs recorded yet.</p>
            <a href="/control" data-nav="/control" class="btn btn-primary" style="margin-top:8px;">Open Run Control</a>
          </div>
          <div class="table-wrap" id="runs-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Run ID</th><th>Backend</th><th>Mode</th><th>N</th><th>Cond</th>
                  <th>Size</th><th>Time (s)</th><th>Theory (s)</th><th>Ratio</th><th>Seed Share</th><th>Hash Fail</th>
                </tr>
              </thead>
              <tbody id="res-tbody"></tbody>
            </table>
          </div>
        </div>

        <!-- Historical Run Replay Drawer -->
        <aside id="replay-drawer" class="card hidden">
          <div class="card-title">
            <span id="replay-title" class="mono">Run Replay</span>
            <button id="replay-close" class="btn btn-ghost" style="padding:3px 7px;">${icon("x", 14)}</button>
          </div>
          <div id="replay-body" class="small-text">Select a run to load telemetry.</div>
          <div id="replay-chart" style="height:210px;margin-top:12px;"></div>
        </aside>
      </div>
    </div>
  `;

  container.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  let cached = null;

  document.getElementById("replay-close").addEventListener("click", () => {
    document.getElementById("replay-drawer").classList.add("hidden");
    document.getElementById("results-ledger-split").classList.remove("with-replay");
  });

  async function openReplay(runId) {
    const drawer = document.getElementById("replay-drawer");
    const split = document.getElementById("results-ledger-split");
    const body = document.getElementById("replay-body");
    document.getElementById("replay-title").textContent = runId;
    drawer.classList.remove("hidden");
    split.classList.add("with-replay");
    body.innerHTML = `<div class="mono small-text">Loading telemetry for ${runId}…</div>`;

    try {
      const [detail, records] = await Promise.all([
        apiGet(`/api/runs/${encodeURIComponent(runId)}`),
        apiGet(`/api/runs/${encodeURIComponent(runId)}/telemetry`),
      ]);
      const meta = detail.meta || {};
      const sum = detail.summary || {};
      body.innerHTML = `
        <div class="drawer-kv mono" style="margin-bottom:10px;">
          <div><span>Mode / N</span><b>${(meta.mode || "?").toUpperCase()} · N=${meta.n ?? "?"}</b></div>
          <div><span>Condition</span><b>${meta.cond || "?"} (RTT ${meta.rtt_ms ?? "?"}ms, Loss ${meta.loss_pct ?? 0}%)</b></div>
          <div><span>Dist Time</span><b>${sum.dist_time_s ?? "—"} s</b></div>
          <div><span>Seed Share</span><b>${sum.seed_share !== undefined ? (sum.seed_share * 100).toFixed(1) + "%" : "—"}</b></div>
          <div><span>Telemetry Events</span><b>${records.length} JSONL records</b></div>
        </div>
      `;

      // Reconstruct aggregate download Mbps timeline from state records
      const t0 = meta.t0 || (records[0]?.t ?? 0);
      const buckets = {};
      for (const r of records) {
        if (r.kind !== "state" || r.node === "seed" || r.node === "tracker") continue;
        const sec = Math.round((r.t - t0) * 2) / 2;
        buckets[sec] = (buckets[sec] || 0) + (r.down_rate_bps || 0) / 1e6;
      }
      const xs = Object.keys(buckets).map(Number).sort((a, b) => a - b);
      const ys = xs.map((x) => Number(buckets[x].toFixed(2)));
      const sigTeal = readCssVar("--sig-teal", "#2dd4bf");

      Plotly.react("replay-chart", [
        { x: xs, y: ys, name: "Aggregate Download", fill: "tozeroy", line: { color: sigTeal, width: 2 } },
      ], plotLayout("Reconstructed Throughput", "Elapsed (s)", "Mbps"), { displayModeBar: false, responsive: true });
    } catch (e) {
      body.innerHTML = `<div class="small-text" style="color:var(--sig-coral);">Telemetry unavailable for ${runId} (${e.message}).</div>`;
      Plotly.purge("replay-chart");
    }
  }

  const drawTheoryTable = (theory, sizeKey) => {
    const wrap = document.getElementById("theory-table-wrap");
    const label = document.getElementById("theory-size-label");
    if (label) label.textContent = `${sizeKey} MB payload`;
    const bucket = theory?.[sizeKey] || {};
    const ns = Object.keys(bucket).map(Number).sort((a, b) => a - b);
    if (!ns.length) {
      wrap.innerHTML = "<p class='small-text'>No theoretical predictions for this file size.</p>";
      return;
    }
    wrap.innerHTML = `
      <table>
        <thead><tr><th>Peers (N)</th><th>P2P Theory (s)</th><th>CS Theory (s)</th><th>P2P Speedup</th></tr></thead>
        <tbody>
          ${ns.map((n) => {
            const p = bucket[n]?.p2p;
            const c = bucket[n]?.cs;
            const adv = (p && c) ? `${(c / p).toFixed(2)}×` : "—";
            return `<tr><td class="mono">${n}</td><td class="mono">${p ?? "—"}</td><td class="mono">${c ?? "—"}</td><td class="mono" style="color:var(--sig-emerald);font-weight:600;">${adv}</td></tr>`;
          }).join("")}
        </tbody>
      </table>`;
  };

  const draw = () => {
    if (!cached) return;
    const sizeKey = document.getElementById("res-size").value;
    const sizeNum = Number(sizeKey);
    const bFilter = document.getElementById("res-backend").value;
    const cFilter = document.getElementById("res-cond").value;
    const allRuns = cached.runs || [];
    const rows = allRuns.filter((r) => bFilter === "all" || r.backend === bFilter);

    // KPI summary
    document.getElementById("res-total-runs").textContent = String(allRuns.length);
    const lastP2p = allRuns.slice().reverse().find((r) => r.mode === "p2p");
    const lastCs = allRuns.slice().reverse().find((r) => r.mode === "cs");
    document.getElementById("res-latest-p2p").textContent = lastP2p ? `${lastP2p.dist_time_s} s` : "—";
    document.getElementById("res-latest-cs").textContent = lastCs ? `${lastCs.dist_time_s} s` : "—";
    document.getElementById("res-latest-share").textContent = lastP2p ? `${(lastP2p.seed_share * 100).toFixed(1)}%` : "—";

    const theory = cached.theory || {};
    drawTheoryTable(theory, sizeKey);

    const wrap = document.getElementById("runs-table-wrap");
    const emptyEl = document.getElementById("res-empty");
    if (rows.length === 0) {
      emptyEl.style.display = "block";
      wrap.style.display = "none";
    } else {
      emptyEl.style.display = "none";
      wrap.style.display = "";
      document.getElementById("res-tbody").innerHTML = rows.slice().reverse().map((r) => {
        const thVal = theory[String(r.file_mb)]?.[String(r.n)]?.[r.mode];
        const ratio = thVal ? (r.dist_time_s / thVal).toFixed(2) : "—";
        const ratioCol = thVal ? (r.dist_time_s / thVal <= 1.5 ? "var(--sig-emerald)" : "var(--sig-amber)") : "";
        return `
          <tr data-run="${r.run_id}" style="cursor:pointer;">
            <td class="mono" style="font-size:11.5px;">${r.run_id}</td>
            <td><span class="badge ${r.backend === "mininet" ? "badge-green" : "badge-amber"}">${r.backend}</span></td>
            <td><span class="badge ${r.mode === "p2p" ? "badge-cyan" : "badge-violet"}">${r.mode.toUpperCase()}</span></td>
            <td class="mono">${r.n}</td>
            <td class="mono">${r.cond}</td>
            <td class="mono">${r.file_mb} MB</td>
            <td class="mono">${r.dist_time_s}</td>
            <td class="mono">${thVal ?? "—"}</td>
            <td class="mono" style="color:${ratioCol};">${ratio}</td>
            <td class="mono">${(r.seed_share * 100).toFixed(1)}%</td>
            <td class="mono" style="color:${r.hash_fail > 0 ? "var(--sig-coral)" : "inherit"};">${r.hash_fail}</td>
          </tr>`;
      }).join("");

      document.getElementById("res-tbody").querySelectorAll("tr[data-run]").forEach((tr) => {
        tr.addEventListener("click", () => openReplay(tr.dataset.run));
      });
    }

    const condRows = rows.filter((r) => r.cond === cFilter && Number(r.file_mb) === sizeNum);
    const groupByN = (mode) => {
      const m = {};
      condRows.filter((r) => r.mode === mode).forEach((r) => { (m[r.n] ||= []).push(r.dist_time_s); });
      const ns = Object.keys(m).map(Number).sort((a, b) => a - b);
      const mean = ns.map((n) => m[n].reduce((a, b) => a + b, 0) / m[n].length);
      return { ns, mean };
    };
    const p2p = groupByN("p2p");
    const cs = groupByN("cs");

    const thBucket = theory[sizeKey] || {};
    const thNs = Object.keys(thBucket).map(Number).sort((a, b) => a - b);
    const sigTeal = readCssVar("--sig-teal", "#2dd4bf");
    const sigAmber = readCssVar("--sig-amber", "#f59e0b");
    const sigIndigo = readCssVar("--sig-indigo", "#818cf8");

    Plotly.react("res-time-n", [
      { x: p2p.ns, y: p2p.mean, name: "P2P (measured)", mode: "lines+markers", line: { color: sigTeal, width: 2.5 } },
      { x: cs.ns, y: cs.mean, name: "CS (measured)", mode: "lines+markers", line: { color: sigAmber, width: 2.5 } },
      { x: thNs, y: thNs.map((n) => thBucket[n]?.p2p), name: "P2P (theory)", mode: "lines", line: { color: sigTeal, dash: "dash", width: 1.5 } },
      { x: thNs, y: thNs.map((n) => thBucket[n]?.cs), name: "CS (theory)", mode: "lines", line: { color: sigAmber, dash: "dash", width: 1.5 } },
    ], plotLayout(`Distribution Time vs N (${sizeKey} MB, ${cFilter})`, "Peers (N)", "Time (s)"), { displayModeBar: false, responsive: true });

    const p2pShare = {};
    condRows.filter((r) => r.mode === "p2p").forEach((r) => { (p2pShare[r.n] ||= []).push(r.seed_share * 100); });
    const sNs = Object.keys(p2pShare).map(Number).sort((a, b) => a - b);
    Plotly.react("res-seed-share", [{
      x: sNs,
      y: sNs.map((n) => p2pShare[n].reduce((a, b) => a + b, 0) / p2pShare[n].length),
      type: "bar",
      marker: { color: sigIndigo },
      name: "Seed Share %",
    }], plotLayout(`P2P Seed Share vs N (${sizeKey} MB, ${cFilter})`, "Peers (N)", "Seed Share (%)"), { displayModeBar: false, responsive: true });
  };

  document.getElementById("res-size").addEventListener("change", draw);
  document.getElementById("res-backend").addEventListener("change", draw);
  document.getElementById("res-cond").addEventListener("change", draw);

  unsub = store.subscribe((k) => { if (k === "theme") draw(); });

  apiGet("/api/results").then((data) => {
    cached = data;
    draw();
  }).catch(() => {
    document.getElementById("res-empty").style.display = "block";
    document.getElementById("runs-table-wrap").style.display = "none";
  });
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
