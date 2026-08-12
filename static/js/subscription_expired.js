(() => {
  const overlay = document.querySelector("[data-subscription-expired-alert]");
  const dialog = overlay?.querySelector("[data-subscription-expired-dialog]");
  if (!overlay || !dialog) return;

  document.querySelectorAll(".sidebar, .topbar").forEach((element) => {
    element.inert = true;
    element.setAttribute("aria-hidden", "true");
  });

  const focusable = Array.from(
    dialog.querySelectorAll(
      'a[href], button:not([disabled]), input:not([type="hidden"]):not([disabled])'
    )
  );

  window.requestAnimationFrame(() => dialog.focus());
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      return;
    }
    if (event.key !== "Tab" || !focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });
})();
