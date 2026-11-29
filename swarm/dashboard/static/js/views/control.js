// Precision Signal Lab — Studio Rack & Fault Sequencer (/control)
import { apiGet, apiPost } from "../api.js";
import { icon } from "../components/icons.js";
import { showToast } from "../components/toast.js";
import { confirmAction } from "../components/overlay.js";

let unsub = null;
let pollTimer = null;

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });
  const cfg = store.config || {};
  const conds = cfg.experiment?.conditions || [{ name: "base", rtt_ms: 20, loss_pct: 0 }];
  const nValues = cfg.experiment?.n_values || [2, 4, 8, 16];

  let selMode = "p2p";
  let selN = nValues.includes(8) ? 8 : nValues[0];
  let selSize = 10;
  let selCond = conds[0]?.name || "base";

  container.innerHTML = `
    <div class="control-workbench">
      <!-- Zone 1: Instant Preset Launch Rail -->
      <div class="preset-rail" style="margin-bottom:16px;">
        <div class="preset-card" style="border-color:var(--sig-teal-line);">
          <div>
            <div class="eyebrow" style="margin-bottom:6px;">${icon("zap", 13)}<span>RECOMMENDED DEMO</span></div>
            <div style="font-weight:700;font-size:15px;margin-bottom:4px;">POC Resilience Demo</div>
            <p class="small-text" style="margin:0 0 12px;">P2P N=8 (10 MB) with automatic peer kill at ~30% progress, followed by CS baseline comparison.</p>
          </div>
          <button id="btn-poc" class="btn btn-primary" style="width:100%;">${icon("play", 13)}<span>Run POC Demo (~30 s)</span></button>
        </div>

        <div class="preset-card">
          <div>
            <div class="eyebrow" style="margin-bottom:6px;color:var(--sig-emerald);">${icon("activity", 13)}<span>FAST SWARM</span></div>
            <div style="font-weight:700;font-size:15px;margin-bottom:4px;">Quick P2P Swarm</div>
            <p class="small-text" style="margin:0 0 12px;">8 leechers across Subnets B &amp; C fetching a 10 MB file under base conditions.</p>
          </div>
          <button id="btn-quick-p2p" class="btn" style="width:100%;">${icon("play", 13)}<span>Launch Quick P2P</span></button>
        </div>

        <div class="preset-card">
          <div>
            <div class="eyebrow" style="margin-bottom:6px;color:var(--sig-amber);">${icon("database", 13)}<span>BASELINE</span></div>
            <div style="font-weight:700;font-size:15px;margin-bottom:4px;">Quick Client-Server</div>
            <p class="small-text" style="margin:0 0 12px;">HTTP/1.1 origin server serving 8 concurrent clients (10 MB) to benchmark linear bottlenecking.</p>
          </div>
          <button id="btn-quick-cs" class="btn" style="width:100%;">${icon("play", 13)}<span>Launch Quick CS</span></button>
        </div>
      </div>

      <!-- Zone 2 & 3: 60/40 Sequencer + Chaos Rack -->
      <div class="control-split">
        <!-- Left 60%: Custom Run Configurator + Experiment Matrix -->
        <div style="display:flex;flex-direction:column;gap:16px;">
          <div class="card">
            <div class="card-title">
              <span style="display:inline-flex;align-items:center;gap:6px;">${icon("sliders", 14)}<span>Custom Run Sequencer</span></span>
              <span class="mono small-text">Single Execution</span>
            </div>

            <div style="display:flex;flex-direction:column;gap:14px;">
              <div>
                <div class="meta-label">Distribution Mode</div>
                <div class="segmented-group" id="seg-mode">
                  <button type="button" class="segmented-btn active" data-val="p2p">P2P Swarm</button>
                  <button type="button" class="segmented-btn" data-val="cs">Client-Server</button>
                  <button type="button" class="segmented-btn" data-val="both">Both (P2P → CS)</button>
                </div>
              </div>

              <div class="grid-2">
                <div>
                  <div class="meta-label">Leechers (N)</div>
                  <div class="segmented-group" id="seg-n">
                    ${nValues.map((n) => `<button type="button" class="segmented-btn ${n === selN ? "active" : ""}" data-val="${n}">${n}</button>`).join("")}
                  </div>
                </div>
                <div>
                  <div class="meta-label">Payload Size</div>
                  <div class="segmented-group" id="seg-size">
                    <button type="button" class="segmented-btn active" data-val="10">10 MB</button>
                    <button type="button" class="segmented-btn" data-val="50">50 MB</button>
                    <button type="button" class="segmented-btn" data-val="100">100 MB</button>
                  </div>
                </div>
              </div>

              <div>
                <div class="meta-label">Transit Condition Preset</div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;" id="cond-pills">
                  ${conds.map((c) => `
                    <button type="button" class="filter-chip ${c.name === selCond ? "active" : ""}" data-cond="${c.name}">
                      <span>${c.name}</span>
                      <span class="chip-count mono">${c.rtt_ms}ms/${c.loss_pct}%</span>
                    </button>
                  `).join("")}
                </div>
              </div>

              <div class="form-grid">
                <div class="field"><label>RTT Override (ms)</label><input id="c-rtt" type="number" value="${conds[0]?.rtt_ms ?? 20}" min="0" max="1000"/></div>
                <div class="field"><label>Loss Override (%)</label><input id="c-loss" type="number" value="${conds[0]?.loss_pct ?? 0}" min="0" max="50" step="0.5"/></div>
                <div class="field"><label>Corrupt Prob</label><input id="c-corrupt" type="number" value="0" min="0" max="1" step="0.05"/></div>
              </div>

              <div style="display:flex;gap:10px;flex-wrap:wrap;padding-top:4px;">
                <button id="btn-start" class="btn btn-primary">${icon("play", 14)}<span>Start Configured Run</span></button>
                <button id="btn-stop" class="btn btn-danger">${icon("stop", 14)}<span>Stop Active Run</span></button>
              </div>
            </div>
          </div>

          <!-- Experiment Matrix Batch Runner -->
          <div class="card">
            <div class="card-title">
              <span>Experiment Matrix Batch Runner</span>
              <span id="exp-progress" class="badge badge-cyan" style="display:none;">0/0</span>
            </div>
            <p class="small-text" style="margin:0 0 12px;">
              Executes full P2P + CS sweeps across configured <code>N</code> values and transit conditions, appending directly to <code>results/runs.csv</code>.
            </p>
            <div class="form-grid" style="margin-bottom:12px;">
              <div class="field"><label>Repetitions</label><input id="e-reps" type="number" value="1" min="1" max="5"/></div>
              <div class="field">
                <label>Payload Profile</label>
                <select id="e-quick">
                  <option value="true">Quick (10 MB)</option>
                  <option value="false">Full (50 MB)</option>
                </select>
              </div>
            </div>
            <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
              <button id="btn-exp-start" class="btn btn-primary">${icon("play", 13)}<span>Run Matrix</span></button>
              <button id="btn-exp-stop" class="btn btn-danger">${icon("stop", 13)}<span>Cancel</span></button>
              <span id="exp-status-txt" class="mono small-text"></span>
            </div>
          </div>
        </div>

        <!-- Right 40%: Live Chaos / Fault Rack -->
        <div class="card" style="display:flex;flex-direction:column;gap:16px;">
          <div class="card-title" style="margin-bottom:0;">
            <span style="display:inline-flex;align-items:center;gap:6px;">${icon("skull", 14)}<span>Live Chaos &amp; Fault Rack</span></span>
            <span id="chaos-run-badge" class="badge badge-amber">IDLE</span>
          </div>
          <p class="small-text" style="margin:0;">
            Inject faults into the currently running swarm without restarting.
          </p>

          <div>
            <div class="meta-label">One-Click Peer Kill (Alive Leechers)</div>
            <div id="alive-peer-chips" style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">
              <span class="small-text">Start a run to populate active leechers.</span>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="btn-kill-rand" class="btn btn-danger" style="flex:1;">${icon("skull", 13)}<span>Kill Random Peer</span></button>
              <input id="kill-id" class="mono" placeholder="l3" style="width:72px;padding:6px 8px;border-radius:var(--radius-sm);border:1px solid var(--border-focus);background:var(--bg-sunken);color:var(--ink-primary);font-size:12px;" />
              <button id="btn-kill-one" class="btn btn-danger">Kill ID</button>
            </div>
          </div>

          <div style="border-top:1px solid var(--border-hair);padding-top:14px;">
            <div class="meta-label">Live Link Shaping &amp; Corruption</div>
            <div class="form-grid" style="margin-bottom:10px;">
              <div class="field"><label>Live RTT (ms)</label><input id="f-rtt" type="number" value="20" min="0" max="1000"/></div>
              <div class="field"><label>Live Loss (%)</label><input id="f-loss" type="number" value="0" min="0" max="50" step="0.5"/></div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="btn-apply-cond" class="btn" style="flex:1;">Apply RTT / Loss</button>
              <button id="btn-apply-corrupt" class="btn" style="flex:1;">Apply Corrupt Prob</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  function bindSegmented(groupId, onSelect) {
    const el = document.getElementById(groupId);
    el.querySelectorAll(".segmented-btn").forEach((b) => {
      b.addEventListener("click", () => {
        el.querySelectorAll(".segmented-btn").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        onSelect(b.dataset.val);
      });
    });
  }

  bindSegmented("seg-mode", (v) => { selMode = v; });
  bindSegmented("seg-n", (v) => { selN = Number(v); });
  bindSegmented("seg-size", (v) => { selSize = Number(v); });

  document.getElementById("cond-pills").querySelectorAll(".filter-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.getElementById("cond-pills").querySelectorAll(".filter-chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      selCond = chip.dataset.cond;
      const found = conds.find((x) => x.name === selCond);
      if (found) {
        document.getElementById("c-rtt").value = found.rtt_ms;
        document.getElementById("c-loss").value = found.loss_pct;
      }
    });
  });

  async function launch(params, msg) {
    const res = await apiPost("/api/run/start", params);
    showToast(res.ok ? msg : (res.message || "Run busy"), res.ok ? "green" : "amber");
    if (res.ok) navigate("/live");
  }

  document.getElementById("btn-poc").addEventListener("click", () =>
    launch({ poc_demo: true, n: 8, cond: "base", quick: true }, "POC Resilience Demo started")
  );
  document.getElementById("btn-quick-p2p").addEventListener("click", () =>
    launch({ mode: "p2p", n: 8, cond: "base", quick: true }, "Quick P2P N=8 started")
  );
  document.getElementById("btn-quick-cs").addEventListener("click", () =>
    launch({ mode: "cs", n: 8, cond: "base", quick: true }, "Quick CS Baseline N=8 started")
  );
  document.getElementById("btn-start").addEventListener("click", () =>
    launch({
      mode: selMode,
      n: selN,
      cond: selCond,
      file_mb: selSize,
      rtt_ms: Number(document.getElementById("c-rtt").value),
      loss_pct: Number(document.getElementById("c-loss").value),
      corrupt_prob: Number(document.getElementById("c-corrupt").value),
    }, `Started ${selMode.toUpperCase()} N=${selN}`)
  );

  document.getElementById("btn-stop").addEventListener("click", async () => {
    if (!await confirmAction({ title: "Stop active run?", message: "Collection stops now. Recorded telemetry remains available for review.", confirmLabel: "Stop run" })) return;
    await apiPost("/api/run/stop");
    showToast("Stop requested", "amber");
  });

  document.getElementById("btn-kill-rand").addEventListener("click", async () => {
    if (!await confirmAction({ title: "Kill a random peer?", message: "One active leecher will disconnect. Remaining peers continue the run.", confirmLabel: "Kill peer" })) return;
    const r = await apiPost("/api/run/kill-peer", { peer_id: "random" });
    showToast(r.ok ? `Killed ${r.peer_id}` : (r.error || "No active peers"), r.ok ? "red" : "amber");
  });

  document.getElementById("btn-kill-one").addEventListener("click", async () => {
    const pid = document.getElementById("kill-id").value.trim();
    if (!pid) return;
    if (!await confirmAction({ title: `Kill ${pid}?`, message: `This disconnects ${pid}. Remaining peers continue the run.`, confirmLabel: `Kill ${pid}` })) return;
    const r = await apiPost("/api/run/kill-peer", { peer_id: pid });
    showToast(r.ok ? `Killed ${pid}` : (r.error || "Kill failed"), r.ok ? "red" : "amber");
  });

  document.getElementById("btn-apply-cond").addEventListener("click", async () => {
    const r = await apiPost("/api/run/condition", {
      rtt_ms: Number(document.getElementById("f-rtt").value),
      loss_pct: Number(document.getElementById("f-loss").value),
    });
    showToast(r.ok ? `Applied RTT=${r.rtt_ms}ms Loss=${r.loss_pct}%` : (r.error || "No active run"), r.ok ? "cyan" : "amber");
  });

  document.getElementById("btn-apply-corrupt").addEventListener("click", async () => {
    const r = await apiPost("/api/run/corrupt", { corrupt_prob: Number(document.getElementById("c-corrupt").value) });
    showToast(r.ok ? `Applied corrupt_prob=${r.corrupt_prob}` : (r.error || "No active run"), r.ok ? "amber" : "red");
  });

  document.getElementById("btn-exp-start").addEventListener("click", async () => {
    const r = await apiPost("/api/experiments/start", {
      reps: Number(document.getElementById("e-reps").value),
      quick: document.getElementById("e-quick").value === "true",
    });
    showToast(r.ok ? "Experiment matrix started" : (r.message || "Run busy"), r.ok ? "cyan" : "amber");
    if (r.ok) navigate("/results");
  });

  document.getElementById("btn-exp-stop").addEventListener("click", async () => {
    await apiPost("/api/experiments/stop");
    showToast("Experiment matrix cancelled", "amber");
  });

  const syncChaos = (snap) => {
    const badge = document.getElementById("chaos-run-badge");
    const chipsEl = document.getElementById("alive-peer-chips");
    if (!badge || !chipsEl) return;

    const isRunning = snap?.status === "running";
    badge.textContent = isRunning ? "ACTIVE" : (snap?.status || "IDLE").toUpperCase();
    badge.className = `badge ${isRunning ? "badge-green" : "badge-amber"}`;

    const alive = Object.values(snap?.nodes || {})
      .filter((n) => n.node.startsWith("l") && !n.killed && !n.completed_at)
      .sort((a, b) => a.node.localeCompare(b.node));

    if (!isRunning || alive.length === 0) {
      chipsEl.innerHTML = `<span class="small-text">${isRunning ? "All leechers completed or killed." : "Start a run to target live leechers."}</span>`;
      return;
    }

    chipsEl.innerHTML = alive.map((n) => `
      <button type="button" class="filter-chip kill-chip" data-peer="${n.node}" title="Kill ${n.node}">
        ${icon("skull", 12)}
        <span class="mono">${n.node}</span>
      </button>
    `).join("");

    chipsEl.querySelectorAll(".kill-chip").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const pid = btn.dataset.peer;
        if (!await confirmAction({ title: `Kill ${pid}?`, message: `This disconnects ${pid}. Remaining peers continue the run.`, confirmLabel: `Kill ${pid}` })) return;
        const r = await apiPost("/api/run/kill-peer", { peer_id: pid });
        showToast(r.ok ? `Killed ${pid}` : (r.error || "Kill failed"), r.ok ? "red" : "amber");
      });
    });
  };

  unsub = store.subscribe((k, p) => { if (k === "snapshot") syncChaos(p); });
  if (store.snapshot) syncChaos(store.snapshot);

  const pollExp = async () => {
    try {
      const s = await apiGet("/api/status");
      const ex = s.experiments || {};
      const badge = document.getElementById("exp-progress");
      const txt = document.getElementById("exp-status-txt");
      if (!badge || !txt) return;
      if (ex.running) {
        badge.style.display = "inline-flex";
        badge.textContent = `${ex.done}/${ex.total}`;
        txt.textContent = ex.current || "";
      } else {
        badge.style.display = "none";
        txt.textContent = ex.done > 0 ? `Completed ${ex.total} runs` : "";
      }
    } catch (_) {}
  };
  pollExp();
  pollTimer = setInterval(pollExp, 2500);
}

export function unmount() {
  if (unsub) unsub();
  if (pollTimer) clearInterval(pollTimer);
  unsub = null; pollTimer = null;
}
