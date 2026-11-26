import { apiGet, apiPost } from "../api.js";

let unsub = null;

export function mount(container, store) {
  container.innerHTML = `
    <div class="card">
      <div class="card-title">
        <span>Routed Network Topology</span>
        <span id="topo-impair" class="badge badge-cyan">RTT: 20 ms | Loss: 0%</span>
      </div>
      <svg viewBox="0 0 820 220" style="width:100%;height:220px;">
        <rect x="20" y="30" width="170" height="160" rx="12" fill="rgba(167,139,250,0.08)" stroke="#a78bfa"/>
        <text x="105" y="54" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">Subnet A (10.0.1.0/24)</text>
        <text x="105" y="88" text-anchor="middle" fill="#94a3b8" font-size="11">Tracker: 10.0.1.10:5000</text>
        <text x="105" y="114" text-anchor="middle" fill="#34d399" font-size="11">Seed: 10.0.1.11:6881</text>

        <rect x="325" y="20" width="170" height="80" rx="12" fill="rgba(34,211,238,0.08)" stroke="#22d3ee"/>
        <text x="410" y="48" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">Subnet B (10.0.2.0/24)</text>
        <text x="410" y="72" text-anchor="middle" fill="#94a3b8" font-size="11">L1..L8: 10.0.2.11-18</text>

        <rect x="630" y="30" width="170" height="160" rx="12" fill="rgba(52,211,153,0.08)" stroke="#34d399"/>
        <text x="715" y="54" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">Subnet C (10.0.3.0/24)</text>
        <text x="715" y="88" text-anchor="middle" fill="#94a3b8" font-size="11">L9..L16: 10.0.3.11-18</text>

        <polygon points="270,130 295,155 270,180 245,155" fill="#1e293b" stroke="#22d3ee" stroke-width="2"/>
        <text x="270" y="159" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">R1</text>

        <polygon points="550,130 575,155 550,180 525,155" fill="#1e293b" stroke="#22d3ee" stroke-width="2"/>
        <text x="550" y="159" text-anchor="middle" fill="#e2e8f0" font-size="12" font-weight="700">R2</text>

        <line x1="190" y1="155" x2="245" y2="155" stroke="#94a3b8" stroke-width="2"/>
        <line x1="270" y1="130" x2="325" y2="80" stroke="#94a3b8" stroke-width="2"/>
        <line x1="295" y1="155" x2="525" y2="155" stroke="#f59e0b" stroke-width="4"/>
        <text x="410" y="146" text-anchor="middle" fill="#f59e0b" font-size="11" font-weight="700">Transit 10.0.0.0/30 (netem)</text>
        <line x1="575" y1="155" x2="630" y2="155" stroke="#94a3b8" stroke-width="2"/>
      </svg>
      <p class="small-text">Path note: A&lt;-&gt;B crosses only R1. A&lt;-&gt;C and B&lt;-&gt;C cross the R1-R2 transit link (netem impairments apply).</p>
    </div>

    <div class="grid-2" style="margin-top:16px;">
      <div class="card">
        <div class="card-title">R1 / R2 Routing Tables</div>
        <pre id="topo-routes" class="mono small-text" style="white-space:pre-wrap;">Loading...</pre>
      </div>
      <div class="card">
        <div class="card-title">
          <span>Traceroute</span>
          <div style="display:flex;gap:8px;">
            <select id="tr-src"><option value="seed">seed</option><option value="l1">l1</option></select>
            <select id="tr-dst"><option value="l9">l9</option><option value="l1">l1</option></select>
            <button id="btn-traceroute" class="btn btn-primary">Run</button>
          </div>
        </div>
        <pre id="tr-out" class="mono small-text" style="white-space:pre-wrap;">Click Run to execute traceroute.</pre>
      </div>
    </div>
  `;

  apiGet("/api/topology").then((data) => {
    const r = data.routes || {};
    document.getElementById("topo-routes").textContent = Object.keys(r).length
      ? `R1:\n${r.r1 || ""}\nR2:\n${r.r2 || ""}`
      : `Static plan: R1 (10.0.3.0/24 via 10.0.0.2), R2 (10.0.1.0/24 & 10.0.2.0/24 via 10.0.0.1).\n(Live 'ip route' available during active Mininet run.)`;
  });

  document.getElementById("btn-traceroute").addEventListener("click", async () => {
    const src = document.getElementById("tr-src").value;
    const dst = document.getElementById("tr-dst").value;
    const res = await apiPost("/api/topology/traceroute", { src, dst });
    document.getElementById("tr-out").textContent = res.output || "";
  });

  const updateBadge = (snap) => {
    const m = snap?.run_meta;
    if (m) {
      document.getElementById("topo-impair").textContent = `RTT: ${m.rtt_ms ?? 20} ms | Loss: ${m.loss_pct ?? 0}%`;
    }
  };
  unsub = store.subscribe((k, p) => { if (k === "snapshot") updateBadge(p); });
  if (store.snapshot) updateBadge(store.snapshot);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null;
}
