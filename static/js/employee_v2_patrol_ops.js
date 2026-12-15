(function(){
  const OPS_KPI_KEYS = [
    "gate_in", "gate_out", "gate_verified", "open", "incident_progress",
    "resolved", "critical_open", "photo_count", "video_count", "document_count",
  ];

  window.EmployeeV2PatrolOpsWidgets = function({ qs, qsa, safeFetch, appendCsrf, requestId, capturePosition, getLastPosition, setStatus, escapeHtml, pageKey }){
    function collectHandoverChecklist(){
      return qsa("[data-v2-handover-checklist-item]")
        .filter((el) => el.checked)
        .map((el) => String(el.value || el.name || "").trim())
        .filter(Boolean);
    }

    function renderOpsSummary(summary){
      if (!summary || typeof summary !== "object") return;
      OPS_KPI_KEYS.forEach((key) => {
        if (summary[key] == null) return;
        qsa(`[data-v2-ops-kpi="${key}"]`).forEach((node) => {
          node.textContent = String(Number(summary[key] || 0));
        });
      });
    }

    async function loadOpsTimeline(options = {}){
      const list = qs("[data-v2-ops-timeline]");
      if (!list) return;
      const force = Boolean(options?.force);
      if (force) window.EmployeeV2Api?.cache?.invalidate?.("patrol_ops");
      const reqOpts = force ? { cache: false } : undefined;
      const result = window.EmployeeV2Api?.patrolOps?.timeline
        ? await window.EmployeeV2Api.patrolOps.timeline(reqOpts)
        : await safeFetch("/api/patrol_ops/timeline", reqOpts);
      list.innerHTML = "";
      if (!result.ok) {
        list.innerHTML = `<div class="muted-line">${escapeHtml(result.message)}</div>`;
        return;
      }
      if (result.summary) renderOpsSummary(result.summary);
      const rows = Array.isArray(result.data) ? result.data : [];
      if (!rows.length) {
        list.innerHTML = '<div class="muted-line">Belum ada aktivitas hari ini.</div>';
        return;
      }
      rows.slice(0, 30).forEach((row) => {
        const item = document.createElement("div");
        item.className = "timeline-item";
        item.innerHTML = `<strong>${escapeHtml(row.category || "activity")} / ${escapeHtml(row.status || "open")}</strong><span>${escapeHtml(row.created_at || "-")} - ${escapeHtml(row.note || row.event_type || "-")}</span>`;
        list.appendChild(item);
      });
    }

    async function postOpsEvent(formData, { status, form, button, pendingText }){
      if (button) button.disabled = true;
      setStatus(status, pendingText || "Mengirim aktivitas...", null);
      const result = await safeFetch("/api/patrol_ops/create", { method: "POST", body: formData });
      if (button) button.disabled = false;
      setStatus(status, result.message, result.ok);
      if (result.ok) {
        form?.reset();
        await loadOpsTimeline({ force: true });
      }
    }

    async function submitOps(form){
      const status = form.querySelector("[data-v2-ops-status]") || qs("[data-v2-ops-status]");
      const formData = new FormData(form);
      appendCsrf(formData);
      formData.append("client_request_id", requestId("ops"));
      if (pageKey === "emergency") formData.set("category", "incident");
      if (String(formData.get("category") || "").toLowerCase() === "handover" && !formData.get("checklist")) {
        const items = collectHandoverChecklist();
        if (items.length) formData.set("checklist", JSON.stringify(items));
      }
      if (String(formData.get("severity") || "").toLowerCase() === "critical" || pageKey === "emergency") {
        const lastPos = getLastPosition?.();
        const pos = lastPos?.lat != null ? lastPos : await capturePosition();
        if (pos.lat != null && pos.lng != null) {
          formData.set("lat", String(pos.lat));
          formData.set("lng", String(pos.lng));
          formData.set("gps_accuracy", String(Math.round(pos.accuracy || 0)));
        } else {
          formData.set("gps_unavailable_reason", pos.unavailable || "gps_unavailable");
        }
      }
      if (!formData.get("event_type")) {
        formData.set("event_type", String(formData.get("category") || "activity"));
      }
      await postOpsEvent(formData, { status, form });
    }

    async function submitHandoverChecklist(event){
      const button = event?.currentTarget || qs("[data-v2-handover-checklist-submit]");
      const status = qs("[data-v2-handover-checklist-status]") || qs("[data-v2-ops-status]");
      const items = collectHandoverChecklist();
      if (!items.length) {
        setStatus(status, "Pilih minimal satu item checklist peralatan.", false);
        return;
      }
      const formData = new FormData();
      appendCsrf(formData);
      formData.append("client_request_id", requestId("ops-checklist"));
      formData.set("category", "handover");
      formData.set("event_type", "handover_checklist");
      formData.set("severity", "low");
      formData.set("checklist", JSON.stringify(items));
      formData.set("note", `Checklist peralatan dinas: ${items.join(", ")}`);
      await postOpsEvent(formData, { status, button, pendingText: "Menyimpan checklist peralatan..." });
    }

    return { submitOps, submitHandoverChecklist, loadOpsTimeline };
  };
})();
