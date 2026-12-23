/* ==========================================================================
   DSBEV1 Mobile ESS Controller — Regularization, Shift Swap Cards & Payslip
   ========================================================================== */
(function () {
  "use strict";

  const core = () => window.DSBEV1Core || {};
  const csrfToken = () =>
    core().getCsrfToken?.() || document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";

  document.querySelectorAll("[data-dsb-trigger-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("btnOpenChangePassword")?.click();
    });
  });

  // ── Shift Swap Modal & Mobile Card History ─────────────────────────────────
  const swapDialog = document.getElementById("modal-employee-shift-swap-legacy");
  const swapForm = document.getElementById("form-employee-shift-swap-legacy");
  const swapRosterSelect = document.getElementById("swap-legacy-roster");
  const swapColleagueSelect = document.getElementById("swap-legacy-colleague");
  const swapCounterpartDate = document.getElementById("swap-legacy-counterpart-date");
  const swapReason = document.getElementById("swap-legacy-reason");
  const swapStatus = document.getElementById("swap-legacy-status");
  const swapSubmitBtn = document.getElementById("btn-submit-swap-legacy");
  const swapList = document.getElementById("dsbShiftSwapList");
  const btnShiftSwapRefresh = document.getElementById("btnShiftSwapRefresh");

  function closeShiftSwapPanel() {
    if (!swapDialog) return;
    if (window.DSBEV1RequestToggle?.close) {
      window.DSBEV1RequestToggle.close();
      return;
    }
    swapDialog.hidden = true;
    swapDialog.setAttribute("aria-hidden", "true");
  }

  async function openShiftSwapModalLegacy() {
    if (!swapDialog) return;
    swapDialog.hidden = false;
    swapDialog.setAttribute("aria-hidden", "false");
    if (swapRosterSelect) swapRosterSelect.innerHTML = '<option value="">-- Memuat Jadwal Dinas... --</option>';
    if (swapColleagueSelect) swapColleagueSelect.innerHTML = '<option value="">-- Pilih Jadwal Dahulu --</option>';
    if (swapStatus) swapStatus.className = "presence-toast";

    try {
      const resp = await fetch("/api/employee/shift-swap/my-rosters");
      const json = await resp.json();
      if (swapRosterSelect) {
        if (json.ok && Array.isArray(json.data) && json.data.length > 0) {
          swapRosterSelect.innerHTML =
            '<option value="">-- Pilih Tanggal & Shift Anda --</option>' +
            json.data.map((r) => `<option value="${r.date}">${r.date} — ${r.shift_name} (${r.time})</option>`).join("");
        } else {
          swapRosterSelect.innerHTML = '<option value="">Tidak ada jadwal dinas mendatang</option>';
        }
      }
    } catch (_err) {
      if (swapRosterSelect) swapRosterSelect.innerHTML = '<option value="">Gagal memuat jadwal</option>';
    }
  }

  swapRosterSelect?.addEventListener("change", async () => {
    const chosenDate = swapRosterSelect.value;
    if (swapCounterpartDate) swapCounterpartDate.value = chosenDate;
    if (!swapColleagueSelect) return;
    if (!chosenDate) {
      swapColleagueSelect.innerHTML = '<option value="">-- Pilih Jadwal Dahulu --</option>';
      return;
    }
    swapColleagueSelect.innerHTML = '<option value="">-- Memuat Rekan Site... --</option>';
    try {
      const resp = await fetch("/api/employee/shift-swap/colleagues?date=" + encodeURIComponent(chosenDate));
      const json = await resp.json();
      if (json.ok && Array.isArray(json.data) && json.data.length > 0) {
        swapColleagueSelect.innerHTML =
          '<option value="">-- Pilih Rekan Pengganti --</option>' +
          json.data.map((c) => `<option value="${c.id}">${c.name} (${c.shift_info})</option>`).join("");
      } else {
        swapColleagueSelect.innerHTML = '<option value="">Tidak ada rekan di site ini</option>';
      }
    } catch (_err) {
      swapColleagueSelect.innerHTML = '<option value="">Gagal memuat rekan</option>';
    }
  });

  window.addEventListener("dsbev1:request-panel-selected", (event) => {
    if (event.detail?.key === "shift") openShiftSwapModalLegacy();
  });
  document.getElementById("btnShiftSwapClose")?.addEventListener("click", closeShiftSwapPanel);
  document.getElementById("btnShiftSwapCancel")?.addEventListener("click", closeShiftSwapPanel);

  swapForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const rosterDate = swapRosterSelect?.value || "";
    const colleagueId = swapColleagueSelect?.value || "";
    const counterpartDate = swapCounterpartDate?.value || "";
    const reason = (swapReason?.value || "").trim();
    if (!rosterDate || !colleagueId || !reason) {
      if (swapStatus) {
        swapStatus.className = "presence-toast error show";
        swapStatus.textContent = "Mohon lengkapi seluruh formulir pengajuan.";
      }
      return;
    }
    if (swapSubmitBtn) {
      swapSubmitBtn.disabled = true;
      swapSubmitBtn.textContent = "Mengirim...";
    }
    if (swapStatus) {
      swapStatus.className = "presence-toast info show";
      swapStatus.textContent = "Mengirim pengajuan tukar jaga...";
    }
    try {
      const resp = await fetch("/api/employee/shift-swap/submit", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken() },
        body: JSON.stringify({
          requester_date: rosterDate,
          counterpart_employee_id: parseInt(colleagueId, 10),
          counterpart_date: counterpartDate,
          reason,
        }),
      });
      const json = await resp.json();
      if (json.ok) {
        if (swapStatus) {
          swapStatus.className = "presence-toast ok show";
          swapStatus.textContent = "Berhasil! " + (json.message || "Pengajuan tukar jaga berhasil dikirim.");
        }
        loadShiftSwapHistory();
        window.setTimeout(() => {
          closeShiftSwapPanel();
          if (swapReason) swapReason.value = "";
        }, 1100);
      } else if (swapStatus) {
        swapStatus.className = "presence-toast error show";
        swapStatus.textContent = "Gagal: " + (json.message || "Error");
      }
    } catch (err) {
      if (swapStatus) {
        swapStatus.className = "presence-toast error show";
        swapStatus.textContent = "Terjadi kesalahan koneksi: " + err.message;
      }
    } finally {
      if (swapSubmitBtn) {
        swapSubmitBtn.disabled = false;
        swapSubmitBtn.textContent = "Kirim";
      }
    }
  });

  async function loadShiftSwapHistory() {
    if (!swapList || typeof fetch !== "function") return;
    try {
      const resp = await fetch("/api/employee/shift-swap/my-requests", { credentials: "same-origin" });
      const json = await resp.json().catch(() => ({}));
      const items = Array.isArray(json.data) ? json.data : [];
      if (!items.length) {
        swapList.innerHTML = '<div class="muted">Belum ada pengajuan tukar jaga.</div>';
        return;
      }
      swapList.innerHTML = "";
      items.forEach((item) => {
        const card = document.createElement("div");
        card.className = "story-item";

        const top = document.createElement("div");
        top.className = "story-row";
        const dateEl = document.createElement("strong");
        dateEl.textContent = `${item.requester_date || "-"} · ${item.requester_shift_name || "-"}`;
        const stBadge = document.createElement("span");
        const st = String(item.status || "PENDING").toUpperCase();
        stBadge.className = `badge ${st === "APPROVED" ? "badge-approved" : st === "REJECTED" || st === "CANCELLED" ? "badge-rejected" : "badge-pending"}`;
        stBadge.textContent = st;
        top.append(dateEl, stBadge);

        const partnerEl = document.createElement("div");
        partnerEl.className = "meta";
        partnerEl.textContent = `Pengganti: ${item.counterpart_name || item.requester_name || "-"}`;

        const reasonEl = document.createElement("div");
        reasonEl.className = "muted";
        reasonEl.textContent = item.reason || "-";

        card.append(top, partnerEl, reasonEl);
        swapList.appendChild(card);
      });
    } catch (_err) {
      swapList.innerHTML = '<div class="muted">Gagal memuat riwayat tukar jaga.</div>';
    }
  }
  btnShiftSwapRefresh?.addEventListener("click", loadShiftSwapHistory);

  const danruCard = document.querySelector("[data-dsbev1-danru-card]");
  danruCard?.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-dsbev1-danru-action]");
    if (!button) return;
    const action = button.dataset.dsbev1DanruAction;
    const requestId = Number(button.dataset.requestId || 0);
    if (!requestId || !["approve", "reject"].includes(action)) return;
    let note = "";
    if (action === "reject") {
      note = (window.prompt("Alasan penolakan Tukar Jaga:") || "").trim();
      if (!note) return;
    } else if (!window.confirm("Setujui permohonan Tukar Jaga ini?")) {
      return;
    }

    const row = button.closest("[data-dsbev1-danru-request]");
    const status = danruCard.querySelector("[data-dsbev1-danru-status]");
    danruCard.querySelectorAll("[data-dsbev1-danru-action]").forEach((item) => { item.disabled = true; });
    if (status) status.textContent = "Menyimpan keputusan...";
    try {
      const response = await fetch(`/api/employee/shift-swap/danru/${requestId}/${action}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken() },
        body: JSON.stringify({ note }),
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || !result.ok) throw new Error(result.message || "Keputusan Tukar Jaga gagal disimpan.");

      row?.remove();
      danruCard.querySelectorAll("[data-dsbev1-danru-action]").forEach((item) => { item.disabled = false; });
      const pending = danruCard.querySelector('[data-dsbev1-danru-kpi="pending"]');
      const decided = danruCard.querySelector(`[data-dsbev1-danru-kpi="${action === "approve" ? "approved" : "rejected"}"]`);
      if (pending) pending.textContent = String(Math.max(0, Number(pending.textContent) - 1));
      if (decided) decided.textContent = String(Number(decided.textContent || 0) + 1);
      const pendingBadge = danruCard.querySelector("[data-dsbev1-danru-pending]");
      if (pendingBadge && pending) pendingBadge.textContent = `${pending.textContent} Menunggu`;
      if (!danruCard.querySelector("[data-dsbev1-danru-request]")) {
        const empty = document.createElement("div");
        empty.className = "hris-banner hris-banner--info";
        empty.textContent = "Belum ada pengajuan Tukar Jaga yang menunggu persetujuan.";
        danruCard.querySelector("[data-dsbev1-danru-list]")?.append(empty);
      }
      if (status) status.textContent = result.message || "Keputusan tersimpan.";
      const profileButton = document.getElementById("btnProfileNotif");
      if (profileButton) profileButton.dataset.danruPending = pending?.textContent || "0";
      window.dispatchEvent(new CustomEvent("dsbev1:notifications-refresh"));
    } catch (error) {
      if (status) status.textContent = error.message || "Keputusan Tukar Jaga gagal disimpan.";
      danruCard.querySelectorAll("[data-dsbev1-danru-action]").forEach((item) => { item.disabled = false; });
    }
  });

  window.addEventListener("dsbev1:history-panel-selected", (event) => {
    if (event.detail?.key === "shift") loadShiftSwapHistory();
    if (event.detail?.key === "regularization") loadRegularizations();
  });

  // ── Attendance Regularization / Correction ─────────────────────────────────
  const regForm = document.getElementById("dsbRegForm");
  const regSheet = document.getElementById("regSheet");
  const regSheetClose = document.getElementById("regSheetClose");
  const regType = document.getElementById("dsbRegType");
  const regDate = document.getElementById("dsbRegDate");
  const regTime = document.getElementById("dsbRegTime");
  const regReason = document.getElementById("dsbRegReason");
  const btnRegSubmit = document.getElementById("btnRegSubmit");
  const btnRegDraft = document.getElementById("btnRegDraft");
  const btnRegRefresh = document.getElementById("btnRegRefresh");
  const regPendingCount = document.getElementById("regPendingCount");
  const regList = document.getElementById("dsbRegList");
  const regToast = document.getElementById("dsbRegToast");
  const regSheetToast = document.getElementById("dsbRegSheetToast");
  const regDetailModal = document.getElementById("regDetailModal");
  const regDetailClose = document.getElementById("regDetailClose");
  const regDetailType = document.getElementById("regDetailType");
  const regDetailRange = document.getElementById("regDetailRange");
  const regDetailStatus = document.getElementById("regDetailStatus");
  const regDetailReason = document.getElementById("regDetailReason");
  const regDetailNote = document.getElementById("regDetailNote");

  const REG_TYPE_LABELS = {
    missing_checkin: { id: "Lupa Check-in", en: "Missing Check In" },
    missing_checkout: { id: "Lupa Check-out", en: "Missing Check Out" },
    update_checkin: { id: "Perbarui Check-in", en: "Update Check In" },
    update_checkout: { id: "Perbarui Check-out", en: "Update Check Out" },
  };

  function currentUiLanguage() {
    try {
      return document.body?.dataset.lang || localStorage.getItem("gmi_language") || "en";
    } catch (_err) {
      return document.body?.dataset.lang || "en";
    }
  }

  function localizeRegTypeOptions() {
    const language = currentUiLanguage() === "id" ? "id" : "en";
    regType?.querySelectorAll("option").forEach((option) => {
      const labels = REG_TYPE_LABELS[option.value];
      if (labels) option.textContent = labels[language];
    });
  }

  function syncRegTypeSelection(selectedVal) {
    if (!regType) return;
    if (selectedVal) regType.value = selectedVal;
    if (!regType.value && regType.options.length > 0) regType.value = regType.options[0].value;
  }

  function openRegSheet() {
    if (!regSheet) return;
    syncRegTypeSelection(regType?.value || "missing_checkin");
    if (regSheetToast) regSheetToast.classList.remove("show");
    regSheet.hidden = false;
    regSheet.setAttribute("aria-hidden", "false");
  }

  function closeRegSheet() {
    if (!regSheet) return;
    if (window.DSBEV1RequestToggle?.close) {
      window.DSBEV1RequestToggle.close();
      return;
    }
    regSheet.hidden = true;
    regSheet.setAttribute("aria-hidden", "true");
  }

  function openRegDetail(item) {
    if (!regDetailModal || !item) return;
    if (regDetailType) regDetailType.textContent = item.dataset.type || "-";
    if (regDetailRange) regDetailRange.textContent = item.dataset.range || "-";
    if (regDetailStatus) regDetailStatus.textContent = item.dataset.status || "-";
    if (regDetailReason) regDetailReason.textContent = item.dataset.reason || "-";
    if (regDetailNote) regDetailNote.textContent = item.dataset.note || "-";
    if (!regDetailModal.open) regDetailModal.showModal();
  }

  function showRegToast(tone, msg, opts = {}) {
    const target = opts.target || (regSheet && !regSheet.hidden && regSheetToast ? regSheetToast : regToast);
    core().showToast?.(tone, msg, { target });
  }

  async function loadRegularizations() {
    if (!regList) return;
    try {
      regList.innerHTML = '<div class="muted">Memuat data...</div>';
      const resp = await fetch("/api/attendance/regularizations", { credentials: "same-origin" });
      const json = await resp.json().catch(() => ({}));
      const items = Array.isArray(json.data) ? json.data : [];
      const pendingCount = items.filter((r) => String(r.status || "").toLowerCase() === "pending").length;
      if (regPendingCount) {
        regPendingCount.textContent = `Menunggu: ${pendingCount}`;
        regPendingCount.classList.toggle("is-pending", pendingCount > 0);
      }
      regList.innerHTML = "";
      if (!items.length) {
        regList.innerHTML = '<div class="muted">Belum ada pengajuan koreksi presensi.</div>';
        return;
      }
      items.forEach((item) => {
        const typeLabel = item.type_label || item.regularization_type || "Koreksi";
        const range = `${item.work_date || "-"} · ${item.time || "-"}`;
        const st = String(item.status || "draft").toLowerCase();
        const stLabel = item.status_label || st;

        const card = document.createElement("div");
        card.className = "story-item";
        card.dataset.type = typeLabel;
        card.dataset.range = range;
        card.dataset.status = stLabel;
        card.dataset.reason = item.reason || "-";
        card.dataset.note = item.review_note || item.note || "-";

        const top = document.createElement("div");
        top.className = "story-row";
        const typeBadge = document.createElement("span");
        typeBadge.className = "badge";
        typeBadge.textContent = typeLabel;
        const dateEl = document.createElement("span");
        dateEl.className = "story-date";
        dateEl.textContent = range;
        top.append(typeBadge, dateEl);

        const bot = document.createElement("div");
        bot.className = "story-row";
        const stBadge = document.createElement("span");
        stBadge.className = `badge ${st === "approved" ? "badge-approved" : st === "rejected" || st === "cancelled" ? "badge-rejected" : "badge-pending"}`;
        stBadge.textContent = stLabel;
        const meta = document.createElement("span");
        meta.className = "meta";
        meta.textContent = "Tap untuk detail";
        bot.append(stBadge, meta);

        let actions = null;
        if (item.can_submit || item.can_cancel) {
          actions = document.createElement("div");
          actions.className = "story-row";
          if (item.can_submit) {
            const sub = document.createElement("button");
            sub.type = "button";
            sub.className = "btn secondary";
            sub.textContent = "Kirim draft";
            sub.addEventListener("click", (event) => {
              event.stopPropagation();
              transitionRegularization(item.id, "submit", sub);
            });
            actions.appendChild(sub);
          }
          if (item.can_cancel) {
            const can = document.createElement("button");
            can.type = "button";
            can.className = "btn secondary";
            can.textContent = "Batalkan";
            can.addEventListener("click", (event) => {
              event.stopPropagation();
              transitionRegularization(item.id, "cancel", can);
            });
            actions.appendChild(can);
          }
        }

        card.append(top, bot);
        if (actions) card.appendChild(actions);
        regList.appendChild(card);
      });
    } catch (_err) {
      regList.innerHTML = '<div class="muted">Gagal memuat riwayat koreksi.</div>';
    }
  }

  async function transitionRegularization(id, action, button) {
    if (!id) return;
    if (button) button.disabled = true;
    try {
      const resp = await fetch(`/api/attendance/regularizations/${id}/${action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken() },
        body: JSON.stringify({}),
      });
      const json = await resp.json().catch(() => ({}));
      showRegToast(resp.ok ? "success" : "error", json.message || "Status diperbarui.", { target: regToast });
      if (resp.ok) await loadRegularizations();
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function submitRegularization(requestAction) {
    if (!regType?.value || !regDate?.value || !regTime?.value || !(regReason?.value || "").trim()) {
      showRegToast("error", "Lengkapi jenis, tanggal, jam, dan alasan koreksi.");
      return;
    }
    if (btnRegSubmit) btnRegSubmit.disabled = true;
    if (btnRegDraft) btnRegDraft.disabled = true;
    const activeButton = requestAction === "draft" ? btnRegDraft : btnRegSubmit;
    const idleLabel = activeButton?.textContent || "";
    if (activeButton) activeButton.textContent = requestAction === "draft" ? "Menyimpan..." : "Mengirim...";
    try {
      const resp = await fetch("/api/attendance/regularizations", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken() },
        body: JSON.stringify({
          regularization_type: regType.value,
          work_date: regDate.value,
          time: regTime.value,
          reason: regReason.value.trim(),
          request_action: requestAction,
        }),
      });
      const json = await resp.json().catch(() => ({}));
      if (resp.ok) {
        regForm?.reset();
        syncRegTypeSelection("missing_checkin");
        closeRegSheet();
        showRegToast("success", json.message || "Pengajuan koreksi diproses.", { target: regToast });
        await loadRegularizations();
      } else {
        showRegToast("error", json.message || "Pengajuan koreksi gagal.");
      }
    } catch (_err) {
      showRegToast("error", "Gagal mengirim pengajuan koreksi.");
    } finally {
      if (btnRegSubmit) btnRegSubmit.disabled = false;
      if (btnRegDraft) btnRegDraft.disabled = false;
      if (activeButton) activeButton.textContent = idleLabel;
    }
  }

  window.addEventListener("dsbev1:request-panel-selected", (event) => {
    if (event.detail?.key === "regularization") openRegSheet();
  });
  regSheetClose?.addEventListener("click", closeRegSheet);
  regDetailClose?.addEventListener("click", () => {
    if (regDetailModal?.open) regDetailModal.close();
  });
  regList?.addEventListener("click", (e) => {
    const target = e.target.closest(".story-item");
    if (target) openRegDetail(target);
  });
  regForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    submitRegularization("submit");
  });
  btnRegDraft?.addEventListener("click", () => submitRegularization("draft"));
  btnRegRefresh?.addEventListener("click", loadRegularizations);
  localizeRegTypeOptions();
  window.addEventListener("gmi:language-applied", () => {
    localizeRegTypeOptions();
  });

  // ── Overtime authorization and live progress ──────────────────────────────
  const overtimeForm = document.getElementById("dsbOvertimeForm");
  const overtimeSheetStatus = document.getElementById("dsbOvertimeSheetStatus");
  const overtimeSubmit = document.getElementById("btnOvertimeSubmit");
  const overtimeClose = document.getElementById("btnOvertimeClose");
  const overtimeHistoryPanel = document.getElementById("dsbOvertimeHistoryPanel");
  const overtimeBadge = document.getElementById("dsbOvertimeActiveBadge");
  const overtimeRowsTarget = overtimeHistoryPanel?.querySelector(".story-list") || null;
  const overtimeHoursFields = document.getElementById("overtimeHoursFields");
  const overtimeDutyFields = document.getElementById("overtimeDutyFields");
  const overtimePostCheckoutFields = document.getElementById("overtimePostCheckoutFields");
  const overtimePostCheckoutEmpty = document.getElementById("overtimePostCheckoutEmpty");
  const overtimePostCheckoutFormBody = document.getElementById("overtimePostCheckoutFormBody");
  const overtimePostDutyFields = document.getElementById("overtimePostDutyFields");
  const overtimePostDutyEmpty = document.getElementById("overtimePostDutyEmpty");
  const overtimePostDutyFormBody = document.getElementById("overtimePostDutyFormBody");
  const overtimeKindToggle = document.querySelector(".dsb-overtime-kind-toggle");
  const overtimePostGroupBtn = document.querySelector('[data-overtime-kind="post_group"]');
  const overtimePostSubToggle = document.getElementById("overtimePostSubToggle");
  const overtimePostCheckoutBtn = document.querySelector('[data-overtime-kind="post_checkout"]');
  const overtimePostDutyBtn = document.querySelector('[data-overtime-kind="post_duty"]');
  let lastPostSubKind = "post_checkout";
  let postCheckoutTabVisible = false;
  let postDutyTabVisible = false;
  function syncOvertimePostGroupVisibility() {
    const showGroup = postCheckoutTabVisible || postDutyTabVisible;
    if (overtimePostGroupBtn) overtimePostGroupBtn.hidden = !showGroup;
    overtimeKindToggle?.classList.toggle("has-post-checkout", showGroup);
    overtimeKindToggle?.classList.remove("has-post-duty");
  }
  const overtimePostCheckoutDate = document.getElementById("overtimePostCheckoutDate");
  const overtimePostCheckoutEvidence = document.getElementById("overtimePostCheckoutEvidence");
  const overtimePostCheckoutConfirm = document.getElementById("overtimePostCheckoutConfirm");
  const overtimeInstructedByName = document.getElementById("overtimeInstructedByName");
  const overtimeInstructedByRole = document.getElementById("overtimeInstructedByRole");
  const overtimeInstructionChannel = document.getElementById("overtimeInstructionChannel");
  const overtimePostDutyDate = document.getElementById("overtimePostDutyDate");
  const overtimePostDutyEvidence = document.getElementById("overtimePostDutyEvidence");
  const overtimePostDutyMode = document.getElementById("overtimePostDutyMode");
  const overtimePostDutyConfirm = document.getElementById("overtimePostDutyConfirm");
  const overtimePostDutyByName = document.getElementById("overtimePostDutyByName");
  const overtimePostDutyByRole = document.getElementById("overtimePostDutyByRole");
  const overtimePostDutyChannel = document.getElementById("overtimePostDutyChannel");
  const overtimePostDutyIncidentRef = document.getElementById("overtimePostDutyIncidentRef");
  const postCheckoutPrompt = document.getElementById("dsbPostCheckoutPrompt");
  const postCheckoutPromptBtn = document.getElementById("btnDsbPostCheckoutOpen");
  const postDutyPrompt = document.getElementById("dsbPostDutyPrompt");
  const postDutyPromptBtn = document.getElementById("btnDsbPostDutyOpen");
  const overtimeDutyDate = document.getElementById("overtimeDutyDate");
  const overtimeDutyMode = document.getElementById("overtimeDutyMode");
  if (overtimeDutyDate) {
    const now = new Date();
    const localDate = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
    overtimeDutyDate.min = localDate;
    overtimeDutyDate.value = localDate;
  }
  let overtimeAuthorizationType = "hours";
  let overtimeAuthorizationRows = [];
  let postCheckoutCandidates = [];
  let postCheckoutPolicyMeta = { enabled: false, empty_reason: "" };
  let postDutyCandidates = [];
  let postDutyPolicyMeta = { enabled: false, empty_reason: "" };
  const INSTRUCTION_CHANNEL_LABELS = {
    verbal: "Verbal",
    whatsapp: "WhatsApp",
    email: "Email",
    memo: "Memo / Surat Tugas",
    lainnya: "Lainnya",
  };

  function overtimeDuration(minutes) {
    const total = Math.max(0, Number(minutes || 0));
    const hours = Math.floor(total / 60);
    const remainder = total % 60;
    return hours && remainder ? `${hours} jam ${remainder} menit` : hours ? `${hours} jam` : `${remainder} menit`;
  }

  function overtimeAuthorizationLabel(row) {
    const status = String(row.status || "").toLowerCase();
    const stage = String(row.live_status || row.lifecycle_stage || "").toLowerCase();
    const isPostDuty = row.authorization_type === "duty" && row.approval_timing === "post_checkout";
    if (isPostDuty && stage === "claim_created") return "Duty susulan tercatat · dikirim ke Admin";
    if (isPostDuty && status === "approved") return "Disetujui Client PIC · tunggu Timesheet";
    if (isPostDuty && status === "submitted") return "Duty darurat menunggu PIC Client";
    if (row.authorization_type === "duty" && stage === "claim_created") return "Duty tercatat · dikirim ke Admin";
    if (row.authorization_type === "duty" && stage === "no_overtime") return "Duty tanpa menit kerja di Timesheet";
    if (row.authorization_type === "duty" && status === "approved") return "Roster duty dibuat · tunggu jadwal";
    if (row.authorization_type === "duty" && status === "submitted") return "Menunggu approval PIC Client";
    if (status === "submitted") return "Menunggu approval PIC Client";
    if (stage === "in_progress") return "Overtime berjalan";
    if (stage === "over_cap") return "Batas disetujui tercapai · segera checkout";
    if (stage === "claim_created") return "Jam aktual dikirim ke Admin";
    if (stage === "claim_conflict") return "Konflik klaim · ditinjau Admin";
    if (stage === "policy_blocked") return "Terblokir aturan Policy";
    if (stage === "checkout_recorded") return "Checkout tercatat · menunggu Timesheet";
    if (stage === "no_overtime") return "Tidak ada kelebihan setelah jadwal";
    if (status === "approved") return "Approved · aktif pada jadwal ini";
    if (status === "rejected") return "Ditolak Client PIC";
    if (status === "cancelled") return "Dibatalkan";
    return status || "-";
  }

  function showOvertimeBadge(rows) {
    if (!overtimeBadge) return;
    const active = rows.find((row) => row.authorization_type !== "duty" && String(row.status || "").toLowerCase() === "approved" && !row.checkout_at);
    if (!active) {
      overtimeBadge.hidden = true;
      return;
    }
    const title = overtimeBadge.querySelector("[data-dsb-overtime-badge-title]");
    const detail = overtimeBadge.querySelector("[data-dsb-overtime-badge-detail]");
    const stage = String(active.live_status || active.lifecycle_stage || "").toLowerCase();
    const actual = Number(active.live_overtime_minutes || 0);
    const overCap = Number(active.live_over_cap_minutes || 0);
    if (title) title.textContent = stage === "over_cap" ? "Batas overtime disetujui sudah tercapai" : stage === "in_progress" ? "Overtime berjalan · disetujui Client" : "Overtime disetujui Client";
    if (detail) {
      const capText = `Plafon ${overtimeDuration(active.approved_minutes)}${active.approved_until ? ` sampai ${String(active.approved_until).replace("T", " ")}` : ""}.`;
      detail.textContent = stage === "over_cap"
        ? `${capText} Sudah melebihi plafon ${overtimeDuration(overCap)}; segera checkout. Waktu di atas plafon tidak dihitung sebagai overtime disetujui.`
        : stage === "in_progress"
          ? `${capText} Berjalan ${overtimeDuration(actual)}. Checkout saat pekerjaan selesai.`
          : `Persetujuan aktif untuk maksimum ${overtimeDuration(active.approved_minutes)}. Setelah jadwal selesai, lanjutkan pekerjaan sesuai arahan lalu checkout saat selesai.`;
    }
    overtimeBadge.hidden = false;
  }

  function renderOvertimeAuthorizations(rows) {
    if (!overtimeRowsTarget) return;
    if (!rows.length) {
      overtimeRowsTarget.innerHTML = '<div class="muted">Belum ada pengajuan overtime.</div>';
      return;
    }
    overtimeRowsTarget.replaceChildren();
    rows.forEach((row) => {
      const card = document.createElement("article");
      card.className = "story-item";
      const heading = document.createElement("div");
      heading.className = "story-row";
      const title = document.createElement("strong");
      const isPostCheckout = row.approval_timing === "post_checkout";
      const isPostDuty = row.authorization_type === "duty" && isPostCheckout;
      title.textContent = `${isPostDuty ? "Duty darurat / susulan" : row.authorization_type === "duty" ? "Lembur 1 hari duty" : isPostCheckout ? "Lembur aktual (post check-out)" : "Tambahan jam"} · ${row.work_date || "-"}`;
      const status = document.createElement("span");
      status.className = `badge ${row.status === "approved" ? "badge-approved" : row.status === "rejected" || row.status === "cancelled" ? "badge-rejected" : "badge-pending"}`;
      status.textContent = overtimeAuthorizationLabel(row);
      heading.append(title, status);
      const badgeRow = document.createElement("div");
      badgeRow.className = "dsb-ot-badge-row";
      if (isPostDuty) {
        const timingPill = document.createElement("span");
        timingPill.className = "dsb-ot-pill is-timing";
        timingPill.textContent = "Post-Duty · Darurat";
        badgeRow.appendChild(timingPill);
      } else if (isPostCheckout) {
        const timingPill = document.createElement("span");
        timingPill.className = "dsb-ot-pill is-timing";
        timingPill.textContent = "Post check-out";
        badgeRow.appendChild(timingPill);
      }
      if (row.exceeds_policy_max) {
        const warnPill = document.createElement("span");
        warnPill.className = "dsb-ot-pill is-warn";
        warnPill.textContent = "Melebihi Maks Policy";
        badgeRow.appendChild(warnPill);
      }
      if (row.is_overdue) {
        const overduePill = document.createElement("span");
        overduePill.className = "dsb-ot-pill is-overdue";
        overduePill.textContent = "Overdue SLA";
        badgeRow.appendChild(overduePill);
      }
      const schedule = document.createElement("small");
      schedule.className = "meta";
      schedule.textContent = isPostDuty
        ? `${row.duty_mode_label || (row.duty_mode === "replacement" ? "Penggantian" : "Penambahan personel")} · hadir ${overtimeDuration(row.observed_minutes || row.requested_minutes)}${row.duty_shift_name ? ` · ref shift ${row.duty_shift_name}` : ""}${row.replacement_employee_name ? ` · menggantikan ${row.replacement_employee_name}` : ""}`
        : row.authorization_type === "duty"
        ? `${row.duty_mode_label || (row.duty_mode === "replacement" ? "Penggantian" : "Penambahan personel")}${row.duty_shift_name ? ` · Shift ${row.duty_shift_name} ${row.duty_shift_start || ""}–${row.duty_shift_end || ""}` : ""}${row.replacement_employee_name ? ` · menggantikan ${row.replacement_employee_name}` : ""}`
        : isPostCheckout
          ? `Jadwal ${row.scheduled_start || "--:--"}–${row.scheduled_end || "--:--"} · aktual ${overtimeDuration(row.observed_minutes || row.requested_minutes)}${row.policy_version ? ` · policy ${row.policy_version}` : ""}`
          : `Jadwal ${row.scheduled_start || "--:--"}–${row.scheduled_end || "--:--"} · diminta ${overtimeDuration(row.requested_minutes)}${row.status === "approved" ? ` · plafon ${overtimeDuration(row.approved_minutes)}` : ""}`;
      const actual = document.createElement("small");
      actual.className = "meta";
      actual.textContent = isPostDuty
        ? `Perintah: ${row.instructed_by_name || "-"} (${row.instructed_by_role || "-"} · ${INSTRUCTION_CHANNEL_LABELS[row.instruction_channel] || row.instruction_channel || "-"})${row.incident_reference ? ` · Ref: ${row.incident_reference}` : ""} · Check-out ${row.checkout_at || "-"}${row.rejection_reason ? ` · Alasan tolak: ${row.rejection_reason}` : ""}`
        : row.authorization_type === "duty"
        ? (row.generated_roster_id ? `Roster tambahan #${row.generated_roster_id} dibuat setelah approval.` : `Alasan: ${row.reason || "-"}`)
        : isPostCheckout
          ? `Instruksi: ${row.instructed_by_name || "-"} (${row.instructed_by_role || "-"} · ${INSTRUCTION_CHANNEL_LABELS[row.instruction_channel] || row.instruction_channel || "-"}) · Check-out ${row.checkout_at || "-"}${row.rejection_reason ? ` · Alasan tolak: ${row.rejection_reason}` : ""}`
          : row.checkout_at
          ? `Check-out ${row.checkout_at} · overtime aktual disetujui ${overtimeDuration(row.actual_minutes)}${Number(row.over_cap_minutes || 0) ? ` · lebih plafon ${overtimeDuration(row.over_cap_minutes)}` : ""}`
          : row.status === "approved" ? `Waktu overtime berjalan ${overtimeDuration(row.live_overtime_minutes)} · silakan checkout saat pekerjaan selesai.` : `Arahan PIC: ${row.reason || "-"}`;
      card.append(heading);
      if (badgeRow.childElementCount) card.appendChild(badgeRow);
      card.append(schedule, actual);
      if (row.claim_request_id) {
        const claim = document.createElement("small");
        claim.className = "meta";
        claim.textContent = `Terkirim ke Admin sebagai klaim Overtime #${row.claim_request_id}.`;
        card.appendChild(claim);
      }
      if (row.allowed_actions?.cancel) {
        const actionRow = document.createElement("div");
        actionRow.className = "story-row";
        const cancel = document.createElement("button");
        cancel.type = "button";
        cancel.className = "btn secondary";
        cancel.textContent = "Batalkan pengajuan";
        cancel.addEventListener("click", () => transitionOvertimeAuthorization(row.id, "cancel", cancel));
        actionRow.appendChild(cancel);
        card.appendChild(actionRow);
      }
      overtimeRowsTarget.appendChild(card);
    });
  }

  function renderPostCheckoutEvidence() {
    if (!overtimePostCheckoutEvidence) return;
    const selectedDate = String(overtimePostCheckoutDate?.value || "");
    const item = postCheckoutCandidates.find((c) => c.work_date === selectedDate) || null;
    if (!item) {
      overtimePostCheckoutEvidence.hidden = true;
      if (overtimeSubmit && overtimeAuthorizationType === "post_checkout") overtimeSubmit.disabled = true;
      return;
    }
    const set = (selector, text) => {
      const el = overtimePostCheckoutEvidence.querySelector(selector);
      if (el) el.textContent = text;
    };
    set("[data-pc-schedule]", `${item.shift_name ? `${item.shift_name} · ` : ""}${item.scheduled_start || "--:--"}–${item.scheduled_end || "--:--"}${item.is_overnight ? " (+1)" : ""}`);
    set("[data-pc-observed]", overtimeDuration(item.observed_minutes));
    set("[data-pc-checkin]", item.checkin_at || "-");
    set("[data-pc-checkout]", item.checkout_at || "-");
    const maxWarn = overtimePostCheckoutEvidence.querySelector("[data-pc-max-warning]");
    if (maxWarn) {
      if (item.exceeds_policy_max) {
        maxWarn.textContent = `Durasi aktual (${overtimeDuration(item.observed_minutes)}) melebihi batas harian policy (${overtimeDuration(item.maximum_daily_minutes)}). Pengajuan tetap dikirim penuh dengan tanda peringatan; perhitungan akhir tetap mengikuti policy Overtime.`;
        maxWarn.hidden = false;
      } else {
        maxWarn.hidden = true;
      }
    }
    const blockerBox = overtimePostCheckoutEvidence.querySelector("[data-pc-blocker]");
    const blockers = Array.isArray(item.blockers) ? item.blockers : [];
    if (blockerBox) {
      if (blockers.length) {
        blockerBox.textContent = blockers.map((b) => b.message || b.code).join(" ");
        blockerBox.hidden = false;
      } else {
        blockerBox.hidden = true;
      }
    }
    overtimePostCheckoutEvidence.hidden = false;
    if (overtimeSubmit && overtimeAuthorizationType === "post_checkout") overtimeSubmit.disabled = !item.eligible;
  }

  function renderPostCheckoutCandidates() {
    const policyEnabled = Boolean(postCheckoutPolicyMeta?.enabled);
    const hasAny = postCheckoutCandidates.length > 0;
    const showTab = policyEnabled || hasAny;
    const eligibleCount = postCheckoutCandidates.filter((c) => c.eligible).length;
    postCheckoutTabVisible = showTab;
    if (overtimePostCheckoutBtn) overtimePostCheckoutBtn.hidden = !showTab;
    syncOvertimePostGroupVisibility();
    if (overtimePostCheckoutEmpty) {
      overtimePostCheckoutEmpty.hidden = !policyEnabled || hasAny;
      const titleEl = overtimePostCheckoutEmpty.querySelector("[data-pc-empty-title]");
      const detailEl = overtimePostCheckoutEmpty.querySelector("[data-pc-empty-detail]");
      if (titleEl && postCheckoutPolicyMeta?.policy_name) {
        titleEl.textContent = `Policy aktif: ${postCheckoutPolicyMeta.policy_name}`;
      }
      if (detailEl) {
        const windowInfo = postCheckoutPolicyMeta?.post_checkout_max_days
          ? ` (batas ${postCheckoutPolicyMeta.post_checkout_max_days} hari · min ${postCheckoutPolicyMeta.minimum_eligible_minutes ?? 30} menit)`
          : "";
        detailEl.textContent = `${postCheckoutPolicyMeta?.empty_reason || "Belum ada catatan check-out melewati akhir jadwal shift yang memenuhi syarat."}${windowInfo}`;
      }
    }
    if (overtimePostCheckoutFormBody) overtimePostCheckoutFormBody.hidden = !hasAny;
    if (postCheckoutPrompt) {
      postCheckoutPrompt.hidden = eligibleCount === 0;
      const detail = postCheckoutPrompt.querySelector("[data-dsb-pc-prompt-detail]");
      const latest = postCheckoutCandidates.find((c) => c.eligible);
      if (detail && latest) {
        detail.textContent = `${latest.work_date} · kelebihan ${overtimeDuration(latest.observed_minutes)}. Jika atas instruksi PIC Client, ajukan secara eksplisit.`;
      }
    }
    if (overtimePostCheckoutDate) {
      const prev = overtimePostCheckoutDate.value;
      overtimePostCheckoutDate.innerHTML = '<option value="">Pilih tanggal check-out</option>' + postCheckoutCandidates.map((item) => {
        const flags = [
          !item.eligible ? "Terblokir" : "",
          item.exceeds_policy_max ? "Over Max" : "",
        ].filter(Boolean).join(" · ");
        const opt = document.createElement("option");
        opt.value = item.work_date;
        opt.textContent = `${item.work_date} · ${overtimeDuration(item.observed_minutes)}${flags ? ` (${flags})` : ""}`;
        return opt.outerHTML;
      }).join("");
      const firstEligible = postCheckoutCandidates.find((c) => c.eligible) || postCheckoutCandidates[0];
      overtimePostCheckoutDate.value = postCheckoutCandidates.some((c) => c.work_date === prev)
        ? prev
        : (firstEligible?.work_date || "");
    }
    if (!showTab && overtimeAuthorizationType === "post_checkout") {
      document.querySelector('[data-overtime-kind="hours"]')?.click();
    }
    renderPostCheckoutEvidence();
  }

  async function loadPostCheckoutCandidates() {
    if (!overtimePostCheckoutBtn && !postCheckoutPrompt) return;
    try {
      const response = await fetch("/api/overtime/authorizations/post-checkout-candidates?limit=10", { credentials: "same-origin" });
      const json = await response.json().catch(() => ({}));
      if (!response.ok || !json.ok) {
        postCheckoutCandidates = [];
        postCheckoutPolicyMeta = { enabled: false, empty_reason: "" };
      } else {
        postCheckoutCandidates = Array.isArray(json.data) ? json.data : [];
        postCheckoutPolicyMeta = json.policy && typeof json.policy === "object"
          ? json.policy
          : { enabled: postCheckoutCandidates.length > 0, empty_reason: "" };
      }
    } catch {
      postCheckoutCandidates = [];
      postCheckoutPolicyMeta = { enabled: false, empty_reason: "" };
    }
    renderPostCheckoutCandidates();
  }

  function renderPostDutyEvidence() {
    if (!overtimePostDutyEvidence) return;
    const selectedDate = String(overtimePostDutyDate?.value || "");
    const item = postDutyCandidates.find((c) => c.work_date === selectedDate) || null;
    if (!item) {
      overtimePostDutyEvidence.hidden = true;
      if (overtimeSubmit && overtimeAuthorizationType === "post_duty") overtimeSubmit.disabled = true;
      return;
    }
    const set = (selector, text) => {
      const el = overtimePostDutyEvidence.querySelector(selector);
      if (el) el.textContent = text;
    };
    set("[data-pd-day-source]", item.day_source_label || item.day_source || "-");
    set("[data-pd-observed]", overtimeDuration(item.observed_minutes));
    set("[data-pd-checkin]", item.checkin_at || "-");
    set("[data-pd-checkout]", item.checkout_at || "-");
    const tolNote = overtimePostDutyEvidence.querySelector("[data-pd-tolerance]");
    if (tolNote) {
      tolNote.textContent = `Toleransi policy: ${item.duty_shortfall_tolerance_minutes ?? 90} menit dari shift acuan (Cap maks ${overtimeDuration(item.duty_maximum_minutes || 720)}). Jika kurang di bawah toleransi: ${item.duty_below_minimum_behavior === "reject" ? "ditolak otomatis" : "dikonversi proporsional lembur jam"}.`;
      tolNote.hidden = false;
    }
    const maxWarn = overtimePostDutyEvidence.querySelector("[data-pd-max-warning]");
    if (maxWarn) {
      if (item.exceeds_policy_max) {
        maxWarn.textContent = `Durasi hadir (${overtimeDuration(item.observed_minutes)}) melebihi batas cap duty (${overtimeDuration(item.duty_maximum_minutes)}). Pengajuan tetap dapat dikirim untuk review Client PIC.`;
        maxWarn.hidden = false;
      } else {
        maxWarn.hidden = true;
      }
    }
    const blockerBox = overtimePostDutyEvidence.querySelector("[data-pd-blocker]");
    const blockers = Array.isArray(item.blockers) ? item.blockers : [];
    if (blockerBox) {
      if (blockers.length) {
        blockerBox.textContent = blockers.map((b) => b.message || b.code).join(" ");
        blockerBox.hidden = false;
      } else {
        blockerBox.hidden = true;
      }
    }
    overtimePostDutyEvidence.hidden = false;
    if (overtimeSubmit && overtimeAuthorizationType === "post_duty") overtimeSubmit.disabled = !item.eligible;
  }

  function renderPostDutyCandidates() {
    const policyEnabled = Boolean(postDutyPolicyMeta?.enabled);
    const hasAny = postDutyCandidates.length > 0;
    const showTab = policyEnabled || hasAny;
    const eligibleCount = postDutyCandidates.filter((c) => c.eligible).length;
    postDutyTabVisible = showTab;
    if (overtimePostDutyBtn) overtimePostDutyBtn.hidden = !showTab;
    syncOvertimePostGroupVisibility();
    if (overtimePostDutyEmpty) {
      overtimePostDutyEmpty.hidden = !policyEnabled || hasAny;
      const titleEl = overtimePostDutyEmpty.querySelector("[data-pd-empty-title]");
      const detailEl = overtimePostDutyEmpty.querySelector("[data-pd-empty-detail]");
      if (titleEl && postDutyPolicyMeta?.policy_name) {
        titleEl.textContent = `Policy aktif: ${postDutyPolicyMeta.policy_name}`;
      }
      if (detailEl) {
        const windowInfo = postDutyPolicyMeta?.post_checkout_max_days
          ? ` (batas ${postDutyPolicyMeta.post_checkout_max_days} hari · min ${postDutyPolicyMeta.minimum_eligible_minutes ?? 30} menit)`
          : "";
        detailEl.textContent = `${postDutyPolicyMeta?.empty_reason || "Belum ada catatan check-out pada hari Off / tanpa roster yang memenuhi syarat."}${windowInfo}`;
      }
    }
    if (overtimePostDutyFormBody) overtimePostDutyFormBody.hidden = !hasAny;
    if (postDutyPrompt) {
      postDutyPrompt.hidden = eligibleCount === 0;
      const detail = postDutyPrompt.querySelector("[data-dsb-pd-prompt-detail]");
      const latest = postDutyCandidates.find((c) => c.eligible);
      if (detail && latest) {
        detail.textContent = `${latest.work_date} (${latest.day_source_label || "Darurat"}) · hadir ${overtimeDuration(latest.observed_minutes)}. Jika atas perintah PIC Client, ajukan 1 hari duty susulan.`;
      }
    }
    if (overtimePostDutyDate) {
      const prev = overtimePostDutyDate.value;
      overtimePostDutyDate.innerHTML = '<option value="">Pilih tanggal check-out</option>' + postDutyCandidates.map((item) => {
        const flags = [
          !item.eligible ? "Terblokir" : "",
          item.exceeds_policy_max ? "Over Cap" : "",
        ].filter(Boolean).join(" · ");
        const opt = document.createElement("option");
        opt.value = item.work_date;
        opt.textContent = `${item.work_date} · ${overtimeDuration(item.observed_minutes)} · ${item.day_source_label || "Darurat"}${flags ? ` (${flags})` : ""}`;
        return opt.outerHTML;
      }).join("");
      const firstEligible = postDutyCandidates.find((c) => c.eligible) || postDutyCandidates[0];
      overtimePostDutyDate.value = postDutyCandidates.some((c) => c.work_date === prev)
        ? prev
        : (firstEligible?.work_date || "");
    }
    if (!showTab && overtimeAuthorizationType === "post_duty") {
      document.querySelector('[data-overtime-kind="hours"]')?.click();
    }
    renderPostDutyEvidence();
  }

  async function loadPostDutyCandidates() {
    if (!overtimePostDutyBtn && !postDutyPrompt) return;
    try {
      const response = await fetch("/api/overtime/authorizations/post-duty-candidates?limit=10", { credentials: "same-origin" });
      const json = await response.json().catch(() => ({}));
      if (!response.ok || !json.ok) {
        postDutyCandidates = [];
        postDutyPolicyMeta = { enabled: false, empty_reason: "" };
      } else {
        postDutyCandidates = Array.isArray(json.data) ? json.data : [];
        postDutyPolicyMeta = json.policy && typeof json.policy === "object"
          ? json.policy
          : { enabled: postDutyCandidates.length > 0, empty_reason: "" };
      }
    } catch {
      postDutyCandidates = [];
      postDutyPolicyMeta = { enabled: false, empty_reason: "" };
    }
    renderPostDutyCandidates();
  }

  async function loadOvertimeAuthorizations() {
    if (!overtimeRowsTarget && !overtimeBadge) return;
    if (overtimeRowsTarget) overtimeRowsTarget.innerHTML = '<div class="muted">Memuat riwayat overtime...</div>';
    try {
      const response = await fetch("/api/overtime/authorizations?limit=100", { credentials: "same-origin" });
      const json = await response.json().catch(() => ({}));
      if (!response.ok || !json.ok) throw new Error(json.message || "Riwayat overtime gagal dimuat.");
      overtimeAuthorizationRows = Array.isArray(json.data) ? json.data : [];
      renderOvertimeAuthorizations(overtimeAuthorizationRows);
      showOvertimeBadge(overtimeAuthorizationRows);
    } catch (error) {
      if (overtimeRowsTarget) overtimeRowsTarget.innerHTML = `<div class="muted">${error.message || "Riwayat overtime gagal dimuat."}</div>`;
      if (overtimeBadge) overtimeBadge.hidden = true;
    }
  }

  async function transitionOvertimeAuthorization(id, action, button) {
    if (button) button.disabled = true;
    try {
      const response = await fetch(`/api/overtime/authorizations/${Number(id)}/${action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken() },
        body: JSON.stringify({}),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok || !json.ok) throw new Error(json.message || "Status overtime gagal diperbarui.");
      showRegToast("success", json.message || "Pengajuan overtime dibatalkan.", { target: overtimeSheetStatus });
      await loadOvertimeAuthorizations();
    } catch (error) {
      showRegToast("error", error.message || "Status overtime gagal diperbarui.", { target: overtimeSheetStatus });
    } finally {
      if (button) button.disabled = false;
    }
  }

  overtimeClose?.addEventListener("click", () => window.DSBEV1RequestToggle?.close?.());
  overtimePostCheckoutDate?.addEventListener("change", renderPostCheckoutEvidence);
  overtimePostDutyDate?.addEventListener("change", renderPostDutyEvidence);
  postCheckoutPromptBtn?.addEventListener("click", () => {
    document.querySelector('[data-dsb-tab="requests"]')?.click();
    window.requestAnimationFrame(() => {
      window.DSBEV1RequestToggle?.select?.("overtime");
      overtimePostCheckoutBtn?.click();
      document.getElementById("overtimeSheet")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
  postDutyPromptBtn?.addEventListener("click", () => {
    document.querySelector('[data-dsb-tab="requests"]')?.click();
    window.requestAnimationFrame(() => {
      window.DSBEV1RequestToggle?.select?.("overtime");
      overtimePostDutyBtn?.click();
      document.getElementById("overtimeSheet")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
  document.querySelectorAll("[data-overtime-kind]").forEach((button) => button.addEventListener("click", () => {
    let kind = button.dataset.overtimeKind;
    if (kind === "post_group") {
      kind = (lastPostSubKind === "post_duty" && postDutyTabVisible)
        ? "post_duty"
        : (postCheckoutTabVisible ? "post_checkout" : "post_duty");
    }
    if (kind === "post_checkout" || kind === "post_duty") {
      lastPostSubKind = kind;
    }
    overtimeAuthorizationType = kind === "duty" ? "duty" : kind === "post_checkout" ? "post_checkout" : kind === "post_duty" ? "post_duty" : "hours";
    const isInPostGroup = overtimeAuthorizationType === "post_checkout" || overtimeAuthorizationType === "post_duty";
    if (overtimePostSubToggle) overtimePostSubToggle.hidden = !isInPostGroup;
    document.querySelectorAll("[data-overtime-kind]").forEach((item) => {
      const itemKind = item.dataset.overtimeKind;
      const selected = itemKind === overtimeAuthorizationType || (isInPostGroup && itemKind === "post_group");
      item.classList.toggle("is-active", selected);
      item.classList.toggle("primary", selected);
      item.classList.toggle("secondary", !selected);
      item.setAttribute("aria-pressed", selected ? "true" : "false");
    });
    const isDuty = overtimeAuthorizationType === "duty";
    const isPostCheckout = overtimeAuthorizationType === "post_checkout";
    const isPostDuty = overtimeAuthorizationType === "post_duty";
    const isHours = overtimeAuthorizationType === "hours";
    if (overtimeHoursFields) overtimeHoursFields.hidden = !isHours;
    if (overtimeDutyFields) overtimeDutyFields.hidden = !isDuty;
    if (overtimePostCheckoutFields) overtimePostCheckoutFields.hidden = !isPostCheckout;
    if (overtimePostDutyFields) overtimePostDutyFields.hidden = !isPostDuty;
    const reasonField = document.getElementById("overtimeReason");
    const reasonLabel = reasonField?.closest(".form-row")?.querySelector(".label");
    if (reasonLabel) reasonLabel.textContent = isPostDuty
      ? "Kronologi penebalan / perintah darurat"
      : isDuty
        ? "Alasan duty tambahan"
        : isPostCheckout
          ? "Rincian pekerjaan lembur aktual"
          : "Arahan PIC / alasan lembur";
    if (reasonField) reasonField.placeholder = isPostDuty
      ? "Jelaskan situasi darurat / penebalan dan alasan penugasan dari PIC Client"
      : isDuty
        ? "Jelaskan kebutuhan duty tambahan dan konteks penugasan"
        : isPostCheckout
          ? "Jelaskan pekerjaan yang diselesaikan setelah jadwal shift berakhir"
          : "Nama PIC, pekerjaan yang perlu diselesaikan, dan konteks arahan verbal";
    const hoursInput = document.getElementById("overtimeHours");
    if (hoursInput) { hoursInput.disabled = !isHours; hoursInput.required = isHours; }
    if (overtimeDutyDate) { overtimeDutyDate.disabled = !isDuty; overtimeDutyDate.required = isDuty; }
    if (overtimeDutyMode) { overtimeDutyMode.disabled = !isDuty; overtimeDutyMode.required = isDuty; }
    [overtimePostCheckoutDate, overtimePostCheckoutConfirm, overtimeInstructedByName, overtimeInstructedByRole, overtimeInstructionChannel].forEach((el) => {
      if (!el) return;
      el.disabled = !isPostCheckout;
      el.required = isPostCheckout;
    });
    [overtimePostDutyDate, overtimePostDutyMode, overtimePostDutyConfirm, overtimePostDutyByName, overtimePostDutyByRole, overtimePostDutyChannel].forEach((el) => {
      if (!el) return;
      el.disabled = !isPostDuty;
      el.required = isPostDuty;
    });
    if (overtimePostDutyIncidentRef) {
      overtimePostDutyIncidentRef.disabled = !isPostDuty;
      overtimePostDutyIncidentRef.required = false;
    }
    if (isPostCheckout) renderPostCheckoutEvidence();
    else if (isPostDuty) renderPostDutyEvidence();
    else if (overtimeSubmit) overtimeSubmit.disabled = false;
    if (overtimeSubmit) overtimeSubmit.textContent = isPostDuty
      ? "Ajukan 1 Hari Duty Susulan"
      : isDuty
        ? "Kirim pengajuan duty"
        : isPostCheckout
          ? "Ajukan lembur aktual"
          : "Kirim ke PIC Client";
  }));
  overtimeForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const hours = Number(document.getElementById("overtimeHours")?.value || 0);
    const reason = (document.getElementById("overtimeReason")?.value || "").trim();
    const dutyDate = String(overtimeDutyDate?.value || "");
    const dutyMode = String(overtimeDutyMode?.value || "");
    const pcDate = String(overtimePostCheckoutDate?.value || "");
    const pcConfirmed = Boolean(overtimePostCheckoutConfirm?.checked);
    const pcByName = String(overtimeInstructedByName?.value || "").trim();
    const pcByRole = String(overtimeInstructedByRole?.value || "").trim();
    const pcChannel = String(overtimeInstructionChannel?.value || "").trim();
    const pdDate = String(overtimePostDutyDate?.value || "");
    const pdMode = String(overtimePostDutyMode?.value || "");
    const pdConfirmed = Boolean(overtimePostDutyConfirm?.checked);
    const pdByName = String(overtimePostDutyByName?.value || "").trim();
    const pdByRole = String(overtimePostDutyByRole?.value || "").trim();
    const pdChannel = String(overtimePostDutyChannel?.value || "").trim();
    const pdIncidentRef = String(overtimePostDutyIncidentRef?.value || "").trim();
    const selectedCandidate = postCheckoutCandidates.find((c) => c.work_date === pcDate);
    const selectedDutyCandidate = postDutyCandidates.find((c) => c.work_date === pdDate);
    if (overtimeAuthorizationType === "post_duty") {
      if (!pdDate || !selectedDutyCandidate?.eligible) {
        showRegToast("error", "Pilih tanggal tugas darurat / hari Off yang memenuhi syarat.", { target: overtimeSheetStatus });
        return;
      }
      if (!["replacement", "addition"].includes(pdMode) || !pdConfirmed || !pdByName || !pdByRole || !pdChannel || !reason) {
        showRegToast("error", "Lengkapi jenis duty, centang konfirmasi perintah, nama & jabatan pemberi perintah, kanal, dan kronologi.", { target: overtimeSheetStatus });
        return;
      }
    } else if (overtimeAuthorizationType === "post_checkout") {
      if (!pcDate || !selectedCandidate?.eligible) {
        showRegToast("error", "Pilih tanggal lembur aktual yang memenuhi syarat.", { target: overtimeSheetStatus });
        return;
      }
      if (!pcConfirmed || !pcByName || !pcByRole || !pcChannel || !reason) {
        showRegToast("error", "Centang konfirmasi instruksi, isi pemberi instruksi, jabatan, kanal, dan rincian pekerjaan.", { target: overtimeSheetStatus });
        return;
      }
    } else if ((overtimeAuthorizationType === "hours" && (!Number.isFinite(hours) || hours < 0.5 || hours > 24))
      || (overtimeAuthorizationType === "duty" && (!dutyDate || !["replacement", "addition"].includes(dutyMode))) || !reason) {
      showRegToast("error", overtimeAuthorizationType === "duty"
        ? "Pilih tanggal duty, mode duty, dan alasan pengajuan."
        : "Isi durasi 0,5–24 jam dan arahan PIC Client.", { target: overtimeSheetStatus });
      return;
    }
    if (overtimeSubmit) { overtimeSubmit.disabled = true; overtimeSubmit.textContent = "Mengirim..."; }
    showRegToast("info", "Mengirim pengajuan overtime ke Client PIC...", { target: overtimeSheetStatus });
    try {
      const idempotencyKey = window.crypto?.randomUUID?.() || `dsbev1-overtime-${Date.now()}-${Math.random().toString(16).slice(2)}`;
      const body = overtimeAuthorizationType === "post_duty"
        ? {
            authorization_type: "duty",
            approval_timing: "post_checkout",
            work_date: pdDate,
            duty_mode: pdMode,
            employee_instruction_confirmed: true,
            instructed_by_name: pdByName,
            instructed_by_role: pdByRole,
            instruction_channel: pdChannel,
            incident_reference: pdIncidentRef || null,
            reason,
          }
        : overtimeAuthorizationType === "duty"
        ? { authorization_type: "duty", work_date: dutyDate, duty_mode: dutyMode, reason }
        : overtimeAuthorizationType === "post_checkout"
          ? {
              authorization_type: "hours",
              approval_timing: "post_checkout",
              work_date: pcDate,
              employee_instruction_confirmed: true,
              instructed_by_name: pcByName,
              instructed_by_role: pcByRole,
              instruction_channel: pcChannel,
              reason,
            }
          : { authorization_type: "hours", requested_minutes: Math.round(hours * 60), reason };
      const response = await fetch("/api/overtime/authorizations", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken(), "Idempotency-Key": idempotencyKey },
        body: JSON.stringify(body),
      });
      const json = await response.json().catch(() => ({}));
      if (!response.ok || !json.ok) throw new Error(json.message || "Pengajuan overtime gagal dikirim.");
      overtimeForm.reset();
      showRegToast(
        "success",
        overtimeAuthorizationType === "post_duty"
          ? "Pengajuan 1 hari duty susulan terkirim. Tunggu persetujuan PIC Client (pilih shift acuan)."
          : overtimeAuthorizationType === "duty"
            ? "Pengajuan duty terkirim. Tunggu approval PIC sebelum roster dibuat."
            : overtimeAuthorizationType === "post_checkout"
              ? "Pengajuan lembur aktual terkirim. Tunggu persetujuan penuh PIC Client."
              : "Pengajuan terkirim. Tunggu persetujuan PIC Client sebelum menghitung overtime.",
        { target: overtimeSheetStatus }
      );
      await Promise.all([loadOvertimeAuthorizations(), loadPostCheckoutCandidates(), loadPostDutyCandidates()]);
      window.DSBEV1RequestToggle?.close?.();
      document.querySelector('[data-overtime-kind="hours"]')?.click();
    } catch (error) {
      showRegToast("error", error.message || "Pengajuan overtime gagal dikirim.", { target: overtimeSheetStatus });
    } finally {
      if (overtimeSubmit) {
        overtimeSubmit.disabled = false;
        overtimeSubmit.textContent = overtimeAuthorizationType === "post_duty"
          ? "Ajukan 1 Hari Duty Susulan"
          : overtimeAuthorizationType === "duty"
            ? "Kirim pengajuan duty"
            : overtimeAuthorizationType === "post_checkout"
              ? "Ajukan lembur aktual"
              : "Kirim ke PIC Client";
      }
    }
  });
  window.addEventListener("dsbev1:request-panel-selected", (event) => {
    if (event.detail?.key === "overtime") {
      loadOvertimeAuthorizations();
      loadPostCheckoutCandidates();
      loadPostDutyCandidates();
    }
  });
  window.addEventListener("dsbev1:history-panel-selected", (event) => {
    if (event.detail?.key === "overtime") loadOvertimeAuthorizations();
  });
  window.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      loadOvertimeAuthorizations();
      loadPostCheckoutCandidates();
      loadPostDutyCandidates();
    }
  });
  loadPostCheckoutCandidates();
  loadPostDutyCandidates();
  window.setInterval(() => {
    loadOvertimeAuthorizations();
    loadPostCheckoutCandidates();
    loadPostDutyCandidates();
  }, 60_000);
  loadOvertimeAuthorizations();

  // ── Read-Only Payslip (Payroll My) ─────────────────────────────────────────
  const payslipPeriod = document.getElementById("dsbPayslipPeriod");
  const btnPayslipLoad = document.getElementById("btnPayslipLoad");
  const payslipContent = document.getElementById("dsbPayslipContent");

  function formatIdr(amount) {
    const num = Number(amount || 0);
    if (!Number.isFinite(num)) return "Rp 0";
    return new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 }).format(num);
  }

  async function loadPayslip() {
    if (!payslipPeriod || !payslipContent) return;
    if (!payslipPeriod.value) {
      const now = new Date();
      payslipPeriod.value = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
    }
    payslipContent.innerHTML = '<div class="muted">Memuat slip gaji...</div>';
    try {
      const resp = await fetch(`/api/payroll/my?period=${encodeURIComponent(payslipPeriod.value)}`, {
        credentials: "same-origin",
      });
      const json = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        payslipContent.innerHTML = `<div class="muted">${json.message || "Slip gaji tidak tersedia."}</div>`;
        return;
      }
      const record = json.data || {};
      if (!record.id && !record.net_pay && !record.take_home_pay && !record.base_salary) {
        payslipContent.innerHTML = `<div class="hris-banner hris-banner--info">Belum ada slip gaji yang dipublikasikan untuk periode ${payslipPeriod.value}.</div>`;
        return;
      }
      const net = record.net_pay ?? record.take_home_pay ?? record.total_pay ?? 0;
      const gross = record.gross_pay ?? record.base_salary ?? 0;
      const deductions = record.total_deductions ?? record.deductions ?? 0;
      payslipContent.innerHTML = `
        <dl class="legacy-facts">
          <dt>Periode</dt>
          <dd>${record.period || payslipPeriod.value}</dd>
          <dt>Status</dt>
          <dd>${record.status || "Published"}</dd>
          <dt>Pendapatan Bruto</dt>
          <dd>${formatIdr(gross)}</dd>
          <dt>Potongan</dt>
          <dd>${formatIdr(deductions)}</dd>
          <dt>Take Home Pay</dt>
          <dd>${formatIdr(net)}</dd>
        </dl>
      `;
    } catch (_err) {
      payslipContent.innerHTML = '<div class="muted">Gagal memuat slip gaji.</div>';
    }
  }
  btnPayslipLoad?.addEventListener("click", loadPayslip);

  let regLoaded = false;
  let essLoaded = false;
  window.addEventListener("dsbev1:view-changed", (e) => {
    const pane = Number(e?.detail?.pane);
    if (pane === 1 && !regLoaded) {
      regLoaded = true;
      loadRegularizations();
    }
    if (pane === 5 && !essLoaded) {
      essLoaded = true;
      loadShiftSwapHistory();
      if (payslipPeriod) loadPayslip();
    }
  });

  window.openShiftSwapModalLegacy = openShiftSwapModalLegacy;
})();
