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

  function bindCrewStartPosition(shell) {
    var templateSelect = shell.querySelector("[data-rotation-crew-template]");
    var positionSelect = shell.querySelector("[data-rotation-start-position]");
    if (!templateSelect || !positionSelect || positionSelect.dataset.bound === "true") return;
    positionSelect.dataset.bound = "true";

    function updatePositions() {
      var selected = templateSelect.options[templateSelect.selectedIndex];
      var pattern = [];
      try {
        pattern = JSON.parse((selected && selected.dataset.pattern) || "[]");
      } catch (_error) {
        pattern = [];
      }
      positionSelect.replaceChildren();
      if (!pattern.length) {
        var emptyOption = document.createElement("option");
        emptyOption.value = "";
        emptyOption.textContent = "Pilih template terlebih dahulu";
        positionSelect.appendChild(emptyOption);
        return;
      }
      var occurrenceByShift = {};
      pattern.forEach(function (day, index) {
        var shiftKey = String(day.shift_id || day.shift_code || day.shift_name || index);
        occurrenceByShift[shiftKey] = (occurrenceByShift[shiftKey] || 0) + 1;
        var option = document.createElement("option");
        option.value = String(index);
        option.textContent = "Hari " + (index + 1) + " · "
          + (day.shift_name || day.shift_code || "Shift") + " · hari ke-"
          + occurrenceByShift[shiftKey];
        positionSelect.appendChild(option);
      });
    }

    templateSelect.addEventListener("change", updatePositions);
    updatePositions();
  }

  function bindRotationForms() {
    var shell = document.querySelector("[data-rotation-ui]");
    if (!shell || shell.dataset.rotationBound === "true") return;
    shell.dataset.rotationBound = "true";
    bindCrewStartPosition(shell);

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
