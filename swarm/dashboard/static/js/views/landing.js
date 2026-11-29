// Precision Signal Lab — Dedicated Landing Page (/)
import { apiGet, apiPost } from "../api.js";
import { plotLayout, readCssVar } from "../components/charts.js";
import { icon } from "../components/icons.js";
import { showToast } from "../components/toast.js";

let unsub = null;
let drawTheoryFn = null;

const PORTALS = [
  { route: "/live", title: "Live Swarm", icon: "activity", desc: "Real-time D3 topology graph, particle traffic flow, and peer inspector drawer." },
  { route: "/chunks", title: "Chunk Map", icon: "grid", desc: "256 KiB bitfield waterfall, source attribution, and rarest-first spectrum." },
  { route: "/metrics", title: "Metrics", icon: "chart", desc: "Upload contribution, seed-share decay, and live peer completion race." },
  { route: "/inspector", title: "Protocol Inspector", icon: "terminal", desc: "Live wire-frame analyzer for HANDSHAKE, BITFIELD, REQUEST, PIECE, HAVE." },
  { route: "/topology", title: "Topology", icon: "network", desc: "3-subnet routed blueprint (R1/R2), IP tables, and Mininet traceroute console." },
  { route: "/control", title: "Run Control", icon: "sliders", desc: "Launch P2P/CS runs, POC auto-kill demos, fault injection, and matrix batches." },
  { route: "/results", title: "Results", icon: "database", desc: "Measured vs Kurose-Ross theory bounds, CSV ledger, and historical run replay." },
  { route: "/evidence", title: "Evidence", icon: "folder", desc: "Submission readiness checklist, .pcapng captures, and Wireshark Lua dissector." },
];

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });
  const cfg = store.config || {};
  const uSeed = cfg.rates?.seed_upload ?? 20;
  const uPeer = cfg.rates?.peer_upload ?? 5;
  const chunkKb = Math.round((cfg.file?.chunk_size ?? 262144) / 1024);
  const isMn = cfg.backend === "mininet";

  container.innerHTML = `
    <div class="landing-container">
      <!-- ==================== HERO ==================== -->
      <section class="hero-section">
        <div class="hero-grid">
          <div>
            <div class="eyebrow">
              <span>CS3001 COMPUTER NETWORKS</span>
              <span>·</span>
              <span>P2P SWARM INSTRUMENT</span>
            </div>
            <h1 class="hero-title">Peer-to-Peer Swarm Distribution, Instrumented.</h1>
            <p class="hero-subtitle">
              A custom TCP BitTorrent-style protocol with rarest-first piece selection, SHA-256 verification, and dual execution across routed Mininet topologies and local emulation.
            </p>
            <div class="hero-actions">
              <button id="landing-quick-demo" class="btn btn-primary btn-lg">
                ${icon("zap", 16)}
                <span>Launch Live P2P Demo</span>
              </button>
              <a href="/live" data-nav="/live" class="btn btn-lg">
                <span>Open Workbench</span>
                ${icon("arrowRight", 16)}
              </a>
              <a href="/control" data-nav="/control" class="btn btn-ghost btn-lg">
                ${icon("sliders", 15)}
                <span>Configure Run</span>
              </a>
            </div>
            <div class="hero-spec-strip">
              <div>
                <div class="spec-item-label">Chunk Framing</div>
                <div class="spec-item-val">${chunkKb} KiB · SHA-256</div>
              </div>
              <div>
                <div class="spec-item-label">Link Capacities</div>
                <div class="spec-item-val">Seed ${uSeed} / Peer ${uPeer} Mbps</div>
              </div>
              <div>
                <div class="spec-item-label">Active Backend</div>
                <div class="spec-item-val" id="landing-backend-label">${isMn ? "Mininet (tc netem)" : "Emulation (Mathis)"}</div>
              </div>
            </div>
          </div>

          <!-- Architectural Schematic Preview -->
          <div class="hero-schematic-panel">
            <div class="panel-chrome-bar">
              <span>TOPOLOGY · 3-SUBNET ROUTED MODEL</span>
              <span id="landing-live-status" class="mono">IDLE</span>
            </div>
            <div class="schematic-svg-wrap">
              <svg viewBox="0 0 540 245" style="width:100%;height:auto;display:block;" aria-label="3-Subnet P2P Swarm Architecture">
                <!-- Subnet A -->
                <rect x="12" y="20" width="144" height="132" rx="5" fill="var(--bg-sunken)" stroke="var(--sig-indigo-line)" stroke-width="1.2"/>
                <text x="84" y="40" text-anchor="middle" fill="var(--ink-primary)" font-size="11" font-family="var(--font-mono)" font-weight="600">SUBNET A</text>
                <text x="84" y="55" text-anchor="middle" fill="var(--ink-muted)" font-size="9.5" font-family="var(--font-mono)">10.0.1.0/24</text>
                <rect x="28" y="68" width="112" height="28" rx="4" fill="var(--bg-surface)" stroke="var(--sig-indigo)" stroke-width="1.2"/>
                <text x="84" y="86" text-anchor="middle" fill="var(--sig-indigo)" font-size="10.5" font-family="var(--font-mono)">Tracker :5000</text>
                <rect x="28" y="106" width="112" height="32" rx="4" fill="var(--bg-surface)" stroke="var(--sig-emerald)" stroke-width="1.4"/>
                <text x="84" y="126" text-anchor="middle" fill="var(--sig-emerald)" font-size="10.5" font-family="var(--font-mono)" font-weight="600">Seed (${uSeed} Mbps)</text>

                <!-- Subnet B -->
                <rect x="198" y="14" width="144" height="92" rx="5" fill="var(--bg-sunken)" stroke="var(--sig-teal-line)" stroke-width="1.2"/>
                <text x="270" y="34" text-anchor="middle" fill="var(--ink-primary)" font-size="11" font-family="var(--font-mono)" font-weight="600">SUBNET B</text>
                <text x="270" y="49" text-anchor="middle" fill="var(--ink-muted)" font-size="9.5" font-family="var(--font-mono)">10.0.2.0/24</text>
                <rect x="214" y="62" width="112" height="30" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal)" stroke-width="1.3"/>
                <text x="270" y="81" text-anchor="middle" fill="var(--sig-teal)" font-size="10.5" font-family="var(--font-mono)">Leechers L1–L8</text>

                <!-- Subnet C -->
                <rect x="384" y="20" width="144" height="132" rx="5" fill="var(--bg-sunken)" stroke="var(--sig-teal-line)" stroke-width="1.2"/>
                <text x="456" y="40" text-anchor="middle" fill="var(--ink-primary)" font-size="11" font-family="var(--font-mono)" font-weight="600">SUBNET C</text>
                <text x="456" y="55" text-anchor="middle" fill="var(--ink-muted)" font-size="9.5" font-family="var(--font-mono)">10.0.3.0/24</text>
                <rect x="400" y="68" width="112" height="32" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal)" stroke-width="1.3"/>
                <text x="456" y="88" text-anchor="middle" fill="var(--sig-teal)" font-size="10.5" font-family="var(--font-mono)">Leechers L9–L16</text>
                <text x="456" y="122" text-anchor="middle" fill="var(--ink-secondary)" font-size="9.5" font-family="var(--font-mono)">Peer-assist ${uPeer} Mbps</text>
                <text x="456" y="136" text-anchor="middle" fill="var(--ink-muted)" font-size="9" font-family="var(--font-mono)">Cross-transit path</text>

                <!-- Links to Routers -->
                <line x1="84" y1="152" x2="178" y2="195" stroke="var(--border-focus)" stroke-width="1.8"/>
                <line x1="270" y1="106" x2="188" y2="186" stroke="var(--border-focus)" stroke-width="1.8"/>
                <line x1="456" y1="152" x2="366" y2="195" stroke="var(--border-focus)" stroke-width="1.8"/>

                <!-- Transit Link (R1 <-> R2) -->
                <line x1="208" y1="196" x2="332" y2="196" stroke="var(--sig-amber)" stroke-width="2.5"/>
                <line x1="208" y1="196" x2="332" y2="196" stroke="var(--bg-canvas)" stroke-width="1.2" class="wire-flow"/>
                <text x="270" y="185" text-anchor="middle" fill="var(--sig-amber)" font-size="10" font-family="var(--font-mono)" font-weight="600">10.0.0.0/30 · netem RTT / Loss</text>

                <!-- R1 & R2 -->
                <rect x="164" y="180" width="44" height="32" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal)" stroke-width="1.5"/>
                <text x="186" y="200" text-anchor="middle" fill="var(--ink-primary)" font-size="11" font-family="var(--font-mono)" font-weight="700">R1</text>

                <rect x="332" y="180" width="44" height="32" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal)" stroke-width="1.5"/>
                <text x="354" y="200" text-anchor="middle" fill="var(--ink-primary)" font-size="11" font-family="var(--font-mono)" font-weight="700">R2</text>

                <text x="270" y="232" text-anchor="middle" fill="var(--ink-muted)" font-size="10" font-family="var(--font-mono)">A↔B local hop (R1) · A↔C / B↔C cross R1–R2 transit</text>
              </svg>
            </div>
            <div class="schematic-footer">
              <span id="landing-recorded-runs" class="mono">Checking recorded runs…</span>
              <a href="/topology" data-nav="/topology" style="color:var(--sig-teal);text-decoration:none;font-weight:500;">
                Inspect routing &amp; traceroute →
              </a>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== INTERACTIVE THEORY EXPLORER ==================== -->
      <section class="landing-section">
        <div class="section-header">
          <div>
            <div class="section-kicker">Analytical Model · Kurose &amp; Ross</div>
            <h2 class="section-title">Why P2P Scales Where Client-Server Bottlenecks</h2>
            <p class="section-desc">
              Explore theoretical distribution time bounds for your configured upload rates (<span class="mono">u_s = ${uSeed} Mbps</span>, <span class="mono">u_i = ${uPeer} Mbps</span>). Client-Server grows linearly with <span class="mono">N</span>; P2P self-scales as leechers become uploaders.
            </p>
          </div>
          <a href="/results" data-nav="/results" class="btn">
            <span>Compare With Measured Runs</span>
            ${icon("arrowRight", 14)}
          </a>
        </div>

        <div class="theory-grid">
          <div class="theory-controls">
            <div>
              <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px;">
                <label class="meta-label" style="margin:0;">Target Swarm Size (N)</label>
                <span id="th-n-val" class="mono" style="font-size:15px;font-weight:700;color:var(--sig-teal);">16 peers</span>
              </div>
              <input id="th-n-slider" class="theory-range" type="range" min="2" max="64" step="2" value="16" />
              <div style="display:flex;justify-content:space-between;" class="small-text mono">
                <span>2</span><span>16</span><span>32</span><span>64</span>
              </div>
            </div>

            <div>
              <div class="meta-label" style="margin-bottom:6px;">File Payload Size (F)</div>
              <div class="segmented-group" id="th-size-group">
                <button type="button" class="segmented-btn active" data-mb="10">10 MB</button>
                <button type="button" class="segmented-btn" data-mb="50">50 MB</button>
                <button type="button" class="segmented-btn" data-mb="100">100 MB</button>
              </div>
            </div>

            <div class="theory-readout">
              <div class="readout-box">
                <div class="spec-item-label">Client-Server D_CS</div>
                <div id="th-dcs" class="mono" style="font-size:18px;font-weight:700;color:var(--sig-amber);">—</div>
              </div>
              <div class="readout-box">
                <div class="spec-item-label">P2P Swarm D_P2P</div>
                <div id="th-dp2p" class="mono" style="font-size:18px;font-weight:700;color:var(--sig-teal);">—</div>
              </div>
            </div>

            <div class="readout-box" style="display:flex;justify-content:space-between;align-items:center;">
              <span class="spec-item-label" style="margin:0;">P2P Speedup</span>
              <span id="th-speedup" class="mono" style="font-size:15px;font-weight:700;color:var(--sig-emerald);">—</span>
            </div>
          </div>

          <div class="theory-chart-pane">
            <div id="landing-theory-chart" style="height:290px;width:100%;"></div>
          </div>
        </div>
      </section>

      <!-- ==================== ARCHITECTURE PILLARS ==================== -->
      <section class="landing-section">
        <div class="section-header">
          <div>
            <div class="section-kicker">System Design</div>
            <h2 class="section-title">Three Core Subsystems</h2>
          </div>
        </div>
        <div class="pillars-grid">
          <div class="pillar-col">
            <div class="pillar-num">01 / WIRE PROTOCOL</div>
            <h3 class="pillar-title">Length-Prefixed Binary TCP</h3>
            <p class="pillar-text">
              Every peer communicates over async TCP sockets using <code>[4B len][1B type][payload]</code> frames (<code>HANDSHAKE</code>, <code>BITFIELD</code>, <code>REQUEST</code>, <code>PIECE</code>, <code>HAVE</code>) with a matching Wireshark Lua dissector.
            </p>
            <a href="/inspector" data-nav="/inspector" class="small-text" style="color:var(--sig-teal);text-decoration:none;font-weight:600;">Open Protocol Inspector →</a>
          </div>
          <div class="pillar-col">
            <div class="pillar-num">02 / PIECE ENGINE</div>
            <h3 class="pillar-title">Rarest-First &amp; SHA-256 Integrity</h3>
            <p class="pillar-text">
              Peers fetch 4 random pieces to bootstrap, then switch to rarest-first selection across pipelined requests (<code>depth=5</code>). Corrupted chunks fail SHA-256 verification and trigger automatic re-requests.
            </p>
            <a href="/chunks" data-nav="/chunks" class="small-text" style="color:var(--sig-teal);text-decoration:none;font-weight:600;">Open Chunk Map →</a>
          </div>
          <div class="pillar-col">
            <div class="pillar-num">03 / DUAL BACKENDS</div>
            <h3 class="pillar-title">Mininet &amp; Local Emulation</h3>
            <p class="pillar-text">
              Run real Linux network namespaces, OVS switches, and <code>tc netem</code> transit impairments via Mininet, or run cross-platform locally with per-connection RTT queues and Mathis loss shaping.
            </p>
            <a href="/control" data-nav="/control" class="small-text" style="color:var(--sig-teal);text-decoration:none;font-weight:600;">Open Run Control →</a>
          </div>
        </div>
      </section>

      <!-- ==================== WORKBENCH DIRECTORY ==================== -->
      <section class="landing-section" style="border-bottom:none;">
        <div class="section-header">
          <div>
            <div class="section-kicker">Workbench Modules</div>
            <h2 class="section-title">Dedicated Views for Every Layer</h2>
          </div>
        </div>
        <div class="portal-grid">
          ${PORTALS.map((p) => `
            <a href="${p.route}" data-nav="${p.route}" class="portal-item">
              <div>
                <div class="portal-top">
                  ${icon(p.icon, 18)}
                  <span class="portal-route">${p.route}</span>
                </div>
                <h3 class="portal-name">${p.title}</h3>
                <p class="portal-desc">${p.desc}</p>
              </div>
            </a>
          `).join("")}
        </div>
      </section>

      <footer class="landing-footer">
        <span>P2P Swarm · CS3001 Computer Networks (FAST-NUCES Karachi)</span>
        <span class="mono">127.0.0.1 local telemetry instrument · Offline vendor assets</span>
      </footer>
    </div>
  `;

  // Wire SPA navigation links inside landing content
  container.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  // Hero Quick Demo button
  const quickBtn = document.getElementById("landing-quick-demo");
  quickBtn.addEventListener("click", async () => {
    quickBtn.disabled = true;
    try {
      const res = await apiPost("/api/run/start", { mode: "p2p", n: 8, cond: "base", quick: true });
      if (res.ok) {
        showToast("Quick P2P Demo started (N=8, 10 MB)", "green");
        navigate("/live");
      } else {
        showToast(res.message || "A run is already in progress", "amber");
        navigate("/live");
      }
    } catch (err) {
      showToast(`Failed to start run: ${err.message}`, "red");
      quickBtn.disabled = false;
    }
  });

  // Interactive Kurose-Ross Theory Explorer
  let selectedMb = 10;
  const slider = document.getElementById("th-n-slider");
  const nValEl = document.getElementById("th-n-val");
  const dcsEl = document.getElementById("th-dcs");
  const dp2pEl = document.getElementById("th-dp2p");
  const spEl = document.getElementById("th-speedup");

  const dCS = (n, fMbit) => (n * fMbit) / uSeed;
  const dP2P = (n, fMbit) => Math.max(fMbit / uSeed, (n * fMbit) / (uSeed + n * uPeer));

  drawTheoryFn = () => {
    const nMax = Number(slider.value);
    const fMbit = selectedMb * 8;
    nValEl.textContent = `${nMax} peers`;

    const curCs = dCS(nMax, fMbit);
    const curP2p = dP2P(nMax, fMbit);
    dcsEl.textContent = `${curCs.toFixed(1)} s`;
    dp2pEl.textContent = `${curP2p.toFixed(1)} s`;
    spEl.textContent = `${(curCs / curP2p).toFixed(2)}× faster`;

    const ns = [];
    const ysCs = [];
    const ysP2p = [];
    for (let n = 2; n <= Math.max(16, nMax); n += 2) {
      ns.push(n);
      ysCs.push(Number(dCS(n, fMbit).toFixed(2)));
      ysP2p.push(Number(dP2P(n, fMbit).toFixed(2)));
    }

    const sigAmber = readCssVar("--sig-amber", "#f59e0b");
    const sigTeal = readCssVar("--sig-teal", "#2dd4bf");

    Plotly.react("landing-theory-chart", [
      {
        x: ns,
        y: ysCs,
        name: "Client-Server (D_CS)",
        mode: "lines+markers",
        line: { color: sigAmber, width: 2 },
        marker: { size: 5 },
      },
      {
        x: ns,
        y: ysP2p,
        name: "P2P Swarm (D_P2P)",
        mode: "lines+markers",
        line: { color: sigTeal, width: 2.5 },
        marker: { size: 5 },
      },
    ], plotLayout(`Distribution Time Bound (${selectedMb} MB payload)`, "Leechers (N)", "Seconds (s)"), {
      displayModeBar: false,
      responsive: true,
    });
  };

  slider.addEventListener("input", drawTheoryFn);
  document.getElementById("th-size-group").querySelectorAll(".segmented-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("th-size-group").querySelectorAll(".segmented-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      selectedMb = Number(btn.dataset.mb);
      drawTheoryFn();
    });
  });

  drawTheoryFn();

  // Fetch recorded run count for the schematic footer
  apiGet("/api/results").then((data) => {
    const el = document.getElementById("landing-recorded-runs");
    if (!el) return;
    const count = (data.runs || []).length;
    el.textContent = `${count} recorded benchmark run${count === 1 ? "" : "s"} in results/runs.csv`;
  }).catch(() => {
    const el = document.getElementById("landing-recorded-runs");
    if (el) el.textContent = "Ready for benchmark runs";
  });

  // Reflect live SSE snapshot status on schematic header if a run is active
  const syncStatus = (snap) => {
    const el = document.getElementById("landing-live-status");
    if (!el || !snap) return;
    const st = (snap.status || "idle").toUpperCase();
    el.textContent = snap.run_id ? `${st} · ${snap.run_id}` : st;
    el.style.color = st === "RUNNING" ? "var(--sig-teal)" : "var(--ink-secondary)";
  };

  unsub = store.subscribe((kind, payload) => {
    if (kind === "snapshot") syncStatus(payload);
    if (kind === "theme" && drawTheoryFn) drawTheoryFn();
  });
  if (store.snapshot) syncStatus(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
  drawTheoryFn = null;
}
