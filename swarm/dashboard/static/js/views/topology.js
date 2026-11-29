// Precision Signal Lab — 3-Subnet Network Blueprint & Console (/topology)
import { apiGet, apiPost } from "../api.js";
import { icon } from "../components/icons.js";

let unsub = null;
let selectedSubnet = "all"; // all | Subnet A | Subnet B | Subnet C

export function mount(container, store) {
  selectedSubnet = "all";

  container.innerHTML = `
    <div class="topo-split">
      <!-- Left 55%: Interactive Architectural Blueprint -->
      <div class="card">
        <div class="card-title">
          <span>3-Subnet Routed Blueprint</span>
          <span id="topo-impair" class="badge badge-amber">RTT: 20 ms | Loss: 0%</span>
        </div>

        <svg id="topo-svg" viewBox="0 0 640 310" style="width:100%;height:auto;display:block;margin-bottom:12px;">
          <!-- Subnet A -->
          <g class="topo-zone" data-subnet="Subnet A" style="cursor:pointer;">
            <rect x="16" y="18" width="176" height="156" rx="6" fill="var(--bg-sunken)" stroke="var(--sig-indigo)" stroke-width="1.4"/>
            <text x="104" y="42" text-anchor="middle" fill="var(--ink-primary)" font-size="12" font-family="var(--font-mono)" font-weight="700">SUBNET A (Origin)</text>
            <text x="104" y="59" text-anchor="middle" fill="var(--ink-muted)" font-size="10.5" font-family="var(--font-mono)">10.0.1.0/24 · gw 10.0.1.1</text>
            <rect x="32" y="74" width="144" height="34" rx="4" fill="var(--bg-surface)" stroke="var(--sig-indigo-line)"/>
            <text x="104" y="95" text-anchor="middle" fill="var(--sig-indigo)" font-size="11" font-family="var(--font-mono)">tracker 10.0.1.10:5000</text>
            <rect x="32" y="118" width="144" height="36" rx="4" fill="var(--bg-surface)" stroke="var(--sig-emerald-line)"/>
            <text x="104" y="140" text-anchor="middle" fill="var(--sig-emerald)" font-size="11" font-family="var(--font-mono)">seed 10.0.1.11:6881</text>
          </g>

          <!-- Subnet B -->
          <g class="topo-zone" data-subnet="Subnet B" style="cursor:pointer;">
            <rect x="232" y="18" width="176" height="114" rx="6" fill="var(--bg-sunken)" stroke="var(--sig-teal)" stroke-width="1.4"/>
            <text x="320" y="42" text-anchor="middle" fill="var(--ink-primary)" font-size="12" font-family="var(--font-mono)" font-weight="700">SUBNET B (Group 1)</text>
            <text x="320" y="59" text-anchor="middle" fill="var(--ink-muted)" font-size="10.5" font-family="var(--font-mono)">10.0.2.0/24 · gw 10.0.2.1</text>
            <rect x="248" y="76" width="144" height="36" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal-line)"/>
            <text x="320" y="98" text-anchor="middle" fill="var(--sig-teal)" font-size="11" font-family="var(--font-mono)">l1–l8 · 10.0.2.11–18</text>
          </g>

          <!-- Subnet C -->
          <g class="topo-zone" data-subnet="Subnet C" style="cursor:pointer;">
            <rect x="448" y="18" width="176" height="156" rx="6" fill="var(--bg-sunken)" stroke="var(--sig-emerald)" stroke-width="1.4"/>
            <text x="536" y="42" text-anchor="middle" fill="var(--ink-primary)" font-size="12" font-family="var(--font-mono)" font-weight="700">SUBNET C (Group 2)</text>
            <text x="536" y="59" text-anchor="middle" fill="var(--ink-muted)" font-size="10.5" font-family="var(--font-mono)">10.0.3.0/24 · gw 10.0.3.1</text>
            <rect x="464" y="76" width="144" height="36" rx="4" fill="var(--bg-surface)" stroke="var(--sig-emerald-line)"/>
            <text x="536" y="98" text-anchor="middle" fill="var(--sig-emerald)" font-size="11" font-family="var(--font-mono)">l9–l16 · 10.0.3.11–18</text>
            <text x="536" y="146" text-anchor="middle" fill="var(--sig-amber)" font-size="10" font-family="var(--font-mono)">Cross-transit peers</text>
          </g>

          <!-- Links -->
          <line x1="104" y1="174" x2="210" y2="236" stroke="var(--border-focus)" stroke-width="2"/>
          <line x1="320" y1="132" x2="220" y2="224" stroke="var(--border-focus)" stroke-width="2"/>
          <line x1="536" y1="174" x2="430" y2="236" stroke="var(--border-focus)" stroke-width="2"/>

          <!-- Transit Link -->
          <line x1="242" y1="238" x2="398" y2="238" stroke="var(--sig-amber)" stroke-width="3"/>
          <line x1="242" y1="238" x2="398" y2="238" stroke="var(--bg-canvas)" stroke-width="1.2" class="wire-flow"/>
          <text x="320" y="224" text-anchor="middle" fill="var(--sig-amber)" font-size="10.5" font-family="var(--font-mono)" font-weight="700">Transit 10.0.0.0/30 (tc netem)</text>

          <!-- Routers -->
          <rect x="192" y="220" width="52" height="36" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal)" stroke-width="1.6"/>
          <text x="218" y="242" text-anchor="middle" fill="var(--ink-primary)" font-size="12" font-family="var(--font-mono)" font-weight="700">R1</text>

          <rect x="396" y="220" width="52" height="36" rx="4" fill="var(--bg-surface)" stroke="var(--sig-teal)" stroke-width="1.6"/>
          <text x="422" y="242" text-anchor="middle" fill="var(--ink-primary)" font-size="12" font-family="var(--font-mono)" font-weight="700">R2</text>

          <text x="320" y="292" text-anchor="middle" fill="var(--ink-secondary)" font-size="10.5" font-family="var(--font-mono)">Click a subnet box above to filter the Host IP directory</text>
        </svg>

        <div class="card-title" style="margin-top:8px;">
          <span>Host IP Directory</span>
          <div class="segmented-group" id="topo-subnet-filter">
            <button type="button" class="segmented-btn active" data-sub="all">All</button>
            <button type="button" class="segmented-btn" data-sub="Subnet A">A</button>
            <button type="button" class="segmented-btn" data-sub="Subnet B">B</button>
            <button type="button" class="segmented-btn" data-sub="Subnet C">C</button>
          </div>
        </div>
        <div id="topo-hosts" class="table-wrap" style="max-height:240px;">Loading…</div>
      </div>

      <!-- Right 45%: Terminal Routing & Traceroute Console -->
      <div style="display:flex;flex-direction:column;gap:16px;">
        <div class="card">
          <div class="card-title">
            <span style="display:inline-flex;align-items:center;gap:6px;">${icon("terminal", 14)}<span>R1 / R2 Routing Tables</span></span>
            <span class="mono small-text">ip route</span>
          </div>
          <pre id="topo-routes" class="mono" style="margin:0;min-height:140px;">Loading…</pre>
        </div>

        <div class="card">
          <div class="card-title">
            <span>Interactive Traceroute</span>
            <span class="badge badge-violet">MININET ONLY</span>
          </div>
          <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:12px;">
            <select id="tr-src" class="inline-select">
              <option value="seed">seed (10.0.1.11)</option>
              <option value="l1">l1 (10.0.2.11)</option>
              <option value="l9">l9 (10.0.3.11)</option>
            </select>
            <span class="mono small-text">→</span>
            <select id="tr-dst" class="inline-select">
              <option value="l9">l9 (10.0.3.11)</option>
              <option value="l1">l1 (10.0.2.11)</option>
              <option value="seed">seed (10.0.1.11)</option>
            </select>
            <button id="btn-traceroute" class="btn btn-primary">${icon("play", 13)}<span>Run Trace</span></button>
          </div>
          <pre id="tr-out" class="mono" style="margin:0;min-height:130px;">Select source and destination hosts, then click Run Trace during an active Mininet run.</pre>
        </div>
      </div>
    </div>
  `;

  let cachedSubnets = [];

  const renderHosts = () => {
    const rows = cachedSubnets
      .filter((s) => selectedSubnet === "all" || s.name.startsWith(selectedSubnet))
      .flatMap((s) =>
        (s.hosts || []).map((h) => `
          <tr>
            <td class="mono" style="font-weight:600;">${h.name}</td>
            <td class="mono">${h.ip}</td>
            <td class="mono">${h.port}</td>
            <td class="small-text">${s.name}</td>
          </tr>`)
      ).join("");
    document.getElementById("topo-hosts").innerHTML = rows
      ? `<table><thead><tr><th>Host</th><th>IP</th><th>Port</th><th>Subnet</th></tr></thead><tbody>${rows}</tbody></table>`
      : `<div class="small-text">No hosts matching filter.</div>`;
  };

  const setFilter = (sub) => {
    selectedSubnet = sub;
    document.getElementById("topo-subnet-filter").querySelectorAll(".segmented-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.sub === sub);
    });
    renderHosts();
  };

  document.getElementById("topo-subnet-filter").querySelectorAll(".segmented-btn").forEach((b) => {
    b.addEventListener("click", () => setFilter(b.dataset.sub));
  });
  document.getElementById("topo-svg").querySelectorAll(".topo-zone").forEach((z) => {
    z.addEventListener("click", () => setFilter(z.dataset.subnet));
  });

  apiGet("/api/topology").then((data) => {
    cachedSubnets = data.subnets || [];
    renderHosts();
    const r = data.routes || {};
    document.getElementById("topo-routes").textContent = Object.keys(r).length
      ? `R1:\n${r.r1 || "(empty)"}\n\nR2:\n${r.r2 || "(empty)"}`
      : `Static Plan:\n  R1: 10.0.3.0/24 via 10.0.0.2 (dev transit)\n  R2: 10.0.1.0/24, 10.0.2.0/24 via 10.0.0.1\n\n(Live kernel 'ip route' tables appear during active Mininet runs.)`;
  }).catch(() => {
    document.getElementById("topo-routes").textContent = "Failed to load topology metadata.";
  });

  document.getElementById("btn-traceroute").addEventListener("click", async () => {
    const btn = document.getElementById("btn-traceroute");
    btn.disabled = true;
    const src = document.getElementById("tr-src").value;
    const dst = document.getElementById("tr-dst").value;
    try {
      const res = await apiPost("/api/topology/traceroute", { src, dst });
      document.getElementById("tr-out").textContent = res.output || "(no output)";
    } finally {
      btn.disabled = false;
    }
  });

  const updateBadge = (snap) => {
    const m = snap?.run_meta;
    const badge = document.getElementById("topo-impair");
    if (badge && m) {
      badge.textContent = `RTT: ${m.rtt_ms ?? 20} ms | Loss: ${m.loss_pct ?? 0}%`;
    }
  };
  unsub = store.subscribe((k, p) => { if (k === "snapshot") updateBadge(p); });
  if (store.snapshot) updateBadge(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
