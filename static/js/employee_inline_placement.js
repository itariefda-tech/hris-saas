(() => {
  "use strict";

  const root = document.querySelector("[data-employee-bulk-root]");
  if (!root || root.dataset.inlinePlacementInitialized === "true") return;
  root.dataset.inlinePlacementInitialized = "true";

  const csrfToken = root.dataset.csrfToken || document.querySelector('meta[name="csrf-token"]')?.content || "";
  let activeRow = null;

  const placementControls = (row, mode) => {
    const scope = `[data-inline-placement-controls="${mode}"]`;
    return {
      department: row?.querySelector(`${scope} [data-inline-placement-department]`),
      position: row?.querySelector(`${scope} [data-inline-placement-position]`),
      departmentDisplay: row?.querySelector(`${scope} [data-inline-placement-display="department"]`),
      positionDisplay: row?.querySelector(`${scope} [data-inline-placement-display="position"]`),
    };
  };

  const getRowActionMenu = (row) => {
    if (!row) return null;
    const employeeId = row.dataset.employeeId;
    return row.querySelector("[data-employee-action-menu]") || (employeeId ? document.getElementById(`employee-action-menu-${employeeId}`) : null);
  };

  const controls = (row) => {
    const menu = getRowActionMenu(row);
    return {
      ...placementControls(row, "straight"),
      status: row?.querySelector("[data-inline-placement-status]"),
      activation: menu?.querySelector("[data-inline-activation-trigger]") || null,
      placementOpen: menu?.querySelector("[data-inline-placement-open]") || null,
      employmentStatus: row?.querySelector("[data-employee-employment-status]"),
    };
  };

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

  const syncActivationTrigger = (row) => {
    const { department, position, activation } = controls(row);
    if (!activation) return;
    activation.hidden = !(department?.value && position?.value);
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
    window.closeEmployeeActionMenus?.();
    const menu = getRowActionMenu(row) || document.querySelector("[data-employee-action-menu].is-floating");
    const trigger = row.querySelector("[data-employee-action-toggle]");
    if (menu) {
      menu.hidden = true;
      menu.classList.remove("is-floating");
      if (menu._originalParent) menu._originalParent.appendChild(menu);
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
      const departmentValue = data.department_id ? String(data.department_id) : "";
      const positionValue = data.position_id ? String(data.position_id) : "";
      department.value = departmentValue;
      position.value = positionValue;
      row.dataset.savedDepartmentId = department.value;
      row.dataset.savedPositionId = position.value;
      const group = placementControls(row, "straight");
      if (group.department) group.department.value = departmentValue;
      if (group.position) group.position.value = positionValue;
      if (group.departmentDisplay) {
        group.departmentDisplay.textContent = departmentValue ? (data.department_name || selectedLabel(department)) : "-";
      }
      if (group.positionDisplay) {
        group.positionDisplay.textContent = positionValue ? (data.position_name || selectedLabel(position)) : "-";
      }
      filterPositions(group.department, group.position);
      syncActivationTrigger(row);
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

  const blockerMessage = (readiness) => {
    const blockers = Array.isArray(readiness?.blockers) ? readiness.blockers : [];
    const details = blockers.slice(0, 3).map((item) => item.message).filter(Boolean);
    return details.length
      ? `Employee belum siap diaktifkan. ${details.join(" ")}`
      : "Employee belum siap diaktifkan. Lengkapi data yang masih diperlukan.";
  };

  const activateEmployee = async (row) => {
    const { activation, placementOpen, employmentStatus } = controls(row);
    if (!activation || !row.dataset.activationReadinessEndpoint || !row.dataset.activationEndpoint) return;
    activation.disabled = true;
    setStatus(row, "saving", "Memeriksa kesiapan aktivasi Employee…");
    try {
      const readinessResponse = await fetch(row.dataset.activationReadinessEndpoint, {
        headers: { Accept: "application/json" },
      });
      const readinessPayload = await readinessResponse.json().catch(() => ({}));
      if (!readinessResponse.ok || readinessPayload.ok === false) {
        throw new Error(readinessPayload.message || "Kesiapan aktivasi tidak dapat diperiksa.");
      }
      const readiness = readinessPayload.data || {};
      if (!readiness.ready_for_activation) {
        throw new Error(blockerMessage(readiness));
      }
      const employeeName = row.dataset.employeeName || "Employee ini";
      if (!window.confirm(`Aktifkan ${employeeName}? Employee akan menjadi aktif.`)) {
        setStatus(row, "success", "Aktivasi dibatalkan.");
        return;
      }
      setStatus(row, "saving", "Mengaktifkan Employee…");
      const response = await fetch(row.dataset.activationEndpoint, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
        body: JSON.stringify({
          target_status: "active",
          expected_readiness_version: readiness.readiness_version,
        }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || payload.ok === false) {
        throw new Error(payload.message || "Employee gagal diaktifkan.");
      }
      if (employmentStatus) {
        employmentStatus.className = "employee-status-badge is-active";
        employmentStatus.textContent = "Active";
      }
      activation.hidden = true;
      placementOpen?.setAttribute("hidden", "");
      row.dataset.employeeStatus = "active";
      setStatus(row, "success", "Employee berhasil diaktifkan.");
    } catch (error) {
      setStatus(row, "error", error.message || "Aktivasi Employee gagal.");
      window.alert(error.message || "Aktivasi Employee gagal.");
    } finally {
      activation.disabled = false;
    }
  };

  root.querySelectorAll("[data-inline-placement-open]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      openEditor(button.closest("[data-inline-placement-row]") || button._sourceRow);
    });
  });

  root.querySelectorAll("[data-inline-activation-trigger]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      activateEmployee(button.closest("[data-inline-placement-row]") || button._sourceRow);
    });
  });

  root.querySelectorAll("[data-inline-placement-row]").forEach((row) => {
    const { department, position } = controls(row);
    department?.addEventListener("change", () => {
      filterPositions(department, position);
      savePlacement(row);
    });
    position?.addEventListener("change", () => savePlacement(row));
    syncActivationTrigger(row);
  });

  document.addEventListener("click", (event) => {
    if (!activeRow || activeRow.contains(event.target)) return;
    closeEditor(activeRow);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && activeRow) closeEditor(activeRow);
  });
  document.addEventListener("employee-list-view-change", () => {
    if (activeRow) closeEditor(activeRow);
  });
})();
