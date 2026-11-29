// Precision Signal Lab — Dual-Mode Application Shell (Landing vs Workbench)
import { icon } from "./icons.js";

export const NAV_GROUPS = [
  {
    label: "Observe",
    items: [
      { route: "live", path: "/live", label: "Live Swarm", icon: "activity" },
      { route: "chunks", path: "/chunks", label: "Chunk Map", icon: "grid" },
      { route: "metrics", path: "/metrics", label: "Metrics", icon: "chart" },
    ],
  },
  {
    label: "Explain",
    items: [
      { route: "topology", path: "/topology", label: "Topology", icon: "network" },
      { route: "inspector", path: "/inspector", label: "Protocol Inspector", icon: "terminal" },
    ],
  },
  {
    label: "Operate",
    items: [
      { route: "control", path: "/control", label: "Run Control", icon: "sliders" },
    ],
  },
  {
    label: "Evaluate",
    items: [
      { route: "results", path: "/results", label: "Results", icon: "database" },
      { route: "evidence", path: "/evidence", label: "Evidence", icon: "folder" },
    ],
  },
];

export function renderLandingShell(root, { navigate, onQuickDemo, onToggleTheme, theme }) {
  root.innerHTML = `
    <div class="landing-shell">
      <header class="landing-nav">
        <div class="landing-nav-inner">
          <a href="/" data-nav="/" class="brand-link">
            <span class="brand-mark">${icon("network", 14)}</span>
            <span>P2P Swarm</span>
            <span id="backend-badge" class="badge badge-amber">EMULATED</span>
          </a>
          <nav class="landing-nav-links" aria-label="Workbench navigation">
            <a href="#how-it-works">How it works</a>
            <a href="/live" data-nav="/live">Explore workspace</a>
          </nav>
          <div class="landing-nav-actions">
            <button id="btn-theme" class="btn btn-ghost" title="Toggle Theme">
              ${icon(theme === "dark" ? "sun" : "moon", 15)}
              <span>${theme === "dark" ? "Blueprint" : "Slate"}</span>
            </button>
            <button id="btn-quick-poc" class="btn btn-primary">
              ${icon("zap", 14)}
              <span>Run 10 MB demo</span>
            </button>
            <a href="/live" data-nav="/live" class="btn">
              <span>Workbench</span>
              ${icon("arrowRight", 14)}
            </a>
          </div>
        </div>
      </header>
      <main id="view-container"></main>
    </div>
  `;

  bindCommonShellEvents(root, { navigate, onQuickDemo, onToggleTheme });
}

export function renderWorkbenchShell(root, { route, navigate, onQuickDemo, onToggleTheme, onToggleDemoMode, theme }) {
  const navHtml = NAV_GROUPS.map((grp) => `
    <div class="sidebar-section-label">${grp.label}</div>
    <nav class="nav-list">
      ${grp.items.map((it) => `
        <a href="${it.path}" data-nav="${it.path}" class="nav-item ${route === it.route ? "active" : ""}" data-route="${it.route}" title="${it.label}">
          <span class="nav-icon">${icon(it.icon, 16)}</span>
          <span class="nav-text">${it.label}</span>
        </a>
      `).join("")}
    </nav>
  `).join("");

  root.innerHTML = `
    <div id="app" class="workbench-shell">
      <header class="wb-topbar">
        <div class="wb-topbar-left">
          <button id="btn-mobile-nav" class="btn btn-ghost wb-mobile-toggle" title="Toggle navigation" aria-label="Toggle navigation">
            ${icon("menu", 16)}
          </button>
          <a href="/" data-nav="/" class="brand-link" title="Back to Overview">
            <span class="brand-mark">${icon("network", 14)}</span>
            <span>P2P Swarm</span>
          </a>
          <span id="backend-badge" class="badge badge-amber">EMULATED</span>
          <span id="status-pill" class="pill pill-idle" role="status" aria-live="polite"><span class="status-dot"></span><span>IDLE</span></span>
          <span id="elapsed-timer" class="timer">0.0 s</span>
        </div>
        <div class="wb-topbar-right">
          <button id="header-context-action" class="btn btn-primary" data-nav="/control">
            <span>Configure run</span>
          </button>
          <button id="btn-demo-mode" class="btn" title="Full-screen Presentation Mode">
            ${icon("maximize", 14)}
            <span>Cinema</span>
          </button>
          <button id="btn-theme" class="btn btn-ghost" title="Toggle Dark/Light Theme">
            ${icon(theme === "dark" ? "sun" : "moon", 15)}
          </button>
        </div>
      </header>

      <div id="demo-kpis" class="demo-kpis hidden">
        <div class="kpi-card"><span class="kpi-label">Elapsed</span><span id="kpi-elapsed" class="kpi-val">0.0 s</span></div>
        <div class="kpi-card"><span class="kpi-label">Completed</span><span id="kpi-completed" class="kpi-val">0 / 0</span></div>
        <div class="kpi-card"><span class="kpi-label">Aggregate Rate</span><span id="kpi-rate" class="kpi-val">0.0 Mbps</span></div>
        <div class="kpi-card"><span class="kpi-label">Seed Share</span><span id="kpi-seed-share" class="kpi-val">100%</span></div>
        <button id="btn-exit-demo" class="btn btn-primary">${icon("x", 14)}<span>Exit Cinema</span></button>
      </div>

      <div class="wb-workspace">
        <button id="wb-nav-backdrop" class="wb-nav-backdrop" aria-label="Close navigation"></button>
        <aside id="wb-sidebar" class="wb-sidebar">
          ${navHtml}
          <div class="sidebar-footer">
            <div class="meta-label">Active Run</div>
            <div id="sidebar-run-id" class="mono small-text run-id">None</div>
            <a href="/" data-nav="/" class="btn btn-ghost sidebar-home">
              ${icon("compass", 14)}
              <span>Overview / Home</span>
            </a>
          </div>
        </aside>
        <main id="view-container" class="main-content"></main>
      </div>
    </div>
  `;

  bindCommonShellEvents(root, { navigate, onQuickDemo, onToggleTheme });

  const mobileBtn = document.getElementById("btn-mobile-nav");
  const sidebar = document.getElementById("wb-sidebar");
  if (mobileBtn && sidebar) {
    const backdrop = document.getElementById("wb-nav-backdrop");
    const closeNav = () => {
      sidebar.classList.remove("mobile-open");
      backdrop?.classList.remove("visible");
      mobileBtn.setAttribute("aria-expanded", "false");
      mobileBtn.focus();
    };
    mobileBtn.setAttribute("aria-expanded", "false");
    mobileBtn.addEventListener("click", () => {
      const open = sidebar.classList.toggle("mobile-open");
      backdrop?.classList.toggle("visible", open);
      mobileBtn.setAttribute("aria-expanded", String(open));
    });
    backdrop?.addEventListener("click", closeNav);
    document.addEventListener("keydown", (event) => { if (event.key === "Escape" && sidebar.classList.contains("mobile-open")) closeNav(); });
    sidebar.querySelectorAll("a[data-nav]").forEach((a) => {
      a.addEventListener("click", closeNav);
    });
  }

  const demoBtn = document.getElementById("btn-demo-mode");
  const exitBtn = document.getElementById("btn-exit-demo");
  if (demoBtn) demoBtn.addEventListener("click", () => onToggleDemoMode(true));
  if (exitBtn) exitBtn.addEventListener("click", () => onToggleDemoMode(false));
}

