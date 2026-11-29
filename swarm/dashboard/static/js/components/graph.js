// Precision Signal Lab — D3 v7 Zoomable Clustered Swarm Graph
import { readCssVar } from "./charts.js";

export class SwarmGraph {
  constructor(container, onSelectNode) {
    this.container = container;
    this.onSelectNode = onSelectNode;
    this.filterMode = "all"; // all | active | seeds | faulted
    this.width = Math.max(container.clientWidth || 840, 480);
    this.height = Math.max(container.clientHeight || 440, 340);

    this.svg = d3.select(container).append("svg")
      .attr("width", "100%")
      .attr("height", "100%")
      .attr("viewBox", `0 0 ${this.width} ${this.height}`)
      .style("display", "block");

    this.rootLayer = this.svg.append("g");
    this.clusterLayer = this.rootLayer.append("g");
    this.edgeLayer = this.rootLayer.append("g");
    this.particleLayer = this.rootLayer.append("g");
    this.nodeLayer = this.rootLayer.append("g");

    this.zoom = d3.zoom()
      .scaleExtent([0.6, 2.4])
      .on("zoom", (ev) => this.rootLayer.attr("transform", ev.transform));
    this.svg.call(this.zoom);

    this._drawClusters();

    this.tooltip = d3.select(container).append("div")
      .attr("class", "graph-tooltip")
      .style("position", "absolute")
      .style("pointer-events", "none")
      .style("display", "none");

    this.nodes = [];
    this.edges = [];
    this.particles = [];
    this._lastSnapshot = null;
    this._raf = null;
    this._lastT = performance.now();
    this._reducedMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches || false;

    this._ro = new ResizeObserver(() => this._onResize());
    this._ro.observe(container);
    this._startParticles();
  }

  _onResize() {
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (w > 120 && h > 120) {
      this.width = w;
      this.height = h;
      this.svg.attr("viewBox", `0 0 ${this.width} ${this.height}`);
      this._drawClusters();
      if (this._lastSnapshot) this.update(this._lastSnapshot);
    }
  }

  resetZoom() {
    this.svg.transition().duration(200).call(this.zoom.transform, d3.zoomIdentity);
  }

  setFilter(mode) {
    this.filterMode = mode || "all";
    if (this._lastSnapshot) this.update(this._lastSnapshot);
  }

  _drawClusters() {
    this.clusterLayer.selectAll("*").remove();
    const padY = 38;
    const boxH = Math.max(180, this.height - padY - 20);
    const colW = Math.min(210, this.width * 0.25);
    const clusters = [
      { id: "A", label: "SUBNET A · 10.0.1.0/24", cx: this.width * 0.17, color: readCssVar("--sig-indigo-line", "rgba(129,140,248,0.35)") },
      { id: "B", label: "SUBNET B · 10.0.2.0/24", cx: this.width * 0.50, color: readCssVar("--sig-teal-line", "rgba(45,212,191,0.35)") },
      { id: "C", label: "SUBNET C · 10.0.3.0/24", cx: this.width * 0.83, color: readCssVar("--sig-emerald-line", "rgba(34,197,94,0.35)") },
    ];

    const bgSunken = readCssVar("--bg-sunken", "#08090c");
    const inkMuted = readCssVar("--ink-muted", "#5c6473");

    const g = this.clusterLayer.selectAll("g.cluster").data(clusters).enter().append("g").attr("class", "cluster");
    g.append("rect")
      .attr("x", (d) => d.cx - colW / 2)
      .attr("y", padY)
      .attr("width", colW)
      .attr("height", boxH)
      .attr("rx", 6)
      .attr("fill", bgSunken)
      .attr("fill-opacity", 0.55)
      .attr("stroke", (d) => d.color)
      .attr("stroke-dasharray", "4 4");

    g.append("text")
      .attr("x", (d) => d.cx)
      .attr("y", padY - 10)
      .attr("text-anchor", "middle")
      .attr("fill", inkMuted)
      .attr("font-family", "var(--font-mono)")
      .attr("font-size", "10.5px")
      .attr("font-weight", "600")
      .text((d) => d.label);
  }

