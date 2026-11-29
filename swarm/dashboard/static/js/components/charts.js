// Precision Signal Lab — Theme-Reactive Plotly Layout Helper

export function readCssVar(name, fallback) {
  const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return val || fallback;
}

export function plotLayout(title, xTitle, yTitle, extra = {}) {
  const inkPrimary = readCssVar("--ink-primary", "#eceff4");
  const inkSecondary = readCssVar("--ink-secondary", "#9ba3b0");
  const borderHair = readCssVar("--border-hair", "#1f242d");
  const fontMono = readCssVar("--font-mono", "ui-monospace, monospace");

  return {
    title: title
      ? { text: title, font: { size: 12.5, color: inkPrimary, family: fontMono } }
      : undefined,
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: inkSecondary, size: 11, family: fontMono },
    margin: { l: 52, r: 16, t: title ? 36 : 16, b: 42 },
    xaxis: {
      title: xTitle,
      gridcolor: borderHair,
      zerolinecolor: borderHair,
      linecolor: borderHair,
    },
    yaxis: {
      title: yTitle,
      gridcolor: borderHair,
      zerolinecolor: borderHair,
      linecolor: borderHair,
    },
    legend: { orientation: "h", y: -0.24, font: { size: 11, color: inkSecondary } },
    ...extra,
  };
}
