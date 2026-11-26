import { drawChunkHeatmap } from "../components/heatmap.js";
import { plotLayout } from "../components/charts.js";

let unsub = null;
let mode = "owned";

export function mount(container, store) {
  container.innerHTML = `
    <div class="card">
      <div class="card-title">
        <span>Chunk Map</span>
        <div>
          <button id="btn-chunk-owned" class="btn btn-primary">Who Has What</button>
          <button id="btn-chunk-source" class="btn">Who Served What</button>
        </div>
      </div>
      <canvas id="chunk-heatmap" style="width:100%;"></canvas>
    </div>
    <div class="card" style="margin-top:16px;">
      <div id="chunk-avail-chart" style="height:240px;"></div>
    </div>
  `;

  document.getElementById("btn-chunk-owned").addEventListener("click", () => {
    mode = "owned";
    if (store.snapshot) render(store.snapshot);
  });
  document.getElementById("btn-chunk-source").addEventListener("click", () => {
    mode = "source";
    if (store.snapshot) render(store.snapshot);
  });

  const render = (snap) => {
    const numChunks = snap?.run_meta?.num_chunks || 0;
    if (!numChunks) return;
    drawChunkHeatmap(document.getElementById("chunk-heatmap"), snap.nodes, numChunks, mode, snap.chunk_sources || {});

    const counts = new Array(numChunks).fill(0);
    for (const n of Object.values(snap.nodes || {})) {
      const hex = n.bitfield_hex || "";
      for (let c = 0; c < numChunks; c++) {
        const bi = Math.floor(c / 8) * 2;
        const bv = bi + 1 < hex.length ? parseInt(hex.slice(bi, bi + 2), 16) : 0;
        if (bv & (1 << (7 - (c % 8)))) counts[c]++;
      }
    }
    Plotly.react("chunk-avail-chart", [{
      x: counts.map((_, i) => i),
      y: counts,
      type: "bar",
      marker: { color: counts.map((v) => (v <= 2 ? "#f59e0b" : "#22d3ee")) },
    }], plotLayout("Chunk Availability (Rarest Highlighted Amber)", "Chunk Index", "Replicas"), { displayModeBar: false, responsive: true });
  };

  unsub = store.subscribe((kind, payload) => {
    if (kind === "snapshot") render(payload);
  });
  if (store.snapshot) render(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
