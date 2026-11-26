import { apiGet, apiPost } from "../api.js";
import { showToast } from "../components/toast.js";

export function mount(container, store) {
  const cfg = store.config || {};
  const conds = cfg.experiment?.conditions || [{ name: "base", rtt_ms: 20, loss_pct: 0 }];
  container.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-title">Single Run Control</div>
        <div class="form-grid">
          <div class="field"><label>Mode</label><select id="c-mode"><option value="p2p">P2P Swarm</option><option value="cs">Client-Server</option><option value="both">Both (P2P then CS)</option></select></div>
          <div class="field"><label>Leechers (N)</label><select id="c-n"><option>2</option><option>4</option><option selected>8</option><option>16</option></select></div>
          <div class="field"><label>Condition</label><select id="c-cond">${conds.map((c) => `<option value="${c.name}">${c.name} (${c.rtt_ms}ms, ${c.loss_pct}%)</option>`).join("")}</select></div>
          <div class="field"><label>File Size (MB)</label><input id="c-size" type="number" value="10" min="1" max="200"/></div>
          <div class="field"><label>RTT (ms)</label><input id="c-rtt" type="number" value="20" min="0" max="1000"/></div>
          <div class="field"><label>Loss (%)</label><input id="c-loss" type="number" value="0" min="0" max="50" step="0.5"/></div>
          <div class="field"><label>Corrupt Prob</label><input id="c-corrupt" type="number" value="0" min="0" max="1" step="0.05"/></div>
        </div>
        <div style="display:flex;gap:10px;margin-top:14px;flex-wrap:wrap;">
          <button id="btn-start" class="btn btn-primary">Start Run</button>
          <button id="btn-poc" class="btn">Run POC Demo</button>
          <button id="btn-stop" class="btn btn-danger">Stop</button>
        </div>
      </div>

      <div class="card">
        <div class="card-title">Mid-Run Faults &amp; Live Shaping</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px;">
          <button id="btn-kill-rand" class="btn btn-danger">Kill Random Peer</button>
          <input id="kill-id" placeholder="l3" style="padding:6px 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg);color:var(--text);width:80px;"/>
          <button id="btn-kill-one" class="btn btn-danger">Kill Peer</button>
        </div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button id="btn-apply-cond" class="btn">Apply RTT/Loss Now</button>
          <button id="btn-apply-corrupt" class="btn">Apply Corrupt Prob</button>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top:16px;">
      <div class="card-title">
        <span>Experiment Matrix Runner</span>
        <span id="exp-progress" class="mono small-text">Idle</span>
      </div>
      <div class="form-grid" style="margin-bottom:12px;">
        <div class="field"><label>Reps</label><input id="e-reps" type="number" value="1" min="1" max="5"/></div>
        <div class="field"><label>Quick (10 MB)</label><select id="e-quick"><option value="true">Yes (10 MB)</option><option value="false">No (50 MB)</option></select></div>
      </div>
      <div style="display:flex;gap:10px;">
        <button id="btn-exp-start" class="btn btn-primary">Run Experiment Matrix</button>
        <button id="btn-exp-stop" class="btn btn-danger">Cancel Matrix</button>
      </div>
    </div>
  `;

  document.getElementById("c-cond").addEventListener("change", (e) => {
    const c = conds.find((x) => x.name === e.target.value);
    if (c) {
      document.getElementById("c-rtt").value = c.rtt_ms;
      document.getElementById("c-loss").value = c.loss_pct;
    }
  });

  document.getElementById("btn-start").addEventListener("click", async () => {
    const res = await apiPost("/api/run/start", {
      mode: document.getElementById("c-mode").value,
      n: Number(document.getElementById("c-n").value),
      cond: document.getElementById("c-cond").value,
      file_mb: Number(document.getElementById("c-size").value),
      rtt_ms: Number(document.getElementById("c-rtt").value),
      loss_pct: Number(document.getElementById("c-loss").value),
      corrupt_prob: Number(document.getElementById("c-corrupt").value),
    });
    showToast(res.ok ? "Run started" : res.message, res.ok ? "cyan" : "red");
    if (res.ok) location.hash = "#/live";
  });

  document.getElementById("btn-poc").addEventListener("click", async () => {
    const res = await apiPost("/api/run/start", { poc_demo: true, n: 8, cond: "base", file_mb: 50 });
    showToast(res.ok ? "POC Demo started (P2P N=8 + auto-kill -> CS)" : res.message, res.ok ? "cyan" : "red");
    if (res.ok) location.hash = "#/live";
  });

  document.getElementById("btn-stop").addEventListener("click", async () => {
    await apiPost("/api/run/stop");
    showToast("Stop requested", "amber");
  });

  document.getElementById("btn-kill-rand").addEventListener("click", async () => {
    const r = await apiPost("/api/run/kill-peer", { peer_id: "random" });
    showToast(r.ok ? `Killed ${r.peer_id}` : r.error, r.ok ? "red" : "amber");
  });

  document.getElementById("btn-kill-one").addEventListener("click", async () => {
    const pid = document.getElementById("kill-id").value.trim();
    if (!pid) return;
    const r = await apiPost("/api/run/kill-peer", { peer_id: pid });
    showToast(r.ok ? `Killed ${pid}` : r.error, r.ok ? "red" : "amber");
  });

  document.getElementById("btn-apply-cond").addEventListener("click", async () => {
    const r = await apiPost("/api/run/condition", {
      rtt_ms: Number(document.getElementById("c-rtt").value),
      loss_pct: Number(document.getElementById("c-loss").value),
    });
    showToast(r.ok ? `Applied RTT=${r.rtt_ms}ms Loss=${r.loss_pct}%` : r.error, "cyan");
  });

  document.getElementById("btn-apply-corrupt").addEventListener("click", async () => {
    const r = await apiPost("/api/run/corrupt", { corrupt_prob: Number(document.getElementById("c-corrupt").value) });
    showToast(r.ok ? `Applied corrupt_prob=${r.corrupt_prob}` : r.error, "amber");
  });

  document.getElementById("btn-exp-start").addEventListener("click", async () => {
    const r = await apiPost("/api/experiments/start", {
      reps: Number(document.getElementById("e-reps").value),
      quick: document.getElementById("e-quick").value === "true",
    });
    showToast(r.ok ? "Experiment matrix started" : r.message, r.ok ? "cyan" : "red");
  });

  document.getElementById("btn-exp-stop").addEventListener("click", async () => {
    await apiPost("/api/experiments/stop");
    showToast("Experiment matrix cancelled", "amber");
  });

  apiGet("/api/status").then((s) => {
    const ex = s.experiments || {};
    document.getElementById("exp-progress").textContent = ex.running ? `${ex.done}/${ex.total}: ${ex.current}` : "Idle";
  });
}

export function unmount() {}
