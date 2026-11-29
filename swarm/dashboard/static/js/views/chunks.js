// Precision Signal Lab — Piece & Bitfield Matrix (/chunks)
import { plotLayout, readCssVar } from "../components/charts.js";
import { drawChunkHeatmap } from "../components/heatmap.js";
import { icon } from "../components/icons.js";

let unsub = null;
let mode = "owned";

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });
  const hasRun = !!(store.snapshot && store.snapshot.run_id);

  container.innerHTML = `
    <div class="chunks-workbench">
      <div class="instrument-bar">
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
          <span class="mono" style="font-size:12.5px;font-weight:700;">PIECE &amp; BITFIELD WATERFALL</span>
          <span id="chunks-meta" class="badge badge-cyan" style="display:${hasRun ? "inline-flex" : "none"}"></span>
        </div>
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
          <div class="segmented-group" id="chunk-mode-group">
            <button type="button" class="segmented-btn active" data-mode="owned">Piece Ownership</button>
            <button type="button" class="segmented-btn" data-mode="source">Source Attribution</button>
          </div>
        </div>
      </div>

      <!-- Top Matrix Pane -->
      <div class="card" style="position:relative;margin-bottom:16px;">
        <div id="chunks-legend" class="mono small-text" style="display:${hasRun ? "flex" : "none"};gap:16px;flex-wrap:wrap;margin-bottom:10px;align-items:center;justify-content:space-between;">
          <div style="display:flex;gap:14px;flex-wrap:wrap;">
            <span><i class="leg-sq" style="background:var(--sig-emerald);"></i> Seed</span>
            <span><i class="leg-sq" style="background:var(--sig-teal);"></i> Leecher Verified</span>
            <span><i class="leg-sq" style="background:var(--bg-sunken);border:1px solid var(--border-hair);"></i> Missing</span>
          </div>
          <span id="chunk-hover-hud" class="mono" style="color:var(--sig-teal);">Hover matrix cell to inspect chunk</span>
        </div>

        <div id="chunks-no-run" class="empty-state" style="${hasRun ? "display:none" : ""}">
          <div class="eyebrow" style="justify-content:center;">${icon("grid", 14)}<span>NO ACTIVE BITFIELD</span></div>
          <p>Start a run to observe 256 KiB chunk propagation across peers in real time.</p>
          <a href="/control" data-nav="/control" class="btn btn-primary" style="margin-top:10px;">Open Run Control</a>
        </div>

        <div style="position:relative;">
          <canvas id="chunk-heatmap" style="width:100%;display:block;cursor:crosshair;"></canvas>
        </div>
      </div>

      <!-- Bottom Availability Spectrum + Strategy Strip -->
      <div class="card">
        <div class="card-title">
          <span>Chunk Availability Spectrum (Rarest-First Detection)</span>
          <span class="mono small-text">Strategy: Random-First (4) → Rarest-First · Pipeline Depth 5</span>
        </div>
        <div id="chunk-avail-chart" style="height:240px;"></div>
      </div>
    </div>
  `;

  container.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  document.getElementById("chunk-mode-group").querySelectorAll(".segmented-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("chunk-mode-group").querySelectorAll(".segmented-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      mode = btn.dataset.mode;
      if (store.snapshot) render(store.snapshot);
    });
  });

  const onHover = (info) => {
    const hud = document.getElementById("chunk-hover-hud");
    if (!hud) return;
    if (!info) {
      hud.textContent = "Hover matrix cell to inspect chunk";
      return;
    }
    const status = info.has
      ? `VERIFIED${info.source ? ` · served by ${info.source}` : ""}`
      : "MISSING";
    hud.textContent = `${info.node} · Chunk #${info.chunk} · ${status} · ${info.replicas} replicas`;
  };

  const render = (snap) => {
    const numChunks = snap?.run_meta?.num_chunks || 0;
    const noRun = document.getElementById("chunks-no-run");
    const legend = document.getElementById("chunks-legend");
    const metaEl = document.getElementById("chunks-meta");

    if (!snap?.run_id) {
      if (noRun) noRun.style.display = "";
      if (legend) legend.style.display = "none";
      if (metaEl) metaEl.style.display = "none";
      return;
    }
    if (noRun) noRun.style.display = "none";
    if (legend) legend.style.display = "flex";
    if (metaEl) {
      metaEl.style.display = "inline-flex";
      metaEl.textContent = `${numChunks} chunks · ${mode === "owned" ? "OWNERSHIP" : "ATTRIBUTION"}`;
    }

    if (!numChunks) return;
    drawChunkHeatmap(document.getElementById("chunk-heatmap"), snap.nodes, numChunks, mode, snap.chunk_sources || {}, onHover);

    const counts = new Array(numChunks).fill(0);
    for (const n of Object.values(snap.nodes || {})) {
      const hex = n.bitfield_hex || "";
      for (let c = 0; c < numChunks; c++) {
        const bi = Math.floor(c / 8) * 2;
        const bv = bi + 1 < hex.length ? parseInt(hex.slice(bi, bi + 2), 16) : 0;
        if (bv & (1 << (7 - (c % 8)))) counts[c]++;
      }
    }

    const sigAmber = readCssVar("--sig-amber", "#f59e0b");
    const sigTeal = readCssVar("--sig-teal", "#2dd4bf");

    Plotly.react("chunk-avail-chart", [{
      x: counts.map((_, i) => i),
      y: counts,
      type: "bar",
      marker: { color: counts.map((v) => (v <= 2 ? sigAmber : sigTeal)) },
      name: "Replicas",
    }], plotLayout("", "Chunk Index", "Replicas"), { displayModeBar: false, responsive: true });
  };

  unsub = store.subscribe((kind, payload) => {
    if (kind === "snapshot" || kind === "theme") render(store.snapshot || payload);
  });
  if (store.snapshot) render(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
