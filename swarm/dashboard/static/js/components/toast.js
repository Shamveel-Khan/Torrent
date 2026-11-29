import { icon } from "./icons.js";

export function showToast(message, variant = "cyan") {
  const container = document.getElementById("toast-container");
  if (!container) return;
  const iconName = variant === "green" ? "check" : variant === "red" ? "alert" : variant === "amber" ? "alert" : "activity";
  const el = document.createElement("div");
  el.className = `toast toast-${variant}`;
  const content = document.createElement("span");
  content.className = "toast-content";
  content.innerHTML = icon(iconName, 14);
  const label = document.createElement("span");
  label.textContent = String(message);
  content.append(label);
  el.append(content);
  container.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}
