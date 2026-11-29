// Precision Signal Lab — Dedicated Landing Page (/)
import { apiGet, apiPost } from "../api.js";
import { plotLayout, readCssVar } from "../components/charts.js";
import { icon } from "../components/icons.js";
import { showToast } from "../components/toast.js";

let unsub = null;
let drawTheoryFn = null;

const PATHWAYS = [
  { route: "/live", title: "Watch a run", pages: "Live Swarm · Chunk Map · Metrics", desc: "Follow transfer paths, piece ownership, and peer progress as the swarm changes." },
  { route: "/inspector", title: "Inspect the protocol", pages: "Protocol Inspector · Topology", desc: "Read binary frames alongside the routed conditions that shape them." },
  { route: "/control", title: "Configure an experiment", pages: "Run Control", desc: "Choose mode, swarm size, network conditions, and fault injection deliberately." },
  { route: "/evidence", title: "Validate evidence", pages: "Results · Evidence", desc: "Compare measured behavior with theory and package the supporting artifacts." },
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
              <span>Network distribution observatory</span>
            </div>
            <h1 class="hero-title">Observe how a file becomes a swarm.</h1>
            <p class="hero-subtitle">
              A local observability surface for a BitTorrent-style distribution experiment. Run it, watch peers exchange verified pieces, and preserve the evidence behind each result.
            </p>
            <div class="hero-actions">
              <button id="landing-quick-demo" class="btn btn-primary btn-lg">
                ${icon("zap", 16)}
                <span>Run 10 MB demo</span>
              </button>
              <a href="/live" data-nav="/live" class="btn btn-lg">
                <span>Explore workspace</span>
                ${icon("arrowRight", 16)}
              </a>
            </div>
            <div class="hero-spec-strip">
              <div>
              <div class="spec-item-label">Chunk size</div>
                <div class="spec-item-val">${chunkKb} KiB · SHA-256</div>
              </div>
              <div>
              <div class="spec-item-label">Seed / peer capacity</div>
                <div class="spec-item-val">Seed ${uSeed} / Peer ${uPeer} Mbps</div>
              </div>
              <div>
              <div class="spec-item-label">Active backend</div>
                <div class="spec-item-val" id="landing-backend-label">${isMn ? "Mininet (tc netem)" : "Emulation (Mathis)"}</div>
              </div>
            </div>
          </div>

          <!-- Architectural Schematic Preview -->
          <div class="hero-schematic-panel">
            <div class="panel-chrome-bar">
              <span>Distribution map · three routed subnets</span>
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
              <span id="landing-recorded-runs" class="mono">Waiting for telemetry…</span>
              <a href="/topology" data-nav="/topology" style="color:var(--sig-teal);text-decoration:none;font-weight:500;">
                Inspect routing and traceroute
              </a>
            </div>
          </div>
        </div>
      </section>

      <!-- ==================== INTERACTIVE THEORY EXPLORER ==================== -->
      <section id="how-it-works" class="landing-section">
        <div class="section-header">
          <div>
            <div class="section-kicker">Theory instrument</div>
            <h2 class="section-title">How does peer participation change distribution time?</h2>
            <p class="section-desc">
              Explore Kurose-Ross distribution-time bounds for the configured upload rates. Theory only; measured values appear in Results.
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

      <!-- ==================== DISTRIBUTION NARRATIVE ==================== -->
      <section class="landing-section">
        <div class="section-header">
          <div>
            <div class="section-kicker">How distribution changes</div>
            <h2 class="section-title">From origin delivery to verified completion</h2>
          </div>
        </div>
        <div class="pillars-grid">
          <div class="pillar-col">
            <div class="pillar-num">Origin delivery</div>
            <h3 class="pillar-title">The seed starts the first pieces</h3>
            <p class="pillar-text">
              Tracker discovery and binary TCP frames establish the initial delivery paths.
            </p>
            <a href="/inspector" data-nav="/inspector" class="pathway-link">Open Protocol Inspector</a>
          </div>
          <div class="pillar-col">
            <div class="pillar-num">Swarm replication</div>
            <h3 class="pillar-title">Peers become sources</h3>
            <p class="pillar-text">
              Rarest-first selection spreads availability while upload contribution moves beyond the seed.
            </p>
            <a href="/chunks" data-nav="/chunks" class="pathway-link">Open Chunk Map</a>
          </div>
          <div class="pillar-col">
            <div class="pillar-num">Verified completion</div>
            <h3 class="pillar-title">Evidence survives the run</h3>
            <p class="pillar-text">
              SHA-256 checks, retries, metrics, captures, and recorded rows make outcomes inspectable.
            </p>
            <a href="/results" data-nav="/results" class="pathway-link">Review Results</a>
          </div>
        </div>
      </section>

      <!-- ==================== WORKSPACE GUIDE ==================== -->
      <section class="landing-section landing-section-last">
        <div class="section-header">
          <div>
            <div class="section-kicker">Workspace guide</div>
            <h2 class="section-title">Choose the task in front of you</h2>
          </div>
        </div>
        <div class="portal-grid">
          ${PATHWAYS.map((p) => `
            <a href="${p.route}" data-nav="${p.route}" class="portal-item">
              <div>
                <h3 class="portal-name">${p.title}</h3>
                <p class="portal-desc">${p.desc}</p>
                <span class="portal-route">${p.pages}</span>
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
