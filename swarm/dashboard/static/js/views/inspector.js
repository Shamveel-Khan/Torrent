// Precision Signal Lab — Wireshark-Inspired Protocol Wire Analyzer (/inspector)
import { icon } from "../components/icons.js";
import { showToast } from "../components/toast.js";

let unsub = null;
let paused = false;
let activeTypes = new Set(); // empty = all types
let selectedMsg = null;
let lastRenderedLen = 0;

const TYPES = ["HANDSHAKE", "BITFIELD", "REQUEST", "PIECE", "HAVE"];
const TYPE_BADGE = {
  HANDSHAKE: "badge-violet",
  BITFIELD: "badge-cyan",
  REQUEST: "badge-amber",
  PIECE: "badge-green",
  HAVE: "badge-cyan",
};
const TYPE_CODE = {
  HANDSHAKE: { hex: "00", code: 0, desc: 'P2PSWARM1 (9B) + file_id (32B) + peer_id (20B)' },
  BITFIELD:  { hex: "01", code: 1, desc: 'Packed MSB-first bitfield (ceil(num_chunks / 8) bytes)' },
  REQUEST:   { hex: "02", code: 2, desc: '!I chunk_index (4B big-endian)' },
  PIECE:     { hex: "03", code: 3, desc: '!I chunk_index (4B) + chunk payload (up to 256 KiB)' },
  HAVE:      { hex: "04", code: 4, desc: '!I chunk_index (4B big-endian)' },
};

