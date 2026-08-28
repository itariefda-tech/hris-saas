(() => {
  "use strict";

  const root = document.querySelector("[data-employee-bulk-root]");
  if (!root || root.dataset.inlinePlacementInitialized === "true") return;
  root.dataset.inlinePlacementInitialized = "true";

  const csrfToken = root.dataset.csrfToken || document.querySelector('meta[name="csrf-token"]')?.content || "";
  let activeRow = null;

  const controls = (row) => ({
    department: row?.querySelector("[data-inline-placement-department]"),
    position: row?.querySelector("[data-inline-placement-position]"),
    departmentDisplay: row?.querySelector('[data-inline-placement-display="department"]'),
    positionDisplay: row?.querySelector('[data-inline-placement-display="position"]'),
    status: row?.querySelector("[data-inline-placement-status]"),
  });

  const selectedLabel = (select) => select?.selectedOptions?.[0]?.textContent?.trim() || "-";

  const setStatus = (row, state, message) => {
    const status = controls(row).status;
    if (!status) return;
    status.hidden = false;
    status.className = `employee-inline-placement-status is-${state}`;
    status.textContent = state === "saving" ? "↻" : state === "success" ? "✓" : "!";
    status.title = message;
    status.setAttribute("aria-label", message);
    if (state === "success") {
      window.setTimeout(() => {
        if (status.classList.contains("is-success")) status.hidden = true;
      }, 1800);
    }
  };

  const filterPositions = (department, position) => {
    if (!department || !position) return;
    const departmentId = department.value;
    let selectedStillValid = !position.value;
    Array.from(position.options).forEach((option) => {
      if (!option.value) {
        option.hidden = false;
        return;
      }
      const visible = Boolean(departmentId) && option.dataset.departmentId === departmentId;
      option.hidden = !visible;
      if (visible && option.value === position.value) selectedStillValid = true;
    });
    if (!selectedStillValid) position.value = "";
    position.disabled = !departmentId;
  };

  const closeEditor = (row) => {
    if (!row) return;
    const { department, position, departmentDisplay, positionDisplay } = controls(row);
    if (department) department.hidden = true;
    if (position) position.hidden = true;
    if (departmentDisplay) departmentDisplay.hidden = false;
    if (positionDisplay) positionDisplay.hidden = false;
    row.classList.remove("is-inline-placement-editing");
    if (activeRow === row) activeRow = null;
  };

  const openEditor = (row) => {
    if (!row) return;
    if (activeRow && activeRow !== row) closeEditor(activeRow);
    const { department, position, departmentDisplay, positionDisplay } = controls(row);
    if (!department || !position) return;
    row.dataset.savedDepartmentId = department.value;
    row.dataset.savedPositionId = position.value;
    filterPositions(department, position);
    departmentDisplay.hidden = true;
    positionDisplay.hidden = true;
    department.hidden = false;
    position.hidden = false;
    row.classList.add("is-inline-placement-editing");
    activeRow = row;
    const menu = row.querySelector("[data-employee-action-menu]");
    const trigger = row.querySelector("[data-employee-action-toggle]");
    if (menu) {
      menu.hidden = true;
      menu.classList.remove("is-floating");
    }
    trigger?.setAttribute("aria-expanded", "false");
    department.focus();
  };

  const savePlacement = async (row) => {
    const { department, position, departmentDisplay, positionDisplay } = controls(row);
    if (!department || !position || !row.dataset.inlinePlacementEndpoint) return;
    department.disabled = true;
    position.disabled = true;
    setStatus(row, "saving", "Menyimpan Department dan Position…");
    try {
      const response = await fetch(row.dataset.inlinePlacementEndpoint, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
        body: JSON.stringify({
          department_id: department.value || null,
          position_id: position.value || null,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || payload.ok === false) {
        throw new Error(payload.message || "Perubahan Department dan Position gagal disimpan.");
      }
      const data = payload.data || {};
      department.value = data.department_id ? String(data.department_id) : "";
      position.value = data.position_id ? String(data.position_id) : "";
      row.dataset.savedDepartmentId = department.value;
      row.dataset.savedPositionId = position.value;
      departmentDisplay.textContent = department.value ? (data.department_name || selectedLabel(department)) : "-";
      positionDisplay.textContent = position.value ? (data.position_name || selectedLabel(position)) : "-";
      setStatus(
        row,
        "success",
        data.ready_for_activation
          ? "Tersimpan. Employee siap diperiksa untuk aktivasi."
          : `Tersimpan. Masih ada ${Number(data.blocker_count || 0)} blocker aktivasi.`,
      );
    } catch (error) {
      department.value = row.dataset.savedDepartmentId || "";
      position.value = row.dataset.savedPositionId || "";
      filterPositions(department, position);
      setStatus(row, "error", error.message || "Perubahan gagal disimpan.");
      window.alert(error.message || "Perubahan Department dan Position gagal disimpan.");
    } finally {
      department.disabled = false;
      filterPositions(department, position);
    }
  };

  root.querySelectorAll("[data-inline-placement-open]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      openEditor(button.closest("[data-inline-placement-row]"));
    });
  });

  root.querySelectorAll("[data-inline-placement-row]").forEach((row) => {
    const { department, position } = controls(row);
    department?.addEventListener("change", () => {
      filterPositions(department, position);
      savePlacement(row);
    });
    position?.addEventListener("change", () => savePlacement(row));
  });

  document.addEventListener("click", (event) => {
    if (!activeRow || activeRow.contains(event.target)) return;
    closeEditor(activeRow);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && activeRow) closeEditor(activeRow);
  });
})();
