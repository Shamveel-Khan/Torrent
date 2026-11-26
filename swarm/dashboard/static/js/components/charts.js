// Plotly.js helper wrappers with consistent dark/light styling
export function plotLayout(title, xTitle, yTitle, extra = {}) {
  const isLight = document.documentElement.dataset.theme === "light";
  return {
    title: { text: title, font: { size: 13, color: isLight ? "#0f172a" : "#e2e8f0" } },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: isLight ? "#334155" : "#94a3b8", size: 11 },
    margin: { l: 52, r: 18, t: 38, b: 42 },
    xaxis: { title: xTitle, gridcolor: "rgba(148,163,184,0.12)" },
    yaxis: { title: yTitle, gridcolor: "rgba(148,163,184,0.12)" },
    legend: { orientation: "h", y: -0.22 },
    ...extra,
  };
}
