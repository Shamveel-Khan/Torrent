import { apiGet } from "../api.js";

export function mount(container) {
  container.innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-title">
          <span>Packet Captures (.pcapng)</span>
          <a href="/tools/p2pswarm.lua" class="btn btn-primary" style="text-decoration:none;">Download p2pswarm.lua</a>
        </div>
        <ul id="cap-list" class="small-text" style="padding-left:18px;">Loading...</ul>
      </div>
      <div class="card">
        <div class="card-title">Annotated Screenshots (docs/screenshots/)</div>
        <div id="scr-gallery" class="small-text">Loading...</div>
      </div>
    </div>
  `;

  apiGet("/api/captures").then((data) => {
    const caps = data.captures || [];
    document.getElementById("cap-list").innerHTML = caps.length
      ? caps.map((c) => `<li><a href="/captures/${c.name}" style="color:var(--cyan);">${c.name}</a> (${(c.size / 1024).toFixed(1)} KB)</li>`).join("")
      : "<li>No .pcapng captures yet. Run <code>sudo -E .venv/bin/python -m swarm mn capture-evidence</code> on Linux.</li>";

    const scrs = data.screenshots || [];
    document.getElementById("scr-gallery").innerHTML = scrs.length
      ? scrs.map((s) => `<div style="margin-bottom:12px;"><img src="/screenshots/${s.name}" style="max-width:100%;border-radius:8px;border:1px solid var(--border);"/><div>${s.name}</div></div>`).join("")
      : "No screenshots in <code>docs/screenshots/</code> yet.";
  });
}

export function unmount() {}
