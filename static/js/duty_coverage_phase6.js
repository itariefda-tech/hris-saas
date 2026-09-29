(function () {
  "use strict";

  const root = document.querySelector("[data-duty-coverage-root]");
  const bootstrapNode = document.getElementById("dutyCoverageBootstrap");
  if (!root || !bootstrapNode || root.dataset.dcInitialized === "1") return;
  root.dataset.dcInitialized = "1";

  const config = JSON.parse(bootstrapNode.textContent || "{}");
  const permissions = config.permissions || {};
  const baseUrl = config.baseUrl || "/dashboard/admin/rosters/duty-coverage/cases";
  const listNode = root.querySelector("[data-dc-list]");
  const detailNode = root.querySelector("[data-dc-detail]");
  const toastNode = root.querySelector("[data-dc-toast]");
  const createDialog = root.querySelector("[data-dc-create-dialog]");
  const createForm = root.querySelector("[data-dc-create-form]");
  const actionDialog = root.querySelector("[data-dc-action-dialog]");
  const actionForm = root.querySelector("[data-dc-action-form]");
  const state = {
    cases: [],
    binder: new URLSearchParams(location.search).get("coverage_binder") || "needs_action",
    caseKey: new URLSearchParams(location.search).get("coverage_case") || "",
    detail: null,
    selectedCandidate: null,
    compensationEvidence: null,
    busy: false,
  };
  const binderContracts = {
    needs_action: {
      title: "Perlu Ditangani",
      description: "Approval, Apply, emergency review, blocker, dan recovery yang memerlukan tindakan.",
      statuses: ["PENDING_APPROVAL", "APPROVED", "REVIEW_PENDING", "REVIEW_OVERDUE", "RECOVERY_REQUIRED", "APPLY_FAILED"],
    },
    in_progress: {
      title: "Sedang Diproses",
      description: "Draft koordinasi, kandidat terpilih, consent, dan kasus yang siap diajukan.",
      statuses: ["DRAFT", "READY", "EMERGENCY_APPLIED"],
    },
    history: {
      title: "Riwayat",
      description: "Kasus yang sudah diterapkan, direview, ditolak, dibatalkan, ditutup, atau kedaluwarsa.",
      statuses: ["APPLIED", "REVIEWED", "REVIEW_REJECTED", "CLOSED", "REJECTED", "CANCELLED", "EXPIRED"],
    },
  };

  [createDialog, actionDialog].filter(dialog => typeof dialog?.close === "function").forEach(dialog => {
    dialog.addEventListener("click", event => {
      if (event.target === dialog || event.target.closest("[data-dc-close-dialog]")) dialog.close("cancel");
    });
  });
  if (!binderContracts[state.binder]) state.binder = "needs_action";

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#039;");
  }

  function requestKey(prefix) {
    const suffix = (window.crypto && window.crypto.randomUUID)
      ? window.crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    return `dc-ui-${prefix}-${suffix}`.slice(0, 120);
  }

  function formatDate(value) {
    if (!value) return "-";
    const parts = String(value).slice(0, 10).split("-");
    return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : escapeHtml(value);
  }

  function statusLabel(value) {
    return String(value || "-").replace(/_/g, " ").toLowerCase().replace(/\b\w/g, c => c.toUpperCase());
  }

  function statusTone(status) {
    if (["APPLIED", "REVIEWED", "CLOSED"].includes(status)) return "is-success";
    if (["REVIEW_OVERDUE", "RECOVERY_REQUIRED", "APPLY_FAILED", "REVIEW_REJECTED"].includes(status)) return "is-danger";
    if (["PENDING_APPROVAL", "APPROVED", "REVIEW_PENDING"].includes(status)) return "is-warning";
    return "";
  }

  function parseSnapshot(raw) {
    if (raw && typeof raw === "object") return raw;
    try { return JSON.parse(raw || "{}"); } catch (_error) { return {}; }
  }

  function emergencyTiming(item, shift) {
    if (item.mode !== "emergency" || !item.duty_date || !shift.start_time) return "";
    const start = new Date(`${item.duty_date}T${String(shift.start_time).slice(0, 8)}`);
    if (Number.isNaN(start.getTime())) return "";
    const minutes = Math.floor((start.getTime() - Date.now()) / 60000);
    if (minutes < 0) return `Shift mulai ${Math.abs(minutes)} menit lalu`;
    return `${minutes} menit menuju shift`;
  }

  async function api(url, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    opts.headers = Object.assign({ "Accept": "application/json" }, opts.headers || {});
    if (opts.body) {
      opts.headers["Content-Type"] = "application/json";
      opts.headers["X-Duty-Coverage-UI"] = "phase6";
      if (config.csrfToken) opts.headers["X-CSRF-Token"] = config.csrfToken;
    }
    const response = await fetch(url, opts);
    let payload = {};
    try { payload = await response.json(); } catch (_error) { payload = {}; }
    if (!response.ok || payload.ok === false) {
      const error = new Error(payload.message || "Permintaan gagal. Muat ulang lalu coba lagi.");
      error.code = payload.code || "coverage_request_failed";
      error.status = response.status;
      throw error;
    }
    return payload.data;
  }

  function notify(message, isError) {
    toastNode.textContent = message;
    toastNode.hidden = false;
    toastNode.classList.toggle("is-error", Boolean(isError));
    window.clearTimeout(notify.timer);
    notify.timer = window.setTimeout(() => { toastNode.hidden = true; }, 5000);
  }

  function syncUrl(push) {
    if (!root.closest("#dutyCoverageModal")?.classList.contains("show")) return;
    const url = new URL(location.href);
    url.searchParams.set("roster_tab", "duty-coverage");
    url.searchParams.set("coverage_binder", state.binder);
    if (state.caseKey) url.searchParams.set("coverage_case", state.caseKey);
    else url.searchParams.delete("coverage_case");
    if (state.caseKey) {
      url.searchParams.delete("leave_request_id");
      url.searchParams.delete("duty_date");
    }
    history[push ? "pushState" : "replaceState"]({ dutyCoverage: true }, "", url);
  }

  function binderForCase(item) {
    for (const [key, contract] of Object.entries(binderContracts)) {
      if (contract.statuses.includes(item.status)) return key;
    }
    return "needs_action";
  }

  function updateBinderUi() {
    root.querySelectorAll("[data-dc-binder]").forEach(button => {
      const active = button.dataset.dcBinder === state.binder;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
    const contract = binderContracts[state.binder];
    root.querySelector("#dc-list-title").textContent = contract.title;
    root.querySelector("[data-dc-list-description]").textContent = contract.description;
    Object.keys(binderContracts).forEach(key => {
      const count = state.cases.filter(item => binderForCase(item) === key).length;
      const node = root.querySelector(`[data-dc-count="${key}"]`);
      if (node) node.textContent = String(count);
    });
  }

  function renderList() {
    updateBinderUi();
    const items = state.cases.filter(item => binderForCase(item) === state.binder);
    if (!items.length) {
      listNode.innerHTML = `<div class="dc-state"><strong>Belum ada kasus</strong><br>${escapeHtml(binderContracts[state.binder].description)}</div>`;
      return;
    }
    listNode.innerHTML = items.map(item => `
      <button class="dc-case ${item.case_key === state.caseKey ? "is-active" : ""}" type="button" data-dc-case="${escapeHtml(item.case_key)}">
        <span class="dc-case-top"><strong>${escapeHtml(item.absent_employee_name || `Employee #${item.absent_employee_id}`)}</strong><span class="dc-chip ${statusTone(item.status)}">${escapeHtml(statusLabel(item.status))}</span></span>
        <span class="dc-case-meta"><span>${item.mode === "emergency" ? "Emergency" : "Terencana"}</span><span>·</span><span>${formatDate(item.duty_date)}</span><span>·</span><span>${escapeHtml(item.site_name || `Site #${item.site_id}`)}</span></span>
        <span class="dc-case-meta">${escapeHtml(item.shift_name || item.shift_code || `Shift #${item.shift_id}`)} · ${escapeHtml(item.replacement_employee_name || "Pengganti belum dipilih")}</span>
      </button>
    `).join("");
  }

  async function loadCases(options) {
    const preserveDetail = options && options.preserveDetail;
    listNode.innerHTML = '<div class="dc-state"><span class="spinner" aria-hidden="true"></span> Memuat kasus…</div>';
    try {
      const data = await api(`${baseUrl}?limit=250`);
      state.cases = data.cases || [];
      const selected = state.cases.find(item => item.case_key === state.caseKey);
      if (selected && preserveDetail) {
        state.binder = binderForCase(selected);
        syncUrl(false);
      }
      renderList();
      if (state.caseKey && (preserveDetail || state.cases.some(item => item.case_key === state.caseKey))) {
        await loadDetail(state.caseKey, false);
      } else if (state.caseKey) {
        state.caseKey = "";
        renderEmptyDetail();
        syncUrl(false);
      }
    } catch (error) {
      listNode.innerHTML = `<div class="dc-state"><strong>Kasus gagal dimuat</strong><p>${escapeHtml(error.message)}</p><button class="btn secondary small" type="button" data-dc-retry-list>Coba lagi</button></div>`;
    }
  }

  function renderEmptyDetail() {
    state.detail = null;
    state.selectedCandidate = null;
    detailNode.innerHTML = '<div class="dc-empty-detail"><h3 id="dc-detail-title">Pilih kasus</h3><p class="muted">Detail, blocker, kandidat, preview, dan langkah berikutnya akan tampil di sini.</p></div>';
  }

  function issuesHtml(items, blocker) {
    if (!items || !items.length) return "";
    return `<div class="dc-issue-list">${items.map(item => `<div class="dc-issue ${blocker ? "is-blocker" : ""}"><strong>${escapeHtml(item.message || item.code)}</strong>${item.action ? `<div class="muted">${escapeHtml(item.action)}</div>` : ""}</div>`).join("")}</div>`;
  }

  function nextAction(detail) {
    const item = detail.case;
    const status = item.status;
    if (item.mode === "emergency") {
      if (["DRAFT", "READY"].includes(status)) return "Cari kandidat eligible, catat consent, lalu lakukan Emergency Apply.";
      if (["REVIEW_PENDING", "REVIEW_OVERDUE"].includes(status)) return "Reviewer berbeda wajib memeriksa evidence emergency dan memberi keputusan.";
      if (["REVIEWED", "REVIEW_REJECTED"].includes(status) && detail.recovery?.blockers?.length) return detail.recovery.incident_guidance;
      if (["REVIEWED", "REVIEW_REJECTED"].includes(status) && detail.recovery?.eligible) return "Recovery roster masih aman karena belum ada evidence downstream.";
      return "Kasus emergency telah selesai; gunakan riwayat event untuk audit.";
    }
    if (status === "DRAFT" && !detail.requirements?.candidate_selected) return "Cari dan pilih kandidat pengganti yang eligible.";
    if (status === "DRAFT" && !detail.confirmation?.recorded) return "Catat consent kandidat sebelum menandai kasus siap.";
    if (status === "DRAFT") return "Tandai kasus siap setelah seluruh blocker ditangani.";
    if (status === "READY") return "Ajukan kasus untuk approval.";
    if (status === "PENDING_APPROVAL") return "Approver harus menyetujui atau menolak kasus.";
    if (status === "APPROVED") return detail.leave?.ready_for_apply ? "Terapkan roster pengganti ke Roster canonical." : detail.leave?.message;
    if (status === "APPLY_FAILED") return "Muat ulang kandidat dan periksa sumber blocker sebelum mencoba workflow baru.";
    if (status === "APPLIED" && detail.recovery?.blockers?.length) return detail.recovery.incident_guidance;
    if (status === "APPLIED" && detail.recovery?.eligible) return "Recovery roster masih aman karena belum ada evidence downstream.";
    return "Kasus telah mencapai state akhir; riwayat event tetap tersedia untuk audit.";
  }

  function candidateSection(detail) {
    const item = detail.case;
    if (!["DRAFT", "READY", "PENDING_APPROVAL", "APPROVED", "APPLY_FAILED"].includes(item.status)) return "";
    const selected = detail.candidate;
    return `<section class="dc-detail-section" aria-labelledby="dc-candidate-title">
      <h3 id="dc-candidate-title">Kandidat Pengganti</h3>
      ${selected ? `<div class="dc-preview-card"><span>Terpilih</span><strong>${escapeHtml(selected.display?.name || item.replacement_employee_name || "-")}</strong><p class="muted">${escapeHtml(selected.action || "")}</p>${issuesHtml(selected.blockers, true)}${issuesHtml(selected.warnings, false)}</div>` : '<p class="muted">Belum ada kandidat dipilih.</p>'}
      ${permissions.coordinate ? `<form class="dc-search" data-dc-candidate-search><label class="sr-only" for="dc-candidate-q">Cari kandidat</label><input class="input" id="dc-candidate-q" name="q" placeholder="Cari nama, NIP, atau email" autocomplete="off"><button class="btn secondary" type="submit">Cari</button></form><div class="dc-candidates" data-dc-candidates></div>` : ""}
    </section>`;
  }

  function actionButtons(detail) {
    const item = detail.case;
    const buttons = [];
    if (item.mode === "planned") {
      if (item.status === "DRAFT" && detail.requirements?.candidate_selected && !detail.confirmation?.recorded && permissions.coordinate) buttons.push(["consent", "Catat Consent", "primary"]);
      if (item.status === "DRAFT" && detail.confirmation?.recorded && permissions.coordinate) buttons.push(["mark_ready", "Tandai Siap", "primary"]);
      if (item.status === "READY" && permissions.coordinate) buttons.push(["submit", "Ajukan Approval", "primary"]);
      if (item.status === "PENDING_APPROVAL" && permissions.approve) {
        buttons.push(["approve", "Approve", "primary"], ["reject", "Reject", "danger"]);
      }
      if (item.status === "APPROVED" && permissions.apply && detail.leave?.ready_for_apply && detail.candidate?.freshness_token) buttons.push(["planned_apply", "Apply ke Roster", "primary"]);
      if (["DRAFT", "READY", "PENDING_APPROVAL", "APPROVED"].includes(item.status) && permissions.cancel) buttons.push(["cancel", "Batalkan", "danger"]);
      if (item.status === "APPLIED" && detail.recovery?.eligible && permissions.cancel && permissions.apply) buttons.push(["recovery", "Pulihkan Roster", "danger"]);
    } else {
      if (["DRAFT", "READY"].includes(item.status) && permissions.emergency_apply && state.selectedCandidate) buttons.push(["emergency_apply", "Emergency Apply", "danger"]);
      if (["REVIEW_PENDING", "REVIEW_OVERDUE"].includes(item.status) && permissions.emergency_review) buttons.push(["emergency_review", "Review Emergency", "primary"]);
      if (["REVIEWED", "REVIEW_REJECTED"].includes(item.status) && detail.recovery?.eligible && permissions.cancel && permissions.emergency_apply) buttons.push(["recovery", "Pulihkan Roster", "danger"]);
    }
    if (["APPLIED", "REVIEWED"].includes(item.status) && permissions.coordinate) buttons.push(["compensation_evidence", "Periksa Evidence Kompensasi", "secondary"]);
    return buttons.map(([action, label, tone]) => `<button type="button" class="btn ${tone}" data-dc-action="${action}">${label}</button>`).join("");
  }

  function compensationEvidenceSection(evidence) {
    if (!evidence) return "";
    const snapshot = evidence.snapshot || {};
    const blockers = evidence.blockers || [];
    const status = evidence.eligible ? "Eligible untuk kandidat Overtime" : "Belum eligible";
    const overtimeUrl = evidence.eligible && evidence.evidence
      ? `${config.overtimeWorkspaceUrl || "/dashboard/admin/overtime"}?coverage_evidence_id=${encodeURIComponent(evidence.evidence.id)}`
      : "";
    return `<section class="dc-detail-section"><h3>Evidence Kompensasi</h3><div class="dc-preview-card"><span>${escapeHtml(status)}</span><strong>${escapeHtml(evidence.classification || "-")}</strong><p class="muted">Net work: ${escapeHtml(snapshot.net_work_minutes || 0)} menit · Berturut-turut: ${escapeHtml(snapshot.consecutive_work_days || 0)} hari · Rest: ${escapeHtml(snapshot.rest_enforcement_mode || "manual_optional") === "manual_optional" ? "manual / tidak dipaksakan" : "enforced"}</p>${evidence.evidence ? `<p class="muted">Evidence ID #${escapeHtml(evidence.evidence.id)} · ${escapeHtml(evidence.evidence.classification_status)}</p>` : ""}${issuesHtml(blockers, true)}<p class="muted">Duty Coverage hanya menyiapkan evidence. Candidate, approval, amount, dan period lock tetap dimiliki modul Overtime.</p>${overtimeUrl ? `<a class="btn primary small" href="${escapeHtml(overtimeUrl)}">Lanjut ke Overtime</a>` : ""}</div></section>`;
  }

  function renderDetail(detail) {
    state.detail = detail;
    const item = detail.case;
    const origin = parseSnapshot(item.original_roster_snapshot_json);
    const shift = parseSnapshot(item.shift_snapshot_json);
    const candidate = detail.candidate || state.selectedCandidate;
    const alerts = detail.alerts || [];
    const events = item.events || [];
    const leave = detail.leave;
    detailNode.innerHTML = `
      <section class="dc-detail-section">
        <div class="dc-panel-head"><div><span class="dc-kicker">${escapeHtml(item.case_key)}</span><h3 id="dc-detail-title">${escapeHtml(item.absent_employee_name || `Employee #${item.absent_employee_id}`)}</h3></div><span class="dc-chip ${statusTone(item.status)}">${escapeHtml(statusLabel(item.status))}</span></div>
        <div class="dc-chip-row"><span class="dc-chip">${item.mode === "emergency" ? "Emergency" : "Terencana"}</span>${leave ? `<span class="dc-chip ${leave.ready_for_apply ? "is-success" : "is-warning"}">Leave: ${escapeHtml(statusLabel(leave.status))}</span>` : ""}${detail.review?.overdue ? '<span class="dc-chip is-danger">Review overdue</span>' : ""}</div>
        <div class="dc-detail-grid"><div><span>Tanggal duty</span><strong>${formatDate(item.duty_date)}</strong></div><div><span>Site</span><strong>${escapeHtml(item.site_name || `#${item.site_id}`)}</strong></div><div><span>Shift</span><strong>${escapeHtml(item.shift_name || shift.name || `#${item.shift_id}`)}</strong></div><div><span>Revision</span><strong>${escapeHtml(item.revision)}</strong></div>${item.mode === "emergency" ? `<div><span>Time-to-shift (estimasi UI)</span><strong>${escapeHtml(emergencyTiming(item, shift) || "Tidak tersedia")}</strong></div><div><span>Validasi waktu</span><strong>Dihitung ulang server saat apply</strong></div>` : ""}</div>
      </section>
      <section class="dc-detail-section"><h3>Langkah Berikutnya</h3><div class="dc-next-action">${escapeHtml(nextAction(detail))}</div>${leave && !leave.ready_for_apply ? issuesHtml([{message: leave.message, action: "Selesaikan di owner Leave lalu muat ulang kasus."}], true) : ""}${detail.candidate_error ? issuesHtml([detail.candidate_error], true) : ""}${issuesHtml(alerts, true)}</section>
      ${detail.recovery ? `<section class="dc-detail-section"><h3>Safe Recovery</h3><p class="muted">${escapeHtml(detail.recovery.incident_guidance || "Recovery hanya tersedia sebelum evidence downstream.")}</p>${issuesHtml(detail.recovery.blockers, true)}</section>` : ""}
      <section class="dc-detail-section"><h3>Preview Roster</h3><div class="dc-preview-grid"><div class="dc-preview-card"><span>Sebelum</span><strong>${escapeHtml(item.absent_employee_name || `Employee #${origin.employee_id || item.absent_employee_id}`)}</strong><p>${formatDate(origin.roster_date || item.duty_date)} · ${escapeHtml(item.shift_name || shift.name || "Shift")}</p></div><div class="dc-preview-card"><span>Sesudah</span><strong>${escapeHtml(candidate?.display?.name || item.replacement_employee_name || "Belum dipilih")}</strong><p>${formatDate(item.duty_date)} · ${escapeHtml(item.shift_name || shift.name || "Shift")}</p></div></div></section>
      ${candidateSection(detail)}
      ${compensationEvidenceSection(state.compensationEvidence)}
      <section class="dc-detail-section"><h3>Aksi</h3><div class="dc-actions" data-dc-actions>${actionButtons(detail) || '<span class="muted">Tidak ada aksi yang tersedia untuk permission dan state saat ini.</span>'}</div></section>
      <details class="dc-detail-section"><summary>Audit event (${events.length})</summary><ol class="dc-event-list">${events.map(event => `<li><strong>${escapeHtml(statusLabel(event.event_type))}</strong> · ${escapeHtml(event.created_at || "-")}</li>`).join("") || "<li>Belum ada event.</li>"}</ol></details>`;
  }

  async function loadDetail(caseKey, updateUrl) {
    state.caseKey = caseKey;
    state.selectedCandidate = null;
    state.compensationEvidence = null;
    renderList();
    detailNode.innerHTML = '<div class="dc-state"><span class="spinner" aria-hidden="true"></span> Memuat detail…</div>';
    if (updateUrl !== false) syncUrl(true);
    try {
      const summary = state.cases.find(item => item.case_key === caseKey);
      const mode = summary?.mode || "planned";
      const detail = await api(`${baseUrl}/${encodeURIComponent(caseKey)}/${mode === "emergency" ? "emergency" : "planned"}`);
      renderDetail(detail);
    } catch (error) {
      detailNode.innerHTML = `<div class="dc-state"><strong>Detail gagal dimuat</strong><p>${escapeHtml(error.message)}</p><button class="btn secondary" type="button" data-dc-retry-detail>Coba lagi</button></div>`;
    }
  }

  async function searchCandidates(query) {
    const container = detailNode.querySelector("[data-dc-candidates]");
    if (!container || !state.caseKey) return;
    container.innerHTML = '<div class="dc-state"><span class="spinner" aria-hidden="true"></span> Memeriksa eligibility…</div>';
    try {
      const data = await api(`${baseUrl}/${encodeURIComponent(state.caseKey)}/candidates?q=${encodeURIComponent(query || "")}&page_size=25`);
      if (!data.candidates?.length) {
        container.innerHTML = '<div class="dc-state">Tidak ada kandidat pada scope site dan tanggal ini.</div>';
        return;
      }
      container.innerHTML = data.candidates.map((candidate, index) => `
        <article class="dc-candidate">
          <div><strong>${escapeHtml(candidate.display?.name || "-")}</strong><p class="muted">${escapeHtml(candidate.display?.nip || candidate.display?.email || "-")} · ${escapeHtml(candidate.assignment?.job_title || "-")}</p><div class="dc-chip-row"><span class="dc-chip ${candidate.eligible_by_evaluated_rules ? "is-success" : "is-danger"}">${candidate.eligible_by_evaluated_rules ? "Eligible" : "Terblokir"}</span>${candidate.warnings?.length ? `<span class="dc-chip is-warning">${candidate.warnings.length} warning</span>` : ""}</div>${issuesHtml(candidate.blockers, true)}${issuesHtml(candidate.warnings, false)}</div>
          <button class="btn small ${candidate.eligible_by_evaluated_rules ? "primary" : "secondary"}" type="button" data-dc-select-candidate="${index}" ${candidate.eligible_by_evaluated_rules ? "" : "disabled aria-disabled=\"true\""}>Pilih</button>
        </article>`).join("");
      container._dcCandidates = data.candidates;
    } catch (error) {
      container.innerHTML = `<div class="dc-state"><strong>Pencarian gagal</strong><p>${escapeHtml(error.message)}</p><button class="btn secondary small" type="button" data-dc-retry-candidates>Coba lagi</button></div>`;
    }
  }

  async function selectCandidate(candidate) {
    if (!state.detail || !candidate) return;
    if (state.detail.case.mode === "emergency") {
      state.selectedCandidate = candidate;
      renderDetail(state.detail);
      notify("Kandidat emergency dipilih untuk preview. Belum ada Roster yang berubah.");
      return;
    }
    await mutate(`${baseUrl}/${encodeURIComponent(state.caseKey)}/planned/candidate`, {
      expected_revision: state.detail.case.revision,
      candidate_key: candidate.candidate_key,
      freshness_token: candidate.freshness_token,
      request_key: requestKey("candidate"),
    }, "Kandidat dipilih.");
  }

  async function inspectCompensationEvidence() {
    if (!state.caseKey || state.busy) return;
    state.busy = true;
    root.setAttribute("aria-busy", "true");
    try {
      state.compensationEvidence = await api(`${baseUrl}/${encodeURIComponent(state.caseKey)}/compensation-evidence`, { method: "POST", body: JSON.stringify({}) });
      renderDetail(state.detail);
      notify(state.compensationEvidence.eligible ? "Evidence tercatat. Belum ada kandidat Overtime dibuat." : "Evidence tercatat dengan blocker; perbaiki owner sumber yang ditunjukkan.", !state.compensationEvidence.eligible);
    } catch (error) {
      notify(error.message, true);
    } finally {
      state.busy = false;
      root.removeAttribute("aria-busy");
    }
  }

  function openAction(contract) {
    actionDialog.querySelector("[data-dc-action-title]").textContent = contract.title;
    actionDialog.querySelector("[data-dc-action-message]").textContent = contract.message;
    actionDialog.querySelector("[data-dc-action-submit]").textContent = contract.submit || "Lanjutkan";
    actionDialog.querySelector("[data-dc-action-fields]").innerHTML = contract.fields || "";
    actionDialog.querySelector("[data-dc-action-error]").hidden = true;
    actionForm._dcSubmit = contract.onSubmit;
    actionDialog.showModal();
    const first = actionDialog.querySelector("input,select,textarea");
    if (first) first.focus();
  }

  async function mutate(url, payload, successMessage) {
    if (state.busy) return;
    state.busy = true;
    root.setAttribute("aria-busy", "true");
    try {
      const data = await api(url, { method: "POST", body: JSON.stringify(payload) });
      const delivery = data.notification_delivery;
      notify(delivery?.failed ? `${successMessage} Notifikasi gagal ke ${delivery.failed} penerima; hasil domain tetap tersimpan.` : successMessage, false);
      await loadCases({ preserveDetail: true });
      return data;
    } catch (error) {
      if (error.code === "coverage_stale_revision") await loadDetail(state.caseKey, false);
      throw error;
    } finally {
      state.busy = false;
      root.removeAttribute("aria-busy");
    }
  }

  function actionContract(action) {
    const detail = state.detail;
    const item = detail.case;
    const revision = item.revision;
    const planned = `${baseUrl}/${encodeURIComponent(state.caseKey)}/planned`;
    const simple = (title, message, endpoint, payload, success) => ({ title, message, onSubmit: () => mutate(endpoint, payload, success) });
    if (action === "consent") return {title:"Catat Consent Kandidat",message:"Catat kanal dan ringkasan kesediaan kandidat. Hindari data pribadi yang tidak diperlukan.",fields:'<div class="dc-action-fields"><label class="dc-action-field">Metode<select class="input" name="confirmation_method" required><option value="phone">Telepon</option><option value="chat">Chat</option><option value="in_person">Tatap muka</option></select></label><label class="dc-action-field">Catatan<textarea class="input" name="confirmation_note" rows="3" maxlength="300" required></textarea></label></div>',onSubmit:data=>mutate(`${planned}/confirmation`,{expected_revision:revision,confirmation_method:data.get("confirmation_method"),confirmation_note:data.get("confirmation_note"),request_key:requestKey("consent")},"Consent kandidat tercatat.")};
    if (action === "mark_ready") return simple("Tandai Kasus Siap","Pastikan kandidat dan consent sudah benar.",`${planned}/coordinate`,{expected_revision:revision,command:"mark_ready",request_key:requestKey("ready")},"Kasus ditandai siap.");
    if (action === "submit") return simple("Ajukan Approval","Kasus akan masuk antrean approver.",`${planned}/coordinate`,{expected_revision:revision,command:"submit_for_approval",request_key:requestKey("submit")},"Kasus diajukan untuk approval.");
    if (action === "approve") return simple("Approve Penggantian","Approval belum mengubah Roster sampai Apply dilakukan.",`${planned}/decision`,{expected_revision:revision,command:"approve",request_key:requestKey("approve")},"Kasus disetujui.");
    if (action === "reject") return {title:"Reject Penggantian",message:"Alasan rejection wajib dan akan masuk audit trail.",submit:"Reject",fields:'<label class="dc-action-field">Alasan<textarea class="input" name="reason_note" rows="3" maxlength="500" required></textarea></label>',onSubmit:data=>mutate(`${planned}/decision`,{expected_revision:revision,command:"reject",reason_note:data.get("reason_note"),request_key:requestKey("reject")},"Kasus ditolak.")};
    if (action === "cancel") return {title:"Batalkan Kasus",message:"Pembatalan tidak mengubah owner Leave atau Attendance.",submit:"Batalkan",fields:'<label class="dc-action-field">Alasan<textarea class="input" name="reason_note" rows="3" maxlength="500" required></textarea></label>',onSubmit:data=>mutate(`${planned}/cancel`,{expected_revision:revision,reason_note:data.get("reason_note"),request_key:requestKey("cancel")},"Kasus dibatalkan.")};
    if (action === "planned_apply") return simple("Apply ke Roster Canonical","Aksi ini membuat roster pengganti dan menutup roster asal secara atomik.",`${planned}/apply`,{expected_revision:revision,candidate_freshness_token:detail.candidate?.freshness_token,request_key:requestKey("apply")},"Roster pengganti berhasil diterapkan.");
    if (action === "recovery") return {title:"Pulihkan Roster",message:"Recovery hanya aman sebelum Attendance, Timesheet, Overtime, atau Payroll memiliki evidence. Before state dipulihkan persis dan audit event tetap disimpan.",submit:"Pulihkan Roster",fields:'<div class="dc-action-fields"><label class="dc-action-field">Alasan recovery<textarea class="input" name="reason_note" rows="3" maxlength="500" required></textarea></label><label><input type="checkbox" name="explicit_confirmation" required> Saya sudah memeriksa bahwa belum ada aktivitas downstream dan memahami aksi ini mengubah roster.</label></div>',onSubmit:data=>mutate(`${baseUrl}/${encodeURIComponent(state.caseKey)}/recovery`,{expected_revision:revision,reason_note:data.get("reason_note"),explicit_confirmation:data.get("explicit_confirmation")==="on",request_key:requestKey("recovery")},"Roster berhasil dipulihkan ke before state.")};
    if (action === "emergency_apply") return {title:"Emergency Apply",message:"Aksi ini langsung mengubah Roster dan wajib masuk review retrospektif 24 jam.",submit:"Apply Emergency",fields:'<div class="dc-action-fields"><label class="dc-action-field">Metode consent<select class="input" name="confirmation_method" required><option value="phone">Telepon</option><option value="chat">Chat</option><option value="in_person">Tatap muka</option></select></label><label class="dc-action-field">Catatan consent<textarea class="input" name="confirmation_note" maxlength="300" required></textarea></label><label class="dc-action-field">Alasan<select class="input" name="reason_code"><option value="no_show">No show</option><option value="sick">Sakit mendadak</option><option value="emergency">Emergency lain</option></select></label><label class="dc-action-field">Catatan emergency<textarea class="input" name="reason_note" maxlength="500" required></textarea></label><label><input type="checkbox" name="explicit_confirmation" required> Saya memahami aksi ini langsung mengubah Roster.</label></div>',onSubmit:data=>mutate(`${baseUrl}/${encodeURIComponent(state.caseKey)}/emergency-apply`,{expected_revision:revision,candidate_key:state.selectedCandidate.candidate_key,candidate_freshness_token:state.selectedCandidate.freshness_token,confirmation_method:data.get("confirmation_method"),confirmation_note:data.get("confirmation_note"),reason_code:data.get("reason_code"),reason_note:data.get("reason_note"),explicit_confirmation:data.get("explicit_confirmation")==="on",request_key:requestKey("emergency")},"Emergency Apply berhasil; review retrospektif kini wajib.")};
    if (action === "emergency_review") return {title:"Review Emergency",message:"Pelaku Emergency Apply tidak boleh mereview tindakannya sendiri.",fields:'<div class="dc-action-fields"><label class="dc-action-field">Keputusan<select class="input" name="decision"><option value="approve">Approve</option><option value="reject">Reject</option></select></label><label class="dc-action-field">Catatan review<textarea class="input" name="review_note" maxlength="500" required></textarea></label></div>',onSubmit:data=>mutate(`${baseUrl}/${encodeURIComponent(state.caseKey)}/review`,{expected_revision:revision,decision:data.get("decision"),review_note:data.get("review_note"),request_key:requestKey("review")},"Review emergency selesai.")};
    return null;
  }

  root.addEventListener("click", event => {
    const binder = event.target.closest("[data-dc-binder]");
    if (binder) { state.binder = binder.dataset.dcBinder; state.caseKey = ""; renderList(); renderEmptyDetail(); syncUrl(true); return; }
    const caseButton = event.target.closest("[data-dc-case]");
    if (caseButton) { loadDetail(caseButton.dataset.dcCase, true); return; }
    if (event.target.closest("[data-dc-refresh], [data-dc-retry-list]")) { loadCases({ preserveDetail: true }); return; }
    if (event.target.closest("[data-dc-retry-detail]")) { loadDetail(state.caseKey, false); return; }
    if (event.target.closest("[data-dc-retry-candidates]")) { searchCandidates(detailNode.querySelector("[data-dc-candidate-search] input")?.value || ""); return; }
    const select = event.target.closest("[data-dc-select-candidate]");
    if (select) { const box = select.closest("[data-dc-candidates]"); selectCandidate(box?._dcCandidates?.[Number(select.dataset.dcSelectCandidate)]); return; }
    const action = event.target.closest("[data-dc-action]");
    if (action) {
      if (action.dataset.dcAction === "compensation_evidence") { inspectCompensationEvidence(); return; }
      const contract = actionContract(action.dataset.dcAction); if (contract) openAction(contract);
    }
  });

  root.addEventListener("submit", event => {
    const search = event.target.closest("[data-dc-candidate-search]");
    if (!search) return;
    event.preventDefault();
    searchCandidates(new FormData(search).get("q"));
  });

  root.querySelector("[data-dc-open-create]")?.addEventListener("click", () => createDialog.showModal?.());
  createForm.querySelector('[name="mode"]').addEventListener("change", updateCreateMode);
  function updateCreateMode() {
    const emergency = createForm.elements.mode.value === "emergency";
    root.querySelector("[data-dc-leave-field]").hidden = emergency;
    root.querySelector("[data-dc-date-field]").hidden = emergency;
    root.querySelector("[data-dc-roster-field]").hidden = !emergency;
    root.querySelector("[data-dc-reason-code-field]").hidden = !emergency;
    createForm.elements.leave_request_id.required = !emergency;
    createForm.elements.duty_date.required = !emergency;
    createForm.elements.original_roster_id.required = emergency;
  }
  updateCreateMode();

  createForm.addEventListener("submit", async event => {
    event.preventDefault();
    const data = new FormData(createForm);
    const emergency = data.get("mode") === "emergency";
    const errorNode = createForm.querySelector("[data-dc-create-error]");
    errorNode.hidden = true;
    try {
      const payload = emergency ? {
        original_roster_id: Number(data.get("original_roster_id")), mode: "emergency",
        reason_code: data.get("reason_code"), reason_note: data.get("reason_note"),
      } : {
        leave_request_id: Number(data.get("leave_request_id")), duty_date: data.get("duty_date"),
        reason_note: data.get("reason_note"), request_key: requestKey("leave-create"),
      };
      const created = await api(emergency ? baseUrl : `${baseUrl}/from-leave`, {method:"POST",body:JSON.stringify(payload)});
      const item = created.case || created;
      createDialog.close?.();
      createForm.reset(); updateCreateMode();
      state.caseKey = item.case_key; state.binder = "in_progress"; syncUrl(true);
      notify("Kasus Penggantian dibuat. Belum ada Roster yang berubah.");
      await loadCases({ preserveDetail: true });
    } catch (error) { errorNode.textContent = error.message; errorNode.hidden = false; }
  });

  actionForm.addEventListener("submit", async event => {
    event.preventDefault();
    const errorNode = actionForm.querySelector("[data-dc-action-error]");
    errorNode.hidden = true;
    try {
      await actionForm._dcSubmit(new FormData(actionForm));
      actionDialog.close();
    } catch (error) { errorNode.textContent = error.message; errorNode.hidden = false; }
  });

  window.addEventListener("popstate", () => {
    const params = new URLSearchParams(location.search);
    state.binder = binderContracts[params.get("coverage_binder")] ? params.get("coverage_binder") : "needs_action";
    state.caseKey = params.get("coverage_case") || "";
    renderList();
    if (state.caseKey) loadDetail(state.caseKey, false); else renderEmptyDetail();
  });

  const initial = new URLSearchParams(location.search);
  if (initial.get("leave_request_id") && !initial.get("coverage_case")) {
    createForm.elements.mode.value = "planned";
    createForm.elements.leave_request_id.value = initial.get("leave_request_id");
    createForm.elements.duty_date.value = initial.get("duty_date") || "";
    createForm.elements.reason_note.value = "Koordinasi pengganti setelah Leave disetujui.";
    updateCreateMode();
    window.setTimeout(() => createDialog.showModal?.(), 0);
  }
  loadCases();
})();
