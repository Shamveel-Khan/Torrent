let unsub = null;
let paused = false;

const TYPE_BADGE = {
  HANDSHAKE: "badge-violet",
  BITFIELD: "badge-cyan",
  REQUEST: "badge-amber",
  PIECE: "badge-green",
  HAVE: "badge-cyan",
};

export function mount(container, store) {
  container.innerHTML = `
    <div class="card">
      <div class="card-title">
        <span>Protocol Inspector (Wire Frames)</span>
        <div style="display:flex;gap:8px;align-items:center;">
          <select id="insp-type"><option value="">All Types</option><option>HANDSHAKE</option><option>BITFIELD</option><option>REQUEST</option><option>PIECE</option><option>HAVE</option></select>
          <input id="insp-node" placeholder="Filter node (e.g. l1)" style="padding:6px 10px;border-radius:8px;border:1px solid var(--border);background:var(--bg);color:var(--text);width:150px;" />
          <button id="insp-pause" class="btn">Pause</button>
        </div>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>t (s)</th><th>Node</th><th>Dir</th><th>Peer</th><th>Type</th><th>Chunk</th><th>Size</th></tr></thead>
          <tbody id="insp-tbody"></tbody>
        </table>
      </div>
    </div>
    <div id="insp-detail" class="card" style="margin-top:16px;">
      <div class="card-title">Frame Spec &amp; Header Breakdown</div>
      <div id="insp-detail-body" class="small-text">Click any row above to inspect its wire format `[4B len][1B type][payload]`.</div>
    </div>
  `;

  document.getElementById("insp-pause").addEventListener("click", (e) => {
    paused = !paused;
    e.target.textContent = paused ? "Resume" : "Pause";
    if (!paused) render(store.messages);
  });
  document.getElementById("insp-type").addEventListener("change", () => render(store.messages));
  document.getElementById("insp-node").addEventListener("input", () => render(store.messages));

  const render = (msgs) => {
    if (paused) return;
    const tFilter = document.getElementById("insp-type").value;
    const nFilter = document.getElementById("insp-node").value.trim().toLowerCase();
    const filtered = (msgs || []).filter((m) =>
      (!tFilter || m.mtype === tFilter) &&
      (!nFilter || m.node.toLowerCase().includes(nFilter) || (m.peer || "").toLowerCase().includes(nFilter))
    ).slice(-120).reverse();

    const tbody = document.getElementById("insp-tbody");
    tbody.innerHTML = filtered.map((m, i) => `
      <tr data-idx="${i}" style="cursor:pointer;">
        <td class="mono">${(m.t_rel ?? 0).toFixed(2)}</td>
        <td class="mono">${m.node}</td>
        <td>${m.dir}</td>
        <td class="mono">${m.peer}</td>
        <td><span class="badge ${TYPE_BADGE[m.mtype] || "badge-cyan"}">${m.mtype}</span></td>
        <td class="mono">${m.index ?? "-"}</td>
        <td class="mono">${m.size} B</td>
      </tr>
    `).join("");

    tbody.querySelectorAll("tr").forEach((tr) => {
      tr.addEventListener("click", () => {
        const m = filtered[Number(tr.dataset.idx)];
        const lenHex = ((m.size - 4) >>> 0).toString(16).padStart(8, "0");
        const codeMap = { HANDSHAKE: "00", BITFIELD: "01", REQUEST: "02", PIECE: "03", HAVE: "04" };
        document.getElementById("insp-detail-body").innerHTML = `
          <p><b>Frame:</b> ${m.node} ${m.dir === "tx" ? "->" : "<-"} ${m.peer} | <b>Type:</b> ${m.mtype} | <b>Total Size:</b> ${m.size} bytes</p>
          <p class="mono">Header Hex: [${lenHex}] [${codeMap[m.mtype] || "??"}] ${m.index !== null && m.index !== undefined ? `[index=${m.index}]` : ""}</p>
        `;
      });
    });
  };

  unsub = store.subscribe((k) => { if (k === "msg") render(store.messages); });
  render(store.messages);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null; paused = false;
}