export function mount(container, store, ctx) {
  const navigate = ctx?.navigate || ((p) => { location.href = p; });
  paused = false;
  activeTypes = new Set();
  selectedMsg = null;
  lastRenderedLen = 0;

  container.innerHTML = `
    <div class="analyzer-shell">
      <!-- Top Filter Toolbar -->
      <div class="instrument-bar" style="flex-wrap:wrap;gap:10px;">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;" id="insp-chips">
          <span class="mono" style="font-size:11px;font-weight:700;color:var(--ink-muted);margin-right:4px;">WIRE FRAMES</span>
          ${TYPES.map((t) => `
            <button type="button" class="filter-chip" data-type="${t}">
              <span>${t}</span>
              <span class="chip-count mono" id="cnt-${t}">0</span>
            </button>
          `).join("")}
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <input id="insp-node" class="mono" placeholder="Filter node (e.g. l1)" style="padding:6px 10px;border-radius:var(--radius-sm);border:1px solid var(--border-focus);background:var(--bg-sunken);color:var(--ink-primary);font-size:12px;width:165px;" />
          <button id="insp-pause" class="btn">${icon("pause", 13)}<span>Pause</span></button>
          <button id="insp-clear" class="btn btn-ghost">${icon("trash", 13)}<span>Clear</span></button>
        </div>
      </div>

      <!-- Middle Packet List Pane -->
      <div class="card" style="padding:0;overflow:hidden;">
        <div id="insp-no-msgs" class="${store.messages.length ? "hidden" : ""}" style="text-align:center;padding:36px 20px;color:var(--ink-secondary);">
          <div class="eyebrow" style="justify-content:center;">${icon("terminal", 14)}<span>AWAITING WIRE TRAFFIC</span></div>
          <p style="margin:0 0 12px;">No protocol frames captured yet. Start a run to inspect live binary frames.</p>
          <a href="/control" data-nav="/control" class="btn btn-primary">Open Run Control</a>
        </div>

        <div id="insp-table-wrap" class="table-wrap" style="max-height:360px;">
          <table>
            <thead>
              <tr>
                <th>Time (s)</th>
                <th>Node</th>
                <th>Dir</th>
                <th>Peer</th>
                <th>Type</th>
                <th>Chunk</th>
                <th>Frame Size</th>
              </tr>
            </thead>
            <tbody id="insp-tbody"></tbody>
          </table>
        </div>
      </div>

      <!-- Bottom Interactive Byte-Frame Ruler -->
      <div class="card" style="margin-top:14px;">
        <div class="card-title">
          <span>Byte-Frame Ruler &amp; Decoder</span>
          <span class="mono small-text">[4B length][1B type][payload…]</span>
        </div>
        <div id="insp-detail-body" class="small-text">
          Select any frame row above to inspect its exact wire header encoding, payload layout, and Wireshark display filter.
        </div>
      </div>
    </div>
  `;

  container.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  // Type filter chips
  document.getElementById("insp-chips").querySelectorAll(".filter-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const t = chip.dataset.type;
      if (activeTypes.has(t)) activeTypes.delete(t);
      else activeTypes.add(t);
      chip.classList.toggle("active", activeTypes.has(t));
      fullRebuild(store.messages);
    });
  });

  document.getElementById("insp-pause").addEventListener("click", (e) => {
    paused = !paused;
    const btn = e.currentTarget;
    btn.innerHTML = paused
      ? `${icon("play", 13)}<span>Resume</span>`
      : `${icon("pause", 13)}<span>Pause</span>`;
    if (!paused) fullRebuild(store.messages);
  });

  document.getElementById("insp-clear").addEventListener("click", () => {
    store.messages.length = 0;
    lastRenderedLen = 0;
    selectedMsg = null;
    fullRebuild([]);
  });

  document.getElementById("insp-node").addEventListener("input", () => fullRebuild(store.messages));

  function updateCounters(msgs) {
    const counts = { HANDSHAKE: 0, BITFIELD: 0, REQUEST: 0, PIECE: 0, HAVE: 0 };
    (msgs || []).forEach((m) => {
      if (counts[m.mtype] !== undefined) counts[m.mtype]++;
    });
    for (const t of TYPES) {
      const el = document.getElementById(`cnt-${t}`);
      if (el) el.textContent = String(counts[t]);
    }
  }

  function matchesFilter(m) {
    const nFilter = (document.getElementById("insp-node")?.value || "").trim().toLowerCase();
    if (activeTypes.size > 0 && !activeTypes.has(m.mtype)) return false;
    if (nFilter && !m.node.toLowerCase().includes(nFilter) && !(m.peer || "").toLowerCase().includes(nFilter)) return false;
    return true;
  }

  function makeRow(m) {
    const tr = document.createElement("tr");
    tr.style.cursor = "pointer";
    tr.innerHTML = `
      <td class="mono">${(m.t_rel ?? 0).toFixed(3)}</td>
      <td class="mono">${m.node}</td>
      <td class="mono">${m.dir === "tx" ? "TX →" : "RX ←"}</td>
      <td class="mono">${m.peer}</td>
      <td><span class="badge ${TYPE_BADGE[m.mtype] || "badge-cyan"}">${m.mtype}</span></td>
      <td class="mono">${m.index ?? "—"}</td>
      <td class="mono">${m.size} B</td>
    `;
    tr.addEventListener("click", () => {
      selectedMsg = m;
      document.querySelectorAll("#insp-tbody tr").forEach((r) => r.classList.remove("row-selected"));
      tr.classList.add("row-selected");
      renderDetail(m);
    });
    return tr;
  }

  function renderDetail(m) {
    const spec = TYPE_CODE[m.mtype] || { hex: "??", code: "?", desc: "Unknown frame" };
    const payloadLen = Math.max(0, (m.size || 4) - 4);
    const lenHex = payloadLen.toString(16).padStart(8, "0").toUpperCase();
    const wsFilter = `p2pswarm.type == ${spec.code}`;

    document.getElementById("insp-detail-body").innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
        <div class="mono">
          <b>${m.node}</b> ${m.dir === "tx" ? "→" : "←"} <b>${m.peer}</b>
          &nbsp;·&nbsp; <span class="badge ${TYPE_BADGE[m.mtype] || "badge-cyan"}">${m.mtype}</span>
          &nbsp;·&nbsp; Total: <b>${m.size} bytes</b>
        </div>
        <button type="button" id="btn-copy-ws" class="btn" style="padding:4px 10px;font-size:12px;">
          ${icon("copy", 13)}<span>Copy Filter: <code>${wsFilter}</code></span>
        </button>
      </div>

      <div class="byte-ruler mono">
        <div class="byte-seg" style="border-color:var(--sig-amber-line);">
          <div class="byte-label">BYTES 0–3 · LENGTH (BE)</div>
          <div class="byte-hex" style="color:var(--sig-amber);">0x${lenHex} (${payloadLen} B)</div>
        </div>
        <div class="byte-seg" style="border-color:var(--sig-teal-line);">
          <div class="byte-label">BYTE 4 · TYPE</div>
          <div class="byte-hex" style="color:var(--sig-teal);">0x${spec.hex} (${m.mtype})</div>
        </div>
        <div class="byte-seg" style="flex:1;border-color:var(--sig-indigo-line);">
          <div class="byte-label">BYTES 5+ · PAYLOAD</div>
          <div class="byte-hex" style="color:var(--sig-indigo);">${m.index !== null && m.index !== undefined ? `chunk_index=${m.index} · ` : ""}${spec.desc}</div>
        </div>
      </div>
    `;

    document.getElementById("btn-copy-ws")?.addEventListener("click", () => {
      navigator.clipboard?.writeText(wsFilter).catch(() => {});
      showToast(`Copied "${wsFilter}"`, "cyan");
    });
  }

  function fullRebuild(msgs) {
    updateCounters(msgs);
    const noMsgs = document.getElementById("insp-no-msgs");
    if (noMsgs) noMsgs.classList.toggle("hidden", msgs.length > 0);
    const tbody = document.getElementById("insp-tbody");
    if (!tbody) return;
    tbody.innerHTML = "";
    const filtered = (msgs || []).filter(matchesFilter).slice(-240).reverse();
    const frag = document.createDocumentFragment();
    for (const m of filtered) frag.appendChild(makeRow(m));
    tbody.appendChild(frag);
    lastRenderedLen = (msgs || []).length;
  }

  function appendBatch(batch, allMsgs) {
    updateCounters(allMsgs);
    const noMsgs = document.getElementById("insp-no-msgs");
    if (noMsgs) noMsgs.classList.toggle("hidden", allMsgs.length > 0);
    if (paused) return;

    const tbody = document.getElementById("insp-tbody");
    if (!tbody) return;
    const matching = (batch || []).filter(matchesFilter);
    for (const m of matching) {
      tbody.insertBefore(makeRow(m), tbody.firstChild);
    }
    while (tbody.children.length > 240) {
      tbody.removeChild(tbody.lastChild);
    }
    lastRenderedLen = allMsgs.length;
  }

  unsub = store.subscribe((kind, payload) => {
    if (kind === "msg") {
      if (store.messages.length < lastRenderedLen) fullRebuild(store.messages);
      else appendBatch(payload, store.messages);
    }
  });

  fullRebuild(store.messages);
}

export function unmount() {
  if (unsub) unsub();
  unsub = null; paused = false; selectedMsg = null; lastRenderedLen = 0;
}