  _nodePos(nodeId, group, idxInGroup, countInGroup) {
    const cx = group === "A" ? this.width * 0.17 : group === "B" ? this.width * 0.50 : this.width * 0.83;
    if (nodeId === "tracker") return { x: cx, y: this.height * 0.30 };
    if (nodeId === "seed") return { x: cx, y: this.height * 0.66 };
    const cols = countInGroup > 4 ? 2 : 1;
    const col = idxInGroup % cols;
    const row = Math.floor(idxInGroup / cols);
    const rows = Math.ceil(countInGroup / cols);
    const xOff = cols === 2 ? (col === 0 ? -42 : 42) : 0;
    const ySpan = Math.min(this.height - 130, Math.max(80, rows * 56));
    const yStart = this.height * 0.54 - ySpan / 2;
    const step = rows > 1 ? ySpan / (rows - 1) : 0;
    return { x: cx + xOff, y: yStart + row * step };
  }

  _matchesFilter(n) {
    if (this.filterMode === "all") return true;
    if (this.filterMode === "seeds") return n.role === "seed" || !!n.completed_at;
    if (this.filterMode === "faulted") return !!n.killed || (n.hash_fail || 0) > 0;
    if (this.filterMode === "active") return !n.killed && !n.completed_at && n.role !== "tracker";
    return true;
  }

  update(snapshot) {
    if (!snapshot) return;
    this._lastSnapshot = snapshot;
    const rawNodes = Object.values(snapshot.nodes || {});
    const groups = { A: [], B: [], C: [] };
    rawNodes.forEach((n) => (groups[n.group] || groups.B).push(n));
    if (snapshot.run_meta?.mode === "p2p" && !snapshot.nodes?.tracker) {
      groups.A.unshift({ node: "tracker", role: "tracker", group: "A", have_count: 0, num_chunks: 1, up_rate_bps: 0, down_rate_bps: 0 });
    }

    const posMap = {};
    this.nodes = [];
    for (const grp of ["A", "B", "C"]) {
      const list = groups[grp].sort((a, b) => a.node.localeCompare(b.node));
      list.forEach((n, i) => {
        const pos = this._nodePos(n.node, grp, i, list.length);
        posMap[n.node] = pos;
        this.nodes.push({ ...n, x: pos.x, y: pos.y, visible: this._matchesFilter(n) });
      });
    }

    const visibleMap = Object.fromEntries(this.nodes.map((n) => [n.node, n.visible]));

    this.edges = (snapshot.edges || [])
      .filter((e) => posMap[e.source] && posMap[e.target])
      .map((e) => ({
        ...e,
        x1: posMap[e.source].x, y1: posMap[e.source].y,
        x2: posMap[e.target].x, y2: posMap[e.target].y,
        visible: visibleMap[e.source] && visibleMap[e.target],
      }));

    const sigTeal = readCssVar("--sig-teal", "#2dd4bf");
    const sigEmerald = readCssVar("--sig-emerald", "#22c55e");
    const sigIndigo = readCssVar("--sig-indigo", "#818cf8");
    const sigCoral = readCssVar("--sig-coral", "#ef4444");
    const bgSurface = readCssVar("--bg-surface", "#12151b");
    const borderFocus = readCssVar("--border-focus", "#343d4c");
    const inkPrimary = readCssVar("--ink-primary", "#eceff4");

    const edgeSel = this.edgeLayer.selectAll("line").data(this.edges, (d) => `${d.source}-${d.target}`);
    edgeSel.exit().remove();
    edgeSel.enter().append("line").merge(edgeSel)
      .attr("x1", (d) => d.x1).attr("y1", (d) => d.y1)
      .attr("x2", (d) => d.x2).attr("y2", (d) => d.y2)
      .attr("stroke", (d) => (d.up_rate_bps > 1000 ? sigTeal : borderFocus))
      .attr("stroke-opacity", (d) => (!d.visible ? 0.08 : d.up_rate_bps > 1000 ? 0.75 : 0.32))
      .attr("stroke-width", (d) => Math.max(1, Math.min(4.5, (d.up_rate_bps / 1e6) * 0.38 + 1)));

    const nodeSel = this.nodeLayer.selectAll("g.node").data(this.nodes, (d) => d.node);
    nodeSel.exit().remove();
    const enter = nodeSel.enter().append("g").attr("class", "node").style("cursor", "pointer")
      .on("click", (_, d) => this.onSelectNode && this.onSelectNode(d.node))
      .on("mousemove", (ev, d) => {
        const pct = d.num_chunks ? ((d.have_count / d.num_chunks) * 100).toFixed(0) : 0;
        const rect = this.container.getBoundingClientRect();
        this.tooltip
          .style("display", "block")
          .style("left", `${ev.clientX - rect.left + 14}px`)
          .style("top", `${ev.clientY - rect.top + 14}px`)
          .html(`<div class="mono"><b>${d.node}</b> · ${d.role} · grp ${d.group}</div><div>Progress: <b>${pct}%</b> (${d.have_count}/${d.num_chunks})</div><div class="mono">↑ ${(d.up_rate_bps / 1e6).toFixed(2)} / ↓ ${(d.down_rate_bps / 1e6).toFixed(2)} Mbps</div>`);
      })
      .on("mouseleave", () => this.tooltip.style("display", "none"));

    enter.append("circle").attr("class", "bg-ring").attr("r", 19).attr("stroke-width", 2.5);
    enter.append("path").attr("class", "prog-arc").attr("fill", "none").attr("stroke-width", 3.5);
    enter.append("text").attr("class", "node-label").attr("y", 4).attr("text-anchor", "middle")
      .attr("font-family", "var(--font-mono)").attr("font-size", "10.5px").attr("font-weight", "700");

    const merged = enter.merge(nodeSel);
    merged
      .attr("transform", (d) => `translate(${d.x},${d.y})`)
      .style("opacity", (d) => (d.visible ? 1 : 0.22));

    merged.select(".bg-ring")
      .attr("stroke", (d) => d.killed ? sigCoral : d.role === "tracker" ? sigIndigo : d.role === "seed" ? sigEmerald : borderFocus)
      .attr("fill", bgSurface);

    const arcGen = d3.arc().innerRadius(19).outerRadius(19).startAngle(0);
    merged.select(".prog-arc")
      .attr("stroke", (d) => d.completed_at ? sigEmerald : sigTeal)
      .attr("d", (d) => {
        if (d.role === "tracker" || d.killed) return "";
        const frac = d.num_chunks ? Math.min(1, d.have_count / d.num_chunks) : 0;
        return arcGen({ endAngle: frac * 2 * Math.PI });
      });

    merged.select(".node-label")
      .attr("fill", (d) => (d.killed ? sigCoral : inkPrimary))
      .text((d) => (d.killed ? `${d.node}×` : d.node));
  }

