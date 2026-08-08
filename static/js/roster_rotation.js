(function () {
  "use strict";

  function resetRotationForm(form) {
    form.dataset.submitting = "false";
    var button = form.querySelector('button[type="submit"]');
    if (!button) return;
    button.disabled = false;
    button.removeAttribute("aria-busy");
    if (button.dataset.idleLabel) button.textContent = button.dataset.idleLabel;
  }

  function bindRotationForms() {
    var shell = document.querySelector("[data-rotation-ui]");
    if (!shell || shell.dataset.rotationBound === "true") return;
    shell.dataset.rotationBound = "true";

    shell.querySelectorAll("form").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        var message = form.dataset.confirm;
        if (message && !window.confirm(message)) {
          event.preventDefault();
          return;
        }
        if (form.dataset.submitting === "true") {
          event.preventDefault();
          return;
        }
        form.dataset.submitting = "true";
        var button = form.querySelector('button[type="submit"]');
        if (button) {
          if (!button.dataset.idleLabel) button.dataset.idleLabel = button.textContent;
          button.disabled = true;
          button.setAttribute("aria-busy", "true");
          if (form.hasAttribute("data-rotation-apply")) {
            button.textContent = "Menerapkan…";
          }
        }
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindRotationForms, { once: true });
  } else {
    bindRotationForms();
  }

  window.addEventListener("pageshow", function () {
    var shell = document.querySelector("[data-rotation-ui]");
    if (!shell) return;
    shell.querySelectorAll("form[data-submitting='true']").forEach(resetRotationForm);
    bindRotationForms();
  });
})();
