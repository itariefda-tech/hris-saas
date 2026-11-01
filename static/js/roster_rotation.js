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

  function bindCrewBulk(shell) {
    var boxes = Array.from(shell.querySelectorAll("[data-rotation-crew-select]"));
    var selectAll = shell.querySelector("[data-rotation-crew-select-all]");
    var menu = shell.querySelector("[data-rotation-crew-bulk-menu]");
    var generateButton = shell.querySelector("[data-rotation-crew-bulk-generate]");
    var generateForm = shell.querySelector("[data-rotation-crew-bulk-generate-form]");
    var deleteForm = shell.querySelector("[data-rotation-crew-bulk-delete]");
    if (!boxes.length || !selectAll || !menu || !generateButton || !generateForm || !deleteForm) return;

    var selected = function () { return boxes.filter(function (box) { return box.checked; }); };
    var fillCrewIds = function (container, selectedBoxes) {
      container.replaceChildren.apply(container, selectedBoxes.map(function (box) {
        var input = document.createElement("input");
        input.type = "hidden";
        input.name = "crew_ids";
        input.value = box.value;
        return input;
      }));
    };
    var sync = function () {
      var chosen = selected();
      selectAll.checked = chosen.length === boxes.length;
      selectAll.indeterminate = chosen.length > 0 && chosen.length < boxes.length;
      menu.hidden = chosen.length === 0;
      if (!chosen.length) menu.removeAttribute("open");
      fillCrewIds(deleteForm.querySelector("[data-rotation-crew-bulk-delete-ids]"), chosen);
      boxes.forEach(function (box) {
        box.closest("[data-rotation-crew-row]").classList.toggle("is-selected", box.checked);
      });
    };

    boxes.forEach(function (box) { box.addEventListener("change", sync); });
    selectAll.addEventListener("change", function () {
      boxes.forEach(function (box) { box.checked = selectAll.checked; });
      sync();
    });
    generateButton.addEventListener("click", function () {
      var chosen = selected();
      var templates = new Set(chosen.map(function (box) { return box.dataset.templateId; }));
      if (chosen.some(function (box) { return box.dataset.crewStatus !== "active"; })) {
        window.alert("Generate Roster hanya tersedia untuk Crew aktif.");
        return;
      }
      if (templates.size !== 1) {
        window.alert("Generate Roster bulk hanya dapat dilakukan untuk Crew dengan pola yang sama.");
        return;
      }
      generateForm.querySelector("[data-rotation-crew-bulk-template]").value = chosen[0].dataset.templateId;
      fillCrewIds(generateForm.querySelector("[data-rotation-crew-bulk-generate-ids]"), chosen);
      menu.removeAttribute("open");
      var modal = document.getElementById("rotationCrewBulkGenerateModal");
      modal.setAttribute("aria-hidden", "false");
      modal.classList.add("show");
      modal.querySelector('[role="dialog"]').focus();
    });
    sync();
  }

  function bindRotationForms() {
    var shell = document.querySelector("[data-rotation-ui]");
    if (!shell || shell.dataset.rotationBound === "true") return;
    shell.dataset.rotationBound = "true";
    bindCrewBulk(shell);
    bindScheduledChangeMoves(shell);
    shell.querySelectorAll('[data-crew-member-form]').forEach(function (form) {
      var select = form.querySelector('[data-crew-member-assignment]');
      var start = form.querySelector('[data-crew-member-start]');
      var end = form.querySelector('[data-crew-member-end]');
      function syncDates() {
        var selected = select.selectedOptions[0];
        var assignmentStart = selected && selected.dataset.start || '';
        var assignmentEnd = selected && selected.dataset.end || '';
        var lower = [form.dataset.crewFrom, assignmentStart].filter(Boolean).sort().pop() || '';
        var upper = [form.dataset.crewTo, assignmentEnd].filter(Boolean).sort()[0] || '';
        start.min = lower; start.max = upper; start.value = select.value ? lower : '';
        end.min = lower; end.max = upper; end.value = select.value ? upper : '';
      }
      select.addEventListener('change', syncDates);
      start.addEventListener('change', function () { end.min = start.value || start.min; });
      syncDates();
    });
    shell.querySelectorAll("form").forEach(function (form) {
      if (form.hasAttribute("data-roster-group-setup")) return;
      form.addEventListener("submit", function (event) {
        if (event.defaultPrevented) return;
        if (form.hasAttribute("data-roster-continuation-form") && !form.querySelector('input[name="crew_ids"]:checked')) {
          event.preventDefault();
          window.alert("Pilih minimal satu regu untuk melanjutkan roster.");
          return;
        }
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
