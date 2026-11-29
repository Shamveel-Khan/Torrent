// Precision Signal Lab — Throughput & Economics Telemetry (/metrics)
import { plotLayout, readCssVar } from "../components/charts.js";
import { icon } from "../components/icons.js";

let unsub = null;

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });
  const hasRun = !!(store.snapshot && store.snapshot.run_id);

  container.innerHTML = `
    <!-- Hairline KPI Ledger Strip -->
    <div class="kpi-ledger" style="margin-bottom:16px;">
      <div class="ledger-cell">
        <div class="spec-item-label">Seed Share</div>
        <div id="m-seed-share" class="ledger-val">—</div>
      </div>
      <div class="ledger-cell">
        <div class="spec-item-label">Agg Throughput</div>
        <div id="m-agg-rate" class="ledger-val" style="color:var(--sig-teal);">0.0 Mbps</div>
      </div>
      <div class="ledger-cell">
        <div class="spec-item-label">Completed Peers</div>
        <div id="m-completed" class="ledger-val" style="color:var(--sig-emerald);">0 / 0</div>
      </div>
      <div class="ledger-cell">
        <div class="spec-item-label">Hash Failures</div>
        <div id="m-hash-fail" class="ledger-val" style="color:var(--sig-coral);">0</div>
      </div>
      <div class="ledger-cell">
        <div class="spec-item-label">Re-requests</div>
        <div id="m-rereq" class="ledger-val" style="color:var(--sig-amber);">0</div>
      </div>
    </div>

    <div id="metrics-no-run" class="empty-state card" style="${hasRun ? "display:none" : "margin-bottom:16px;"}">
      <div class="eyebrow" style="justify-content:center;">${icon("chart", 14)}<span>AWAITING TELEMETRY</span></div>
      <p>Start a run to stream live seed-share decay, peer upload assist, and completion race metrics.</p>
      <a href="/control" data-nav="/control" class="btn btn-primary" style="margin-top:8px;">Open Run Control</a>
    </div>

    <!-- 65 / 35 Asymmetric Split -->
    <div class="metrics-split" id="metrics-body" style="${hasRun ? "" : "opacity:0.35;pointer-events:none;"}">
      <div style="display:flex;flex-direction:column;gap:16px;min-width:0;">
        <div class="card"><div id="chart-upload-contrib" style="height:260px;"></div></div>
        <div class="card"><div id="chart-seed-share" style="height:250px;"></div></div>
      </div>

      <!-- Live Peer Race Leaderboard -->
      <div class="card" style="display:flex;flex-direction:column;">
        <div class="card-title">
          <span>Peer Completion Race</span>
          <span id="race-sub" class="mono small-text">0 peers</span>
        </div>
        <div id="peer-race-list" class="race-list"></div>
      </div>
    </div>
  `;

  container.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  const render = (snap) => {
    if (!snap) return;
    const noRun = document.getElementById("metrics-no-run");
    const body = document.getElementById("metrics-body");
    if (!snap.run_id) {
      if (noRun) noRun.style.display = "";
      if (body) { body.style.opacity = "0.35"; body.style.pointerEvents = "none"; }
      return;
    }
    if (noRun) noRun.style.display = "none";
    if (body) { body.style.opacity = "1"; body.style.pointerEvents = ""; }

    const s = snap.series || [];
    const t = s.map((p) => p.t_rel);
    const last = s[s.length - 1];
    const nodes = Object.values(snap.nodes || {});
    const leechers = nodes.filter((n) => n.node.startsWith("l"));
    const doneCount = leechers.filter((n) => n.completed_at).length;

    if (last) {
      document.getElementById("m-seed-share").textContent = `${(last.seed_share * 100).toFixed(1)}%`;
      document.getElementById("m-agg-rate").textContent = `${(last.agg_down_mbps || 0).toFixed(1)} Mbps`;
      document.getElementById("m-hash-fail").textContent = `${last.hash_fail}`;
      document.getElementById("m-rereq").textContent = `${last.rerequests}`;
    }
    document.getElementById("m-completed").textContent = `${doneCount} / ${leechers.length}`;

    const sigIndigo = readCssVar("--sig-indigo", "#818cf8");
    const sigTeal = readCssVar("--sig-teal", "#2dd4bf");
    const sigAmber = readCssVar("--sig-amber", "#f59e0b");

    Plotly.react("chart-upload-contrib", [
      { x: t, y: s.map((p) => p.seed_up_mbps), name: "Seed Upload", stackgroup: "one", line: { color: sigIndigo } },
      { x: t, y: s.map((p) => p.leecher_up_mbps), name: "Leecher Assist", stackgroup: "one", line: { color: sigTeal } },
    ], plotLayout("Upload Contribution (Seed vs Peer-Assist)", "Time (s)", "Mbps"), { displayModeBar: false, responsive: true });

    Plotly.react("chart-seed-share", [
      { x: t, y: s.map((p) => p.seed_share * 100), name: "Seed Share %", line: { color: sigAmber, width: 2.2 } },
    ], plotLayout("Seed Share Decay Over Time", "Time (s)", "Seed Share (%)"), { displayModeBar: false, responsive: true });

    // Peer Completion Race Leaderboard
    const sorted = leechers.slice().sort((a, b) => {
      const pa = a.num_chunks ? a.have_count / a.num_chunks : 0;
      const pb = b.num_chunks ? b.have_count / b.num_chunks : 0;
      if (pb !== pa) return pb - pa;
      return (b.down_rate_bps || 0) - (a.down_rate_bps || 0);
    });

    document.getElementById("race-sub").textContent = `${sorted.length} peers`;
    document.getElementById("peer-race-list").innerHTML = sorted.map((n) => {
      const pct = n.num_chunks ? Math.min(100, (n.have_count / n.num_chunks) * 100) : 0;
      const barColor = n.killed ? "var(--sig-coral)" : n.completed_at ? "var(--sig-emerald)" : "var(--sig-teal)";
      const tag = n.killed
        ? `<span class="badge badge-red">KILLED</span>`
        : n.completed_at
          ? `<span class="badge badge-green">SEEDING</span>`
          : `<span class="mono small-text">↓${((n.down_rate_bps || 0) / 1e6).toFixed(1)} ↑${((n.up_rate_bps || 0) / 1e6).toFixed(1)}</span>`;
      return `
        <div class="race-row">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <span class="mono" style="font-weight:600;font-size:12px;">${n.node} <span class="small-text">(${n.group})</span></span>
            <div style="display:flex;align-items:center;gap:8px;">
              ${tag}
              <span class="mono" style="font-size:11.5px;min-width:44px;text-align:right;">${pct.toFixed(0)}%</span>
            </div>
          </div>
          <div class="progress-track"><div class="progress-fill" style="width:${pct}%;background:${barColor};"></div></div>
        </div>
      `;
    }).join("");
  };

  unsub = store.subscribe((k, p) => {
    if (k === "snapshot" || k === "theme") render(store.snapshot || p);
  });
  render(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
