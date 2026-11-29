// Precision Signal Lab — HiDPI Interactive Chunk Bitfield Matrix
import { readCssVar } from "./charts.js";

const PEER_PALETTE = ["#2dd4bf", "#818cf8", "#22c55e", "#f59e0b", "#60a5fa", "#f472b6", "#fb7185", "#a78bfa"];

export function drawChunkHeatmap(canvas, nodes, numChunks, mode = "owned", chunkSources = {}, onHover = null) {
  if (!canvas || !numChunks) return;
  const ctx = canvas.getContext("2d");
  const sorted = Object.values(nodes || {}).sort((a, b) => a.node.localeCompare(b.node));
  const dpr = window.devicePixelRatio || 1;
  const rowH = 24;
  const labelW = 68;
  const padTop = 10;
  const w = Math.max(canvas.clientWidth || 760, 320);
  const h = Math.max(120, sorted.length * rowH + padTop * 2);

  canvas.width = Math.floor(w * dpr);
  canvas.height = Math.floor(h * dpr);
  canvas.style.height = `${h}px`;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

  ctx.clearRect(0, 0, w, h);

  const inkSecondary = readCssVar("--ink-secondary", "#9ba3b0");
  const sigTeal = readCssVar("--sig-teal", "#2dd4bf");
  const sigEmerald = readCssVar("--sig-emerald", "#22c55e");
  const sigCoral = readCssVar("--sig-coral", "#ef4444");
  const bgSunken = readCssVar("--bg-sunken", "#08090c");
  const borderHair = readCssVar("--border-hair", "#1f242d");

  const cellW = Math.max(2, (w - labelW - 12) / numChunks);

  const peerColors = {};
  sorted.forEach((n, i) => { peerColors[n.node] = PEER_PALETTE[i % PEER_PALETTE.length]; });

  // Precompute replica counts for hover info
  const replicas = new Array(numChunks).fill(0);
  sorted.forEach((n) => {
    const hex = n.bitfield_hex || "";
    for (let c = 0; c < numChunks; c++) {
      const bi = Math.floor(c / 8) * 2;
      const bv = bi + 1 < hex.length ? parseInt(hex.slice(bi, bi + 2), 16) : 0;
      if (bv & (1 << (7 - (c % 8)))) replicas[c]++;
    }
  });

  sorted.forEach((n, r) => {
    const y = padTop + r * rowH;
    ctx.fillStyle = n.killed ? sigCoral : inkSecondary;
    ctx.font = "600 11.5px ui-monospace, monospace";
    ctx.fillText(n.node, 8, y + 15);

    const hex = n.bitfield_hex || "";
    const srcs = chunkSources[n.node] || {};
    for (let c = 0; c < numChunks; c++) {
      const byteIdx = Math.floor(c / 8) * 2;
      const byteVal = byteIdx + 1 < hex.length ? parseInt(hex.slice(byteIdx, byteIdx + 2), 16) : 0;
      const has = (byteVal & (1 << (7 - (c % 8)))) !== 0;

      if (has) {
        if (mode === "source" && srcs[c]) {
          ctx.fillStyle = peerColors[srcs[c]] || sigTeal;
        } else {
          ctx.fillStyle = n.role === "seed" ? sigEmerald : sigTeal;
        }
      } else {
        ctx.fillStyle = bgSunken;
      }
      const x = labelW + c * cellW;
      const cw = Math.max(1.5, cellW - 0.8);
      ctx.fillRect(x, y + 3, cw, rowH - 7);
      if (!has) {
        ctx.strokeStyle = borderHair;
        ctx.lineWidth = 0.5;
        ctx.strokeRect(x, y + 3, cw, rowH - 7);
      }
    }
  });

  if (onHover && !canvas._hoverBound) {
    canvas._hoverBound = true;
    canvas.addEventListener("mousemove", (ev) => {
      const meta = canvas._hoverMeta;
      if (!meta) return;
      const rect = canvas.getBoundingClientRect();
      const mx = ev.clientX - rect.left;
      const my = ev.clientY - rect.top;
      const row = Math.floor((my - padTop) / rowH);
      const col = Math.floor((mx - labelW) / meta.cellW);
      if (row < 0 || row >= meta.sorted.length || col < 0 || col >= meta.numChunks) {
        meta.onHover(null);
        return;
      }
      const n = meta.sorted[row];
      const hex = n.bitfield_hex || "";
      const bi = Math.floor(col / 8) * 2;
      const bv = bi + 1 < hex.length ? parseInt(hex.slice(bi, bi + 2), 16) : 0;
      const has = (bv & (1 << (7 - (col % 8)))) !== 0;
      const src = (meta.chunkSources[n.node] || {})[col] || (n.role === "seed" ? "origin" : null);
      meta.onHover({
        node: n.node,
        role: n.role,
        chunk: col,
        has,
        source: src,
        replicas: meta.replicas[col] || 0,
        x: mx,
        y: my,
      });
    });
    canvas.addEventListener("mouseleave", () => {
      if (canvas._hoverMeta?.onHover) canvas._hoverMeta.onHover(null);
    });
  }
  canvas._hoverMeta = { sorted, numChunks, cellW, chunkSources, replicas, onHover };
}
