// Small dependency-free accessible confirmation dialog for destructive controls.
let restoreFocus = null;

export function confirmAction({ title, message, confirmLabel = "Confirm" }) {
  restoreFocus = document.activeElement;
  return new Promise((resolve) => {
    const dialog = document.createElement("div");
    dialog.className = "confirm-backdrop";
    dialog.innerHTML = `
      <section class="confirm-dialog" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" aria-describedby="confirm-message">
        <h2 id="confirm-title">${escapeHtml(title)}</h2>
        <p id="confirm-message">${escapeHtml(message)}</p>
        <div class="confirm-actions">
          <button type="button" class="btn" data-cancel>Cancel</button>
          <button type="button" class="btn btn-danger" data-confirm>${escapeHtml(confirmLabel)}</button>
        </div>
      </section>`;
    document.body.append(dialog);
    const cancel = dialog.querySelector("[data-cancel]");
    const confirm = dialog.querySelector("[data-confirm]");
    const close = (answer) => {
      document.removeEventListener("keydown", onKey);
      dialog.remove();
      restoreFocus?.focus?.();
      resolve(answer);
    };
    const onKey = (event) => {
      if (event.key === "Escape") { event.preventDefault(); close(false); }
      if (event.key === "Tab") {
        event.preventDefault();
        (document.activeElement === cancel ? confirm : cancel).focus();
      }
    };
    cancel.addEventListener("click", () => close(false));
    confirm.addEventListener("click", () => close(true));
    dialog.addEventListener("click", (event) => { if (event.target === dialog) close(false); });
    document.addEventListener("keydown", onKey);
    confirm.focus();
  });
}

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>'"]/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" }[char]));
}
