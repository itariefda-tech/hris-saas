(function () {
  const page = document.querySelector(".organization-structure-page");
  if (!page) return;

  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

  function payloadFromForm(form) {
    const payload = {};
    const data = new FormData(form);
    for (const [key, value] of data.entries()) {
      if (key === "id") continue;
      if (value === "") continue;
      payload[key] = value;
    }
    return payload;
  }

  async function requestJson(url, options) {
    const response = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": csrfToken,
        ...(options && options.headers ? options.headers : {}),
      },
    });
    const contentType = response.headers.get("content-type") || "";
    const body = contentType.includes("application/json") ? await response.json() : { ok: false, message: await response.text() };
    if (!response.ok || body.ok === false) {
      throw new Error(body.message || "Request gagal.");
    }
    return body;
  }

  function setFormValues(form, record) {
    form.reset();
    for (const [key, value] of Object.entries(record || {})) {
      const field = form.elements.namedItem(key);
      if (!field) continue;
      field.value = value == null ? "" : value;
    }
    syncCertificateValidity(form);
    form.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function syncCertificateValidity(form) {
    if (!form || form.dataset.orgForm !== "certificate") return;
    const validityType = form.elements.namedItem("validity_type");
    const validityMonths = form.elements.namedItem("validity_months");
    if (!validityType || !validityMonths) return;
    const period = validityType.value === "PERIOD";
    validityMonths.disabled = !period;
    validityMonths.required = period;
  }

  function resetFormById(formId) {
    const form = document.getElementById(formId);
    if (!form) return;
    form.reset();
    const id = form.elements.namedItem("id");
    if (id) id.value = "";
    syncCertificateValidity(form);
  }

  function activateTab(targetId, options) {
    const tabs = Array.from(page.querySelectorAll("[data-org-tab-target]"));
    const panels = Array.from(page.querySelectorAll("[data-org-tab-panel]"));
    const requestedPanel = panels.find((panel) => panel.id === targetId) || panels[0];
    if (!requestedPanel) return;
    panels.forEach((panel) => {
      panel.hidden = panel !== requestedPanel;
    });
    tabs.forEach((tab) => {
      const active = tab.dataset.orgTabTarget === requestedPanel.id;
      tab.classList.toggle("active", active);
      if (active) {
        tab.setAttribute("aria-current", "page");
      } else {
        tab.removeAttribute("aria-current");
      }
    });
    if (options && options.updateHash) {
      window.history.replaceState(null, "", `#${requestedPanel.id}`);
    }
  }

  page.querySelector("[data-org-tabs]")?.addEventListener("click", (event) => {
    const tab = event.target.closest("[data-org-tab-target]");
    if (!tab) return;
    event.preventDefault();
    activateTab(tab.dataset.orgTabTarget, { updateHash: true });
  });

  activateTab((window.location.hash || "").replace("#", "") || "org-units");
  syncCertificateValidity(document.querySelector('[data-org-form="certificate"]'));

  page.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-org-form]");
    if (!form) return;
    event.preventDefault();
    const id = form.elements.namedItem("id")?.value || "";
    const url = id ? `${form.dataset.updateBase}/${id}` : form.dataset.createUrl;
    const method = id ? "PATCH" : "POST";
    const submitButton = form.querySelector('button[type="submit"]');
    if (submitButton) submitButton.disabled = true;
    try {
      await requestJson(url, {
        method,
        body: JSON.stringify(payloadFromForm(form)),
      });
      window.location.reload();
    } catch (error) {
      window.alert(error.message);
      if (submitButton) submitButton.disabled = false;
    }
  });

  page.addEventListener("click", async (event) => {
    const editButton = event.target.closest("[data-org-edit]");
    if (editButton) {
      const form = document.querySelector(`[data-org-form="${editButton.dataset.orgEdit}"]`);
      if (!form) return;
      try {
        setFormValues(form, JSON.parse(editButton.dataset.record || "{}"));
      } catch (error) {
        window.alert("Data edit tidak valid.");
      }
      return;
    }

    const resetButton = event.target.closest("[data-org-reset]");
    if (resetButton) {
      resetFormById(resetButton.dataset.orgReset);
      return;
    }

    const statusButton = event.target.closest("[data-org-status]");
    if (statusButton) {
      statusButton.disabled = true;
      try {
        await requestJson(statusButton.dataset.orgStatus, {
          method: "POST",
          body: JSON.stringify({ status: statusButton.dataset.status || "INACTIVE" }),
        });
        window.location.reload();
      } catch (error) {
        window.alert(error.message);
        statusButton.disabled = false;
      }
      return;
    }

    const deleteButton = event.target.closest("[data-org-delete]");
    if (deleteButton) {
      const name = deleteButton.dataset.orgDeleteName || "position ini";
      if (!window.confirm(`Hapus ${name}? Penghapusan hanya dapat dilakukan bila belum terhubung ke employee atau position bawahan.`)) {
        return;
      }
      deleteButton.disabled = true;
      try {
        await requestJson(deleteButton.dataset.orgDelete, { method: "DELETE" });
        window.location.reload();
      } catch (error) {
        window.alert(error.message);
        deleteButton.disabled = false;
      }
      return;
    }

    const refreshChartButton = event.target.closest("[data-org-refresh-chart]");
    if (refreshChartButton) {
      const chart = document.querySelector("[data-org-chart]");
      if (!chart) return;
      refreshChartButton.disabled = true;
      try {
        const body = await requestJson(refreshChartButton.dataset.orgRefreshChart, { method: "GET" });
        const units = body.data || [];
        chart.innerHTML = units.length ? units.map(renderUnit).join("") : '<div class="muted">Belum ada chart.</div>';
        renderSummary(units);
        applyChartFilters();
      } catch (error) {
        window.alert(error.message);
      } finally {
        refreshChartButton.disabled = false;
      }
    }
  });

  page.addEventListener("change", (event) => {
    if (event.target.name === "validity_type") {
      syncCertificateValidity(event.target.form);
    }
    if (event.target.closest("[data-org-chart-filter]")) {
      applyChartFilters();
    }
  });

  function renderSummary(units) {
    const summary = document.querySelector("[data-org-chart-summary]");
    if (!summary) return;
    const totals = units.reduce(
      (acc, unit) => {
        const item = unit.summary || {};
        acc.unit += Number(item.unit_count || 1);
        acc.position += Number(item.position_count || 0);
        acc.filled += Number(item.filled_position_count || 0);
        acc.vacant += Number(item.vacant_position_count || 0);
        acc.holder += Number(item.holder_count || 0);
        return acc;
      },
      { unit: 0, position: 0, filled: 0, vacant: 0, holder: 0 }
    );
    summary.innerHTML = [
      ["Unit", totals.unit],
      ["Position", totals.position],
      ["Filled", totals.filled],
      ["Vacant", totals.vacant],
      ["Holder", totals.holder],
    ]
      .map(([label, value]) => `<div><strong>${value}</strong><span>${label}</span></div>`)
      .join("");
  }

  function renderUnit(unit) {
    const summary = unit.summary || {};
    const positions = unit.positions || [];
    const children = unit.children || [];
    return `
      <article class="organization-chart-unit" data-unit-type="${escapeAttr(unit.unit_type || "")}">
        <div class="organization-chart-unit-head">
          <div>
            <strong>${escapeHtml(unit.unit_code || "")} - ${escapeHtml(unit.name || "")}</strong>
            <div class="organization-chart-meta">${escapeHtml(unit.unit_type || "UNIT")} &middot; ${escapeHtml(unit.status || "ACTIVE")}</div>
          </div>
          <div class="organization-chart-counts">
            <span>${Number(summary.direct_position_count || positions.length)} direct</span>
            <span>${Number(summary.vacant_position_count || 0)} vacant</span>
          </div>
        </div>
        ${positions.length ? `<div class="organization-chart-positions">${positions.map(renderPosition).join("")}</div>` : ""}
        ${children.length ? `<div class="organization-chart-children">${children.map(renderUnit).join("")}</div>` : ""}
      </article>
    `;
  }

  function renderPosition(position) {
    const holders = position.holders || [];
    const state = position.is_vacant ? "vacant" : "filled";
    return `
      <div class="organization-chart-position is-${state}" data-position-state="${state}">
        <div class="organization-chart-position-head">
          <strong>${escapeHtml(position.position_code || "")} - ${escapeHtml(position.name || "")}</strong>
          <span class="badge">${position.is_vacant ? "Vacant" : "Filled"}</span>
        </div>
        <div class="organization-chart-meta">
          ${escapeHtml(position.job_level_name || "-")} / ${escapeHtml(position.grade_name || "-")}
          ${position.reports_to_label ? `<br>Reports to ${escapeHtml(position.reports_to_label)}` : ""}
        </div>
        <div class="organization-chart-holders">
          ${
            holders.length
              ? holders.map((holder) => `<span>${escapeHtml(holder.employee_number || holder.employment_number || holder.employee_id || "-")} &middot; ${escapeHtml(holder.employee_name || "-")}</span>`).join("")
              : "<span>Vacant position</span>"
          }
        </div>
      </div>
    `;
  }

  function applyChartFilters() {
    const unitType = document.querySelector('[data-org-chart-filter="unit_type"]')?.value || "";
    const positionState = document.querySelector('[data-org-chart-filter="position_state"]')?.value || "";
    document.querySelectorAll(".organization-chart-unit").forEach((unit) => {
      const unitMatches = !unitType || unit.dataset.unitType === unitType;
      unit.querySelectorAll(".organization-chart-position").forEach((position) => {
        const positionMatches = !positionState || position.dataset.positionState === positionState;
        position.hidden = !positionMatches;
      });
      const visiblePosition = Boolean(unit.querySelector(".organization-chart-position:not([hidden])"));
      const childUnit = Boolean(unit.querySelector(".organization-chart-unit:not([hidden])"));
      unit.hidden = !unitMatches && !visiblePosition && !childUnit;
    });
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function escapeAttr(value) {
    return escapeHtml(value).replace(/`/g, "&#096;");
  }
})();
