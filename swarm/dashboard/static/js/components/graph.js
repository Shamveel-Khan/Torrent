// D3 v7 clustered swarm graph with animated upload-to-download particles
export class SwarmGraph {
  constructor(container, onSelectNode) {
    this.container = container;
    this.onSelectNode = onSelectNode;
    this.width = container.clientWidth || 800;
    this.height = container.clientHeight || 420;
    this.svg = d3.select(container).append("svg")
      .attr("width", "100%")
      .attr("height", "100%")
      .attr("viewBox", `0 0 ${this.width} ${this.height}`);

    this._drawClusters();
    this.edgeLayer = this.svg.append("g");
    this.particleLayer = this.svg.append("g");
    this.nodeLayer = this.svg.append("g");
    this.tooltip = d3.select(container).append("div")
      .style("position", "absolute").style("pointer-events", "none")
      .style("background", "rgba(15,22,36,0.94)").style("border", "1px solid rgba(148,163,184,0.25)")
      .style("padding", "6px 10px").style("border-radius", "8px").style("font-size", "12px")
      .style("display", "none");

    this.nodes = [];
    this.edges = [];
    this.particles = [];
    this._raf = null;
    this._lastT = performance.now();
    this._startParticles();
  }

  _drawClusters() {
    const clusters = [
      { label: "Subnet A (10.0.1.0/24)", x: this.width * 0.16, y: this.height * 0.5, rx: 100, ry: 140, color: "rgba(167,139,250,0.08)" },
      { label: "Subnet B (10.0.2.0/24)", x: this.width * 0.50, y: this.height * 0.5, rx: 120, ry: 165, color: "rgba(34,211,238,0.08)" },
      { label: "Subnet C (10.0.3.0/24)", x: this.width * 0.84, y: this.height * 0.5, rx: 120, ry: 165, color: "rgba(52,211,153,0.08)" },
    ];
    const g = this.svg.append("g");
    g.selectAll("ellipse").data(clusters).enter().append("ellipse")
      .attr("cx", (d) => d.x).attr("cy", (d) => d.y)
      .attr("rx", (d) => d.rx).attr("ry", (d) => d.ry)
      .attr("fill", (d) => d.color).attr("stroke", "rgba(148,163,184,0.18)").attr("stroke-dasharray", "4 4");
    g.selectAll("text").data(clusters).enter().append("text")
      .attr("x", (d) => d.x).attr("y", 26).attr("text-anchor", "middle")
      .attr("fill", "#94a3b8").attr("font-size", "11px").text((d) => d.label);
  }

  _nodePos(nodeId, group, idxInGroup, countInGroup) {
    const cx = group === "A" ? this.width * 0.16 : group === "B" ? this.width * 0.50 : this.width * 0.84;
    if (nodeId === "tracker") return { x: cx, y: this.height * 0.30 };
    if (nodeId === "seed") return { x: cx, y: this.height * 0.68 };
    const cols = countInGroup > 4 ? 2 : 1;
    const col = idxInGroup % cols;
    const row = Math.floor(idxInGroup / cols);
    const rows = Math.ceil(countInGroup / cols);
    const xOff = cols === 2 ? (col === 0 ? -44 : 44) : 0;
    const ySpan = Math.min(260, rows * 58);
    const yStart = this.height * 0.5 - ySpan / 2 + 24;
    const step = rows > 1 ? ySpan / (rows - 1) : 0;
    return { x: cx + xOff, y: yStart + row * step };
  }

