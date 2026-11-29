// Precision Signal Lab — Submission Dossier & Capture Vault (/evidence)
import { apiGet } from "../api.js";
import { icon } from "../components/icons.js";
import { showToast } from "../components/toast.js";

export function mount(container, _store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });

  container.innerHTML = `
    <div class="evidence-workbench">
      <!-- Dynamic Readiness Checklist -->
      <div class="card" style="margin-bottom:16px;">
        <div class="card-title">
          <span>Submission Readiness Dossier</span>
          <span id="ev-score" class="badge badge-cyan">Checking…</span>
        </div>
        <div id="ev-checklist" class="checklist-grid"></div>
      </div>

      <div class="grid-2">
        <!-- Packet Captures & Dissector -->
        <div class="card">
          <div class="card-title">
            <span>Packet Captures (.pcapng)</span>
            <a href="/tools/p2pswarm.lua" class="btn btn-primary" style="text-decoration:none;">
              ${icon("download", 13)}<span>p2pswarm.lua</span>
            </a>
          </div>
          <p class="small-text" style="margin:0 0 12px;">
            Custom Wireshark Lua dissector auto-registers on TCP <code>6881</code>.
          </p>
          <div id="cap-list" style="margin-bottom:14px;">Loading…</div>

          <div class="meta-label">Quick Wireshark / tshark Commands</div>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <div class="cmd-row">
              <code class="small-text">wireshark --lua-script tools/p2pswarm.lua</code>
              <button type="button" class="btn btn-ghost copy-cmd" data-cmd="wireshark --lua-script tools/p2pswarm.lua" style="padding:4px 8px;">${icon("copy", 13)}</button>
            </div>
            <div class="cmd-row">
              <code class="small-text">sudo -E .venv/bin/python -m swarm mn capture-evidence</code>
              <button type="button" class="btn btn-ghost copy-cmd" data-cmd="sudo -E .venv/bin/python -m swarm mn capture-evidence" style="padding:4px 8px;">${icon("copy", 13)}</button>
            </div>
          </div>
        </div>

        <!-- Annotated Screenshots Lightbox Gallery -->
        <div class="card">
          <div class="card-title">
            <span>Annotated Screenshots</span>
            <span class="mono small-text">docs/screenshots/</span>
          </div>
          <div id="scr-gallery">Loading…</div>
        </div>
      </div>
    </div>

    <!-- Lightbox Modal -->
    <div id="scr-modal" class="lightbox-modal hidden" role="dialog" aria-modal="true">
      <div class="lightbox-inner">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
          <span id="scr-modal-title" class="mono small-text"></span>
          <button id="scr-modal-close" class="btn btn-ghost">${icon("x", 15)}</button>
        </div>
        <img id="scr-modal-img" src="" alt="" style="max-width:100%;max-height:80vh;border-radius:var(--radius-sm);border:1px solid var(--border-hair);" />
      </div>
    </div>
  `;

  container.querySelectorAll(".copy-cmd").forEach((btn) => {
    btn.addEventListener("click", () => {
      navigator.clipboard?.writeText(btn.dataset.cmd).catch(() => {});
      showToast("Command copied", "cyan");
    });
  });

  const modal = document.getElementById("scr-modal");
  document.getElementById("scr-modal-close").addEventListener("click", () => modal.classList.add("hidden"));
  modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.add("hidden"); });

  Promise.all([
    apiGet("/api/captures").catch(() => ({ captures: [], screenshots: [] })),
    apiGet("/api/results").catch(() => ({ runs: [] })),
  ]).then(([capData, resData]) => {
    const caps = capData.captures || [];
    const scrs = capData.screenshots || [];
    const runs = resData.runs || [];
    const mnRuns = runs.filter((r) => r.backend === "mininet");

    const checks = [
      { ok: true, label: "Wire Protocol Spec & Lua Dissector", detail: "docs/PROTOCOL.md + tools/p2pswarm.lua" },
      { ok: runs.length > 0, label: "Benchmark Runs Logged", detail: `${runs.length} run(s) in results/runs.csv` },
      { ok: mnRuns.length > 0, label: "Mininet Graded Runs", detail: mnRuns.length > 0 ? `${mnRuns.length} Mininet run(s)` : "Run on Linux with --backend mininet" },
      { ok: caps.length > 0, label: "Packet Captures (.pcapng)", detail: caps.length > 0 ? `${caps.length} capture file(s)` : "Run mn capture-evidence" },
      { ok: scrs.length > 0, label: "Annotated Screenshots", detail: scrs.length > 0 ? `${scrs.length} image(s)` : "Add PNGs to docs/screenshots/" },
    ];

    const ready = checks.filter((c) => c.ok).length;
    document.getElementById("ev-score").textContent = `${ready} / ${checks.length} Ready`;
    document.getElementById("ev-checklist").innerHTML = checks.map((c) => `
      <div class="check-item ${c.ok ? "check-ok" : ""}">
        <span style="color:${c.ok ? "var(--sig-emerald)" : "var(--ink-muted)"};display:inline-flex;">
          ${icon(c.ok ? "check" : "alert", 15)}
        </span>
        <div>
          <div style="font-weight:600;font-size:13px;">${c.label}</div>
          <div class="mono small-text">${c.detail}</div>
        </div>
      </div>
    `).join("");

    document.getElementById("cap-list").innerHTML = caps.length
      ? `<div style="display:flex;flex-direction:column;gap:6px;">${caps.map((c) => `
          <div class="cmd-row">
            <a href="/captures/${c.name}" class="mono" style="color:var(--sig-teal);text-decoration:none;">${c.name}</a>
            <span class="mono small-text">${(c.size / 1024).toFixed(1)} KB</span>
          </div>`).join("")}</div>`
      : `<div class="small-text" style="padding:10px;background:var(--bg-sunken);border:1px solid var(--border-hair);border-radius:var(--radius-sm);">No <code>.pcapng</code> files captured yet.</div>`;

    const gal = document.getElementById("scr-gallery");
    if (!scrs.length) {
      gal.innerHTML = `<div class="small-text" style="padding:10px;background:var(--bg-sunken);border:1px solid var(--border-hair);border-radius:var(--radius-sm);">No screenshots found in <code>docs/screenshots/</code> yet.</div>`;
    } else {
      gal.innerHTML = `<div class="scr-grid">${scrs.map((s) => `
        <button type="button" class="scr-thumb" data-src="/screenshots/${s.name}" data-name="${s.name}">
          <img src="/screenshots/${s.name}" alt="${s.name}" />
          <span class="mono small-text">${s.name}</span>
        </button>`).join("")}</div>`;

      gal.querySelectorAll(".scr-thumb").forEach((btn) => {
        btn.addEventListener("click", () => {
          document.getElementById("scr-modal-img").src = btn.dataset.src;
          document.getElementById("scr-modal-title").textContent = btn.dataset.name;
          modal.classList.remove("hidden");
        });
      });
    }
  });
}

export function unmount() {}
