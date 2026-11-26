// Canvas chunk heatmap: rows = nodes, columns = chunks
export function drawChunkHeatmap(canvas, nodes, numChunks, mode = "owned", chunkSources = {}) {
  if (!canvas || !numChunks) return;
  const ctx = canvas.getContext("2d");
  const sorted = Object.values(nodes || {}).sort((a, b) => a.node.localeCompare(b.node));
  const rowH = 22;
  const labelW = 64;
  const w = canvas.clientWidth || 800;
  const h = Math.max(120, sorted.length * rowH + 24);
  canvas.width = w;
  canvas.height = h;

  ctx.clearRect(0, 0, w, h);
  const cellW = Math.max(2, (w - labelW - 10) / numChunks);

  const peerColors = {};
  const palette = ["#22d3ee", "#a78bfa", "#34d399", "#f59e0b", "#60a5fa", "#f472b6", "#fb7185", "#c084fc"];
  sorted.forEach((n, i) => { peerColors[n.node] = palette[i % palette.length]; });

  sorted.forEach((n, r) => {
    const y = r * rowH + 8;
    ctx.fillStyle = "#94a3b8";
    ctx.font = "12px monospace";
    ctx.fillText(n.node, 6, y + 14);

    const hex = n.bitfield_hex || "";
    const srcs = chunkSources[n.node] || {};
    for (let c = 0; c < numChunks; c++) {
      const byteIdx = Math.floor(c / 8) * 2;
      const byteVal = byteIdx + 1 < hex.length ? parseInt(hex.slice(byteIdx, byteIdx + 2), 16) : 0;
      const has = (byteVal & (1 << (7 - (c % 8)))) !== 0;

      if (has) {
        if (mode === "source" && srcs[c]) {
          ctx.fillStyle = peerColors[srcs[c]] || "#22d3ee";
        } else {
          ctx.fillStyle = n.role === "seed" ? "#34d399" : "#22d3ee";
        }
      } else {
        ctx.fillStyle = "rgba(148, 163, 184, 0.14)";
      }
      ctx.fillRect(labelW + c * cellW, y + 2, Math.max(1.5, cellW - 0.8), rowH - 6);
    }
  });
}
