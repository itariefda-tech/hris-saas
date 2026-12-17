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

  // ── Overtime mock form (Client Dashboard integration pending) ─────────────
  const overtimeForm = document.getElementById("dsbOvertimeForm");
  const overtimeMockNotice = document.getElementById("overtimeMockNotice");
  const overtimeClose = document.getElementById("btnOvertimeClose");
  overtimeClose?.addEventListener("click", () => window.DSBEV1RequestToggle?.close?.());
  overtimeForm?.addEventListener("reset", () => {
    window.setTimeout(() => {
      if (overtimeMockNotice) overtimeMockNotice.className = "presence-toast";
    }, 0);
  });
  overtimeForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    const isId = currentUiLanguage() === "id";
    if (overtimeMockNotice) {
      overtimeMockNotice.className = "presence-toast info show";
      overtimeMockNotice.textContent = isId
        ? "Form lembur tersimpan sebagai mock. Integrasi pengiriman ke Dashboard Client belum aktif."
        : "Overtime form is mock-only. Submission to the Client Dashboard is not active yet.";
    }
  });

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
