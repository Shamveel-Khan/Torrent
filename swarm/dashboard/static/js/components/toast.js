import { icon } from "./icons.js";

export function showToast(message, variant = "cyan") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const iconName = variant === "green" ? "check" : variant === "red" ? "alert" : variant === "amber" ? "alert" : "activity";
  const el = document.createElement("div");
  el.className = `toast toast-${variant}`;
  el.innerHTML = `
    <span style="display:inline-flex;align-items:center;gap:8px;">
      ${icon(iconName, 14)}
      <span>${message}</span>
    </span>
  `;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}
