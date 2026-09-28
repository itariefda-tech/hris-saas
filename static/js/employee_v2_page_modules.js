(function(){
  const pageModules = {
    attendance: ["attendance", "attendance_check", "attendance_selfie_bank", "attendance_selfie", "attendance_permission", "attendance_report", "selfie"],
    patrol: ["emergency", "patrol", "patrol_gate", "patrol_incident", "patrol_evidence"],
    guardtur: ["guardtur", "guardtur_map", "guardtur_scanner", "guardtur_report", "guardtur_setup"],
    personal: ["personal", "personal_documents", "personal_hr", "personal_payroll", "personal_settings"],
  };

  function resolveModule(pageKey){
    return Object.entries(pageModules).find(([, pages]) => pages.includes(pageKey))?.[0] || "general";
  }

  function markModule(){
    const root = document.querySelector("[data-v2-page]");
    if (!root) return;
    const pageKey = root.dataset.v2Page || "general";
    const moduleName = resolveModule(pageKey);
    root.dataset.v2Module = moduleName;
    document.body.dataset.v2Module = moduleName;
  }

  window.EmployeeV2ModuleRegistry = {
    pageModules,
    resolveModule,
    markModule,
  };


  // Scoped widgets share the page adapter without duplicating its request or lifecycle owner.
  window.EmployeeV2PageWidgets = function({ qs, qsa, data, safeFetch, csrfToken, lifecycle }){
    function isoToDisplayDate(value){
      const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
      return match ? `${match[3]}-${match[2]}-${match[1]}` : "";
    }

    function displayToIsoDate(value){
      const raw = String(value || "").trim();
      const display = raw.match(/^(\d{2})-(\d{2})-(\d{4})$/);
      if (display) {
        const candidate = `${display[3]}-${display[2]}-${display[1]}`;
        const parsed = new Date(`${candidate}T00:00:00Z`);
        return parsed.getUTCFullYear() === Number(display[3])
          && parsed.getUTCMonth() + 1 === Number(display[2])
          && parsed.getUTCDate() === Number(display[1]) ? candidate : "";
      }
      return /^\d{4}-\d{2}-\d{2}$/.test(raw) ? raw : "";
    }

    function formatDatePickerInput(input){
      const digits = String(input.value || "").replace(/\D/g, "").slice(0, 8);
      const parts = [];
      if (digits.length > 0) parts.push(digits.slice(0, 2));
      if (digits.length > 2) parts.push(digits.slice(2, 4));
      if (digits.length > 4) parts.push(digits.slice(4, 8));
      input.value = parts.join("-");
    }

    function initDatePickers(){
      qsa("[data-date-picker]").forEach((field) => {
        if (field.dataset.datePickerInitialized === "1") return;
        const display = field.querySelector("[data-date-picker-display]");
        const native = field.querySelector("[data-date-picker-native]");
        const trigger = field.querySelector("[data-date-picker-trigger]");
        if (!display || !native || !trigger) return;
        field.dataset.datePickerInitialized = "1";
        const syncValidity = () => {
          const value = displayToIsoDate(display.value);
          display.setCustomValidity(display.value.trim() && !value ? "Gunakan format DD-MM-YYYY yang valid." : "");
          field.classList.toggle("is-invalid", Boolean(display.value.trim() && !value));
          if (value) native.value = value;
        };
        display.addEventListener("input", () => {
          formatDatePickerInput(display);
          syncValidity();
        });
        display.addEventListener("blur", syncValidity);
        native.addEventListener("change", () => {
          display.value = isoToDisplayDate(native.value);
          syncValidity();
        });
        trigger.addEventListener("click", () => {
          syncValidity();
          if (typeof native.showPicker === "function") native.showPicker();
          else native.click();
        });
      });
    }

    function syncDatePickerForm(form){
      let valid = true;
      form.querySelectorAll("[data-date-picker]").forEach((field) => {
        const display = field.querySelector("[data-date-picker-display]");
        const native = field.querySelector("[data-date-picker-native]");
        if (!display || !native) return;
        const iso = displayToIsoDate(display.value);
        display.setCustomValidity(display.value.trim() && !iso ? "Gunakan format DD-MM-YYYY yang valid." : "");
        field.classList.toggle("is-invalid", Boolean(display.value.trim() && !iso));
        if (iso) native.value = iso;
        if (display.value.trim() && !iso) valid = false;
      });
      return valid;
    }

    const DEFAULT_ATTENDANCE_MARQUEE = "Tetap fokus, bekerja aman, dan selesaikan tugas terbaikmu hari ini.";

    function attendanceAnnouncementsAvailable(){
      return Boolean(data.capabilities?.communication_announcement);
    }

    function setAttendanceAnnouncementMarquee(item){
      const title = String(item?.title || "").trim();
      const message = String(item?.message || "").trim();
      const text = title && message ? `${title} — ${message}` : (message || title || DEFAULT_ATTENDANCE_MARQUEE);
      const marquee = qs("[data-v2-attendance-announcement-text]");
      if (marquee) marquee.textContent = text;
    }

    function setAttendanceAnnouncementBadge(unreadCount){
      const badge = qs("[data-v2-announcement-badge]");
      const openButton = qs("[data-v2-announcement-open]");
      if (badge) {
        badge.hidden = unreadCount < 1;
        badge.textContent = unreadCount > 99 ? "99+" : String(unreadCount);
      }
      if (openButton) {
        openButton.setAttribute(
          "aria-label",
          unreadCount ? `${unreadCount} pengumuman belum dibaca. Buka pengumuman.` : "Buka pengumuman"
        );
      }
    }

    async function markAttendanceAnnouncementRead(announcementId){
      if (!announcementId) return false;
      const result = await safeFetch("/api/announcement/read", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
        body: JSON.stringify({ announcement_id: announcementId }),
      });
      return result.ok;
    }

    function renderAttendanceAnnouncements(items){
      const list = qs("[data-v2-announcement-list]");
      if (!list) return;
      list.replaceChildren();
      if (!items.length) {
        const empty = document.createElement("p");
        empty.textContent = "Belum ada pengumuman aktif.";
        list.append(empty);
        return;
      }
      items.forEach((item) => {
        const entry = document.createElement("button");
        entry.type = "button";
        entry.className = `attendance-announcement-item${item.read_at ? "" : " is-unread"}`;
        const title = document.createElement("strong");
        title.textContent = String(item.title || "Pengumuman");
        const message = document.createElement("span");
        message.textContent = String(item.message || "");
        const meta = document.createElement("small");
        meta.textContent = String(item.created_at || "");
        entry.append(title, message, meta);
        entry.addEventListener("click", async () => {
          if (!item.read_at) await markAttendanceAnnouncementRead(Number(item.id || 0));
          await loadAttendanceAnnouncements();
        });
        list.append(entry);
      });
    }

    async function loadAttendanceAnnouncements(){
      if (!attendanceAnnouncementsAvailable()) {
        setAttendanceAnnouncementMarquee(null);
        return;
      }
      const result = await safeFetch("/api/announcement/list", {
        method: "GET",
        cache: false,
        abortKey: "attendance_announcements",
      });
      if (!result.ok) return;
      const items = Array.isArray(result.data) ? result.data : [];
      const unreadItems = items.filter((item) => !item.read_at);
      setAttendanceAnnouncementMarquee(unreadItems[0] || items[0] || null);
      setAttendanceAnnouncementBadge(unreadItems.length);
      renderAttendanceAnnouncements(items);
    }

    function initAttendanceAnnouncements(){
      const openButton = qs("[data-v2-announcement-open]");
      const sheet = qs("[data-v2-announcement-sheet]");
      if (!openButton || !sheet || !attendanceAnnouncementsAvailable()) {
        setAttendanceAnnouncementMarquee(null);
        return;
      }
      const panel = sheet.querySelector(".attendance-announcement-panel");
      const close = () => {
        sheet.hidden = true;
        openButton.setAttribute("aria-expanded", "false");
        openButton.focus();
      };
      openButton.onclick = () => {
        sheet.hidden = false;
        openButton.setAttribute("aria-expanded", "true");
        panel?.focus();
      };
      qsa("[data-v2-announcement-close]").forEach((button) => { button.onclick = close; });
      sheet.onclick = (event) => { if (event.target === sheet) close(); };
      sheet.onkeydown = (event) => { if (event.key === "Escape") close(); };
      void loadAttendanceAnnouncements();
      const pollId = window.setInterval(() => { void loadAttendanceAnnouncements(); }, 30_000);
      lifecycle.registerMediaCleanup?.(() => window.clearInterval(pollId));
    }

    return { initDatePickers, syncDatePickerForm, displayToIsoDate, initAttendanceAnnouncements };
  };

  markModule();
  window.addEventListener("employeev2:after-init", markModule);
})();