function bindCommonShellEvents(root, { navigate, onQuickDemo, onToggleTheme }) {
  root.querySelectorAll("a[data-nav]").forEach((a) => {
    a.addEventListener("click", (e) => {
      e.preventDefault();
      navigate(a.getAttribute("data-nav"));
    });
  });

  const quickBtn = document.getElementById("btn-quick-poc");
  if (quickBtn) quickBtn.addEventListener("click", () => onQuickDemo(quickBtn));

  const contextAction = document.getElementById("header-context-action");
  if (contextAction) contextAction.addEventListener("click", () => navigate(contextAction.dataset.nav || "/control"));

  const themeBtn = document.getElementById("btn-theme");
  if (themeBtn) themeBtn.addEventListener("click", onToggleTheme);
}

export function syncShellMetrics(snap, config) {
  const badge = document.getElementById("backend-badge");
  if (badge && config && config.backend) {
    const isMn = config.backend === "mininet";
    badge.textContent = isMn ? "MININET" : "EMULATED";
    badge.className = `badge ${isMn ? "badge-green" : "badge-amber"}`;
  }
  if (!snap) return;

  const pill = document.getElementById("status-pill");
  const timer = document.getElementById("elapsed-timer");
  const runIdEl = document.getElementById("sidebar-run-id");
  const st = snap.status || "idle";

  if (pill) {
    pill.className = `pill pill-${st}`;
    pill.innerHTML = `<span class="status-dot"></span><span>${st.toUpperCase()}</span>`;
  }
  if (timer) timer.textContent = `${(snap.elapsed_s || 0).toFixed(1)} s`;
  if (runIdEl) runIdEl.textContent = snap.run_id || "None";
  const contextAction = document.getElementById("header-context-action");
  if (contextAction) {
    const action = st === "running" ? ["View live run", "/live"] : st === "finished" ? ["Review result", "/results"] : ["Configure run", "/control"];
    contextAction.textContent = action[0];
    contextAction.dataset.nav = action[1];
  }

  const nodes = Object.values(snap.nodes || {});
  const leechers = nodes.filter((n) => n.node.startsWith("l"));
  const doneCount = leechers.filter((n) => n.completed_at).length;
  const aggMbps = nodes.reduce((a, n) => a + (n.up_rate_bps || 0), 0) / 1e6;
  const lastSeries = (snap.series || []).slice(-1)[0];
  const seedShare = lastSeries ? `${(lastSeries.seed_share * 100).toFixed(1)}%` : "100%";

  const setText = (id, v) => {
    const el = document.getElementById(id);
    if (el) el.textContent = v;
  };
  setText("kpi-elapsed", `${(snap.elapsed_s || 0).toFixed(1)} s`);
  setText("kpi-completed", `${doneCount} / ${leechers.length}`);
  setText("kpi-rate", `${aggMbps.toFixed(1)} Mbps`);
  setText("kpi-seed-share", seedShare);
}