  _startParticles() {
    if (this._reducedMotion) return;
    const sigTeal = () => readCssVar("--sig-teal", "#2dd4bf");
    const tick = (now) => {
      const dt = Math.min(0.05, (now - this._lastT) / 1000);
      this._lastT = now;

      for (const e of this.edges) {
        if (e.visible && e.up_rate_bps > 50000 && this.particles.length < 160) {
          const prob = Math.min(0.55, (e.up_rate_bps / 1e6) * 0.04);
          if (Math.random() < prob) {
            this.particles.push({ x1: e.x1, y1: e.y1, x2: e.x2, y2: e.y2, t: 0, speed: 0.9 + Math.random() * 0.5 });
          }
        }
      }

      this.particles = this.particles.filter((p) => {
        p.t += dt * p.speed;
        return p.t < 1;
      });

      const sel = this.particleLayer.selectAll("circle").data(this.particles);
      sel.exit().remove();
      sel.enter().append("circle").attr("r", 2.6).attr("fill", sigTeal())
        .merge(sel)
        .attr("cx", (d) => d.x1 + (d.x2 - d.x1) * d.t)
        .attr("cy", (d) => d.y1 + (d.y2 - d.y1) * d.t);

      this._raf = requestAnimationFrame(tick);
    };
    this._raf = requestAnimationFrame(tick);
  }

  destroy() {
    if (this._raf) cancelAnimationFrame(this._raf);
    if (this._ro) this._ro.disconnect();
  }
}
