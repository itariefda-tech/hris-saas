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
        option.textContent = (day.shift_name || day.shift_code || "Shift")
          + " · urutan " + occurrenceByShift[shiftKey];
        positionSelect.appendChild(option);
      });
    }

    templateSelect.addEventListener("change", updatePositions);
    updatePositions();
  }

  function bindScheduledChangeMoves(shell) {
    var fieldset = shell.querySelector("[data-scheduled-change-moves]");
    var addButton = shell.querySelector("[data-scheduled-change-add]");
    if (!fieldset || !addButton || addButton.dataset.bound === "true") return;
    addButton.dataset.bound = "true";

    function syncPair(row) {
      var membership = row.querySelector('select[name^="membership_id_"]');
      var target = row.querySelector('select[name^="target_crew_id_"]');
      if (!membership || !target) return;
      membership.addEventListener("change", function () {
        target.required = Boolean(membership.value);
      });
      target.addEventListener("change", function () {
        membership.required = Boolean(target.value);
      });
    }

    fieldset.querySelectorAll("[data-scheduled-change-move-row]").forEach(syncPair);
    addButton.addEventListener("click", function () {
      var rows = fieldset.querySelectorAll("[data-scheduled-change-move-row]");
      if (rows.length >= 100) return;
      var used = {};
      rows.forEach(function (existingRow) {
        used[String(existingRow.dataset.moveIndex || "")] = true;
      });
      var index = 1;
      while (used[String(index)] && index <= 100) index += 1;
      if (index > 100) return;
      var row = rows[rows.length - 1].cloneNode(true);
      row.dataset.moveIndex = String(index);
      row.querySelectorAll("select").forEach(function (select) {
        var prefix = select.name.indexOf("membership_id_") === 0
          ? "membership_id_"
          : "target_crew_id_";
        select.name = prefix + index;
        select.id = "scheduled-change-" + (prefix === "membership_id_" ? "membership-" : "target-") + index;
        select.value = "";
        select.required = false;
        var label = row.querySelector('label[for^="scheduled-change-' + (prefix === "membership_id_" ? "membership" : "target") + '"]');
        if (label) {
          label.htmlFor = select.id;
          label.textContent = prefix === "membership_id_" ? "Anggota " + index : "Regu Tujuan " + index;
        }
      });
      var remove = document.createElement("button");
      remove.type = "button";
      remove.className = "btn secondary scheduled-change-remove";
      remove.textContent = "Hapus Baris";
      remove.addEventListener("click", function () { row.remove(); });
      row.appendChild(remove);
      fieldset.insertBefore(row, addButton.parentElement);
      syncPair(row);
    });
  }

  function bindRotationForms() {
    var shell = document.querySelector("[data-rotation-ui]");
    if (!shell || shell.dataset.rotationBound === "true") return;
    shell.dataset.rotationBound = "true";
    bindScheduledChangeMoves(shell);
    var generateCrew = shell.querySelector('[data-rotation-generate-crew]');
    var generateTemplate = shell.querySelector('[data-rotation-generate-template]');
    if (generateCrew && generateTemplate) {
      function syncGenerateCrew() {
        generateTemplate.value = generateCrew.selectedOptions[0]?.dataset.templateId || '';
        shell.querySelectorAll('input[name="crew_ids"]').forEach(function (box) {
          box.disabled = box.dataset.templateId !== generateTemplate.value;
          box.checked = !box.disabled && box.value === generateCrew.value;
        });
      }
      var requestedTemplate = new URLSearchParams(window.location.search).get('template_id');
      var initialCrew = Array.from(generateCrew.options).find(function (option) {
        return requestedTemplate && option.dataset.templateId === requestedTemplate;
      });
      if (initialCrew) generateCrew.value = initialCrew.value;
      generateCrew.addEventListener('change', syncGenerateCrew);
      syncGenerateCrew();
    }

    shell.querySelectorAll("form").forEach(function (form) {
      if (form.hasAttribute("data-roster-group-setup")) return;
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