  update(snapshot) {
    if (!snapshot) return;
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
        this.nodes.push({ ...n, x: pos.x, y: pos.y });
      });
    }

    this.edges = (snapshot.edges || [])
      .filter((e) => posMap[e.source] && posMap[e.target])
      .map((e) => ({
        ...e,
        x1: posMap[e.source].x, y1: posMap[e.source].y,
        x2: posMap[e.target].x, y2: posMap[e.target].y,
      }));

    // Draw edges
    const edgeSel = this.edgeLayer.selectAll("line").data(this.edges, (d) => `${d.source}-${d.target}`);
    edgeSel.exit().remove();
    edgeSel.enter().append("line").merge(edgeSel)
      .attr("x1", (d) => d.x1).attr("y1", (d) => d.y1)
      .attr("x2", (d) => d.x2).attr("y2", (d) => d.y2)
      .attr("stroke", (d) => (d.up_rate_bps > 1000 ? "#22d3ee" : "rgba(148,163,184,0.22)"))
      .attr("stroke-width", (d) => Math.max(1, Math.min(5, (d.up_rate_bps / 1e6) * 0.4 + 1)));

    // Draw nodes
    const nodeSel = this.nodeLayer.selectAll("g.node").data(this.nodes, (d) => d.node);
    nodeSel.exit().remove();
    const enter = nodeSel.enter().append("g").attr("class", "node").style("cursor", "pointer")
      .on("click", (_, d) => this.onSelectNode && this.onSelectNode(d.node))
      .on("mousemove", (ev, d) => {
        const pct = d.num_chunks ? ((d.have_count / d.num_chunks) * 100).toFixed(0) : 0;
        this.tooltip.style("display", "block")
          .style("left", `${ev.offsetX + 12}px`).style("top", `${ev.offsetY + 12}px`)
          .html(`<b>${d.node}</b> (${d.role}, grp ${d.group})<br/>Progress: ${pct}%<br/>Up: ${(d.up_rate_bps / 1e6).toFixed(2)} Mbps | Down: ${(d.down_rate_bps / 1e6).toFixed(2)} Mbps`);
      })
      .on("mouseleave", () => this.tooltip.style("display", "none"));

    enter.append("circle").attr("class", "bg-ring").attr("r", 20).attr("fill", "#0f1624").attr("stroke-width", 3);
    enter.append("path").attr("class", "prog-arc").attr("fill", "none").attr("stroke-width", 3.5);
    enter.append("text").attr("class", "node-label").attr("y", 4).attr("text-anchor", "middle").attr("fill", "#e2e8f0").attr("font-size", "11px").attr("font-weight", "700");

    const merged = enter.merge(nodeSel);
    merged.attr("transform", (d) => `translate(${d.x},${d.y})`);
    merged.select(".bg-ring")
      .attr("stroke", (d) => d.killed ? "#f87171" : d.role === "tracker" ? "#a78bfa" : d.role === "seed" ? "#34d399" : "#334155")
      .attr("fill", (d) => d.killed ? "rgba(248,113,113,0.18)" : d.role === "tracker" ? "rgba(167,139,250,0.2)" : "#0f1624");

    const arcGen = d3.arc().innerRadius(20).outerRadius(20).startAngle(0);
    merged.select(".prog-arc")
      .attr("stroke", (d) => d.completed_at ? "#34d399" : "#22d3ee")
      .attr("d", (d) => {
        if (d.role === "tracker" || d.killed) return "";
        const frac = d.num_chunks ? Math.min(1, d.have_count / d.num_chunks) : 0;
        return arcGen({ endAngle: frac * 2 * Math.PI });
      });

    merged.select(".node-label").text((d) => d.killed ? "X" : d.node);
  }

  _startParticles() {
    const tick = (now) => {
      const dt = Math.min(0.05, (now - this._lastT) / 1000);
      this._lastT = now;

      // Spawn particles proportional to upload rate (capped)
      for (const e of this.edges) {
        if (e.up_rate_bps > 50000 && this.particles.length < 180) {
          const prob = Math.min(0.6, (e.up_rate_bps / 1e6) * 0.04);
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
      sel.enter().append("circle").attr("r", 3).attr("fill", "#22d3ee")
        .merge(sel)
        .attr("cx", (d) => d.x1 + (d.x2 - d.x1) * d.t)
        .attr("cy", (d) => d.y1 + (d.y2 - d.y1) * d.t);

      this._raf = requestAnimationFrame(tick);
    };
    this._raf = requestAnimationFrame(tick);
  }

  destroy() {
    if (this._raf) cancelAnimationFrame(this._raf);
  }
}
