/* ==========================================================================
   DSBEV1 Mobile Communication Controller
   ========================================================================== */
(function () {
  "use strict";

  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
  const unreadBadge = document.getElementById("employeeChatUnreadBadge");
  const roomTabs = Array.from(document.querySelectorAll("#employeeChatRoomTabs [data-room-filter]"));
  const roleDropdown = document.getElementById("employeeChatRoleDropdown");
  const roleSelect = document.getElementById("employeeChatRoleSelect");
  const roomList = document.getElementById("employeeChatRoomList");
  const roomTitle = document.getElementById("employeeChatRoomTitle");
  const threadBadge = document.getElementById("employeeThreadBadge");
  const threadList = document.getElementById("employeeThreadList");
  const threadCreateForm = document.getElementById("employeeThreadCreateForm");
  const threadTitleInput = document.getElementById("employeeThreadTitleInput");
  const threadCreateButton = document.getElementById("employeeThreadCreateButton");
  const messageList = document.getElementById("employeeChatMessageList");
  const sendForm = document.getElementById("employeeChatSendForm");
  const messageInput = document.getElementById("employeeChatMessageInput");
  const sendButton = document.getElementById("employeeChatSendButton");
  const chatToast = document.getElementById("employeeChatToast");
  const announcementBadge = document.getElementById("employeeAnnouncementBadge");
  const announcementList = document.getElementById("employeeAnnouncementList");
  const incidentList = document.getElementById("employeeIncidentList");
  const incidentForm = document.getElementById("employeeIncidentForm");
  const incidentSubmit = document.getElementById("employeeIncidentSubmit");
  const incidentStatus = document.getElementById("employeeIncidentStatus");

  let rooms = [];
  let selectedRoomId = 0;
  let selectedRoomFilter = "site";
  let selectedRoleName = "";
  let threads = [];
  let selectedThreadId = 0;
  let pollingStarted = false;
  let lastBootstrapSignature = "";
  let lastUnreadChatCount = 0;
  let lastUnreadAnnouncementCount = 0;

  function syncCommTabBadge() {
    const chatCount = canChat() ? lastUnreadChatCount : 0;
    const annCount = canAnnouncements() ? lastUnreadAnnouncementCount : 0;
    window.DSBEV1Core?.setTabBadge?.("comm", chatCount + annCount);
    window.DSBEV1Core?.setCommNotifications?.(chatCount, annCount);
  }

  const caps = () =>
    window.__employeeLegacyCapabilities && typeof window.__employeeLegacyCapabilities === "object"
      ? window.__employeeLegacyCapabilities
      : {};
  const canChat = () => Boolean(caps().chat);
  const canAnnouncements = () => Boolean(caps().announcement);
  const canIncidents = () => Boolean(caps().incident);

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function showChatToast(tone, text) {
    if (!chatToast) return;
    chatToast.textContent = text;
    chatToast.classList.remove("ok", "error", "info", "show");
    chatToast.classList.add(tone === "error" ? "error" : tone === "info" ? "info" : "ok", "show");
  }

  async function requestJson(url, options = {}) {
    const response = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers: {
        ...(options.headers || {}),
        ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
      },
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload?.ok === false) {
      throw new Error(payload?.message || "Permintaan komunikasi gagal.");
    }
    return payload;
  }

  async function requestForm(url, formData) {
    if (csrfToken && !formData.has("csrf_token")) formData.append("csrf_token", csrfToken);
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: csrfToken ? { "X-CSRF-Token": csrfToken } : {},
      body: formData,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload?.ok === false) {
      throw new Error(payload?.message || "Pengiriman laporan gagal.");
    }
    return payload;
  }

  function filteredRooms() {
    if (selectedRoomFilter === "role") {
      return rooms.filter((room) => {
        if ((room.room_type || "") !== "role") return false;
        if (!selectedRoleName) return true;
        return String(room.target_role || "").toLowerCase() === selectedRoleName;
      });
    }
    return rooms.filter((room) => (room.room_type || "") === selectedRoomFilter);
  }

  function applyRoomTabs() {
    roomTabs.forEach((tab) => {
      const active = tab.dataset.roomFilter === selectedRoomFilter;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-pressed", active ? "true" : "false");
    });
    if (roleDropdown) roleDropdown.classList.toggle("is-hidden", selectedRoomFilter !== "role");
  }

  function capabilitySignature() {
    return ["chat", "announcement", "incident"]
      .map((name) => (caps()[name] ? "1" : "0"))
      .join("");
  }

  function renderRooms(items) {
    if (!roomList) return;
    if (!items.length) {
      roomList.innerHTML = `<div class="muted">${
        selectedRoomFilter === "role" && selectedRoleName
          ? "Belum ada room untuk role ini."
          : "Belum ada room operasional pada kategori ini."
      }</div>`;
      if (roomTitle) roomTitle.textContent = "Pilih Room";
      if (threadList) threadList.innerHTML = "";
      if (messageList) messageList.innerHTML = "";
      return;
    }
    roomList.innerHTML = items
      .map(
        (room) => `
          <button class="employee-comm-room-item ${Number(room.id) === Number(selectedRoomId) ? "active" : ""}" type="button" data-room-id="${Number(room.id)}">
            <strong>${escapeHtml(room.title || room.room_type || "Room")}</strong>
            <span class="muted">${escapeHtml(room.last_message || room.site_name || "Belum ada pesan")}</span>
          </button>
        `
      )
      .join("");
    roomList.querySelectorAll("[data-room-id]").forEach((button) => {
      button.addEventListener("click", async () => {
        selectedRoomId = Number(button.dataset.roomId || 0);
        selectedThreadId = 0;
        renderRooms(filteredRooms());
        await loadThreads(selectedRoomId);
        await loadMessages(selectedRoomId);
      });
    });
  }

  function renderThreads(items) {
    threads = items;
    if (threadBadge) threadBadge.textContent = `${items.length} topic`;
    if (!threadList) return;
    if (!items.length) {
      threadList.innerHTML = '<div class="muted">Belum ada thread. Buat topik baru atau kirim langsung.</div>';
      return;
    }
    threadList.innerHTML = items
      .map(
        (thread) => `
          <button class="employee-thread-item ${Number(thread.id) === Number(selectedThreadId) ? "active" : ""}" type="button" data-thread-id="${Number(thread.id)}">
            <strong>${escapeHtml(thread.title)}</strong>
            <span class="muted">${Number(thread.message_count || 0)} pesan</span>
          </button>
        `
      )
      .join("");
    threadList.querySelectorAll("[data-thread-id]").forEach((button) => {
      button.addEventListener("click", async () => {
        selectedThreadId = Number(button.dataset.threadId || 0);
        renderThreads(threads);
        await loadMessages(selectedRoomId, { refreshRooms: false });
      });
    });
  }

  function renderMessages(payload) {
    if (roomTitle) {
      roomTitle.textContent = payload?.room?.title || "Pilih Room";
    }
    const messages = Array.isArray(payload?.messages) ? payload.messages : [];
    if (!messageList) return;
    if (!messages.length) {
      messageList.innerHTML = '<div class="muted">Belum ada pesan di thread ini.</div>';
      return;
    }
    messageList.innerHTML = messages
      .map((item) => {
        const canDelete = Boolean(item.can_delete);
        return `
          <article class="employee-chat-message-item ${item.is_own ? "own" : ""}">
            <div class="story-row">
              <strong>${escapeHtml(item.sender_name || item.sender_email || "Pengguna")}</strong>
              <span class="muted">${escapeHtml(item.created_at || "")}</span>
            </div>
            <div>${escapeHtml(item.message || "")}</div>
            ${
              canDelete
                ? `<div><button class="btn secondary" type="button" data-delete-message="${Number(item.id)}">Hapus</button></div>`
                : ""
            }
          </article>
        `;
      })
      .join("");
    messageList.querySelectorAll("[data-delete-message]").forEach((button) => {
      button.addEventListener("click", async () => {
        const messageId = Number(button.dataset.deleteMessage || 0);
        if (!messageId) return;
        button.disabled = true;
        try {
          await requestJson("/api/chat/message/delete", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message_id: messageId }),
          });
          await loadMessages(selectedRoomId);
        } catch (err) {
          showChatToast("error", err.message);
        } finally {
          button.disabled = false;
        }
      });
    });
  }

  function renderAnnouncements(items) {
    const unreadCount = items.filter((item) => !item.is_read).length;
    lastUnreadAnnouncementCount = unreadCount;
    syncCommTabBadge();
    if (announcementBadge) announcementBadge.textContent = `${unreadCount} unread`;
    if (!announcementList) return;
    if (!items.length) {
      announcementList.innerHTML = '<div class="muted">Belum ada pengumuman aktif.</div>';
      return;
    }
    announcementList.innerHTML = items
      .map(
        (item) => `
          <article class="employee-comm-feed-item">
            <div class="story-row">
              <strong>${escapeHtml(item.title)}</strong>
              <span class="badge ${item.is_read ? "" : "primary"}">${item.is_read ? "Dibaca" : "Baru"}</span>
            </div>
            <p class="muted">${escapeHtml(item.content)}</p>
            ${
              item.is_read
                ? ""
                : `<div><button class="btn secondary" type="button" data-read-announcement="${Number(item.id)}">Tandai dibaca</button></div>`
            }
          </article>
        `
      )
      .join("");
    announcementList.querySelectorAll("[data-read-announcement]").forEach((button) => {
      button.addEventListener("click", async () => {
        const id = Number(button.dataset.readAnnouncement || 0);
        if (!id) return;
        button.disabled = true;
        try {
          await requestJson("/api/announcement/read", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ announcement_id: id }),
          });
          await loadAnnouncements({ silent: true });
        } catch (_err) {
          button.disabled = false;
        }
      });
    });
  }

  function renderIncidents(items) {
    if (!incidentList) return;
    if (!items.length) {
      incidentList.innerHTML = '<div class="muted">Belum ada incident aktif.</div>';
      return;
    }
    incidentList.innerHTML = items
      .map(
        (item) => `
          <article class="employee-comm-feed-item">
            <div class="story-row">
              <strong>${escapeHtml(item.title || "Incident")}</strong>
              <span class="badge warning">${escapeHtml(item.status || "open")}</span>
            </div>
            <p class="muted">${escapeHtml(item.description || "")}</p>
          </article>
        `
      )
      .join("");
  }

  async function loadThreads(roomId) {
    if (!canChat() || !roomId) return;
    try {
      const payload = await requestJson(`/api/chat/room/${roomId}/threads`, { method: "GET" });
      const items = Array.isArray(payload.data) ? payload.data : [];
      if (!items.some((t) => Number(t.id) === Number(selectedThreadId))) {
        selectedThreadId = Number(items[0]?.id || 0);
      }
      renderThreads(items);
    } catch (_err) {
      renderThreads([]);
    }
  }

  async function loadMessages(roomId, options = {}) {
    if (!canChat() || !roomId) return;
    const query = selectedThreadId ? `?thread_id=${encodeURIComponent(selectedThreadId)}` : "";
    try {
      const payload = await requestJson(`/api/chat/room/${roomId}${query}`, { method: "GET" });
      renderMessages(payload.data || payload);
      if (options.refreshRooms !== false) await loadRooms({ silent: true });
    } catch (err) {
      if (messageList) messageList.innerHTML = `<div class="muted">${escapeHtml(err.message)}</div>`;
    }
  }

  async function loadRooms(options = {}) {
    if (!canChat()) return;
    try {
      const payload = await requestJson("/api/chat/list", { method: "GET" });
      rooms = Array.isArray(payload.data) ? payload.data : [];
      const totalUnread = rooms.reduce((acc, r) => acc + Number(r.unread_count || 0), 0);
      lastUnreadChatCount = totalUnread;
      syncCommTabBadge();
      if (unreadBadge) unreadBadge.textContent = `${totalUnread} unread`;
      const visibleRooms = filteredRooms();
      if (!visibleRooms.some((r) => Number(r.id) === Number(selectedRoomId))) {
        selectedRoomId = Number(visibleRooms[0]?.id || 0);
      }
      renderRooms(visibleRooms);
      if (selectedRoomId && options.refreshSelection) {
        await loadThreads(selectedRoomId);
        await loadMessages(selectedRoomId, { refreshRooms: false });
      }
    } catch (err) {
      if (!options.silent && roomList) {
        roomList.innerHTML = `<div class="muted">${escapeHtml(err.message)}</div>`;
      }
    }
  }

  async function loadAnnouncements(options = {}) {
    if (!canAnnouncements()) return;
    try {
      const payload = await requestJson("/api/announcement/list", { method: "GET" });
      renderAnnouncements(Array.isArray(payload.data) ? payload.data : []);
    } catch (err) {
      if (!options.silent && announcementList) {
        announcementList.innerHTML = `<div class="muted">${escapeHtml(err.message)}</div>`;
      }
    }
  }

  async function loadIncidents() {
    if (!canIncidents()) return;
    try {
      const payload = await requestJson("/api/incident/list", { method: "GET" });
      renderIncidents(Array.isArray(payload.data) ? payload.data : []);
    } catch (err) {
      if (incidentList) incidentList.innerHTML = `<div class="muted">${escapeHtml(err.message)}</div>`;
    }
  }

  roomTabs.forEach((tab) => {
    tab.addEventListener("click", async () => {
      if (!canChat()) return;
      selectedRoomFilter = tab.dataset.roomFilter || "site";
      applyRoomTabs();
      const visibleRooms = filteredRooms();
      if (!visibleRooms.some((room) => Number(room.id) === Number(selectedRoomId))) {
        selectedRoomId = Number(visibleRooms[0]?.id || 0);
      }
      renderRooms(visibleRooms);
      if (selectedRoomId) {
        selectedThreadId = 0;
        await loadThreads(selectedRoomId);
        await loadMessages(selectedRoomId, { refreshRooms: false });
      } else if (messageList) {
        messageList.innerHTML = '<div class="muted">Belum ada room pada kategori ini.</div>';
      }
    });
  });

  roleSelect?.addEventListener("change", async () => {
    if (!canChat()) return;
    selectedRoleName = String(roleSelect.value || "").toLowerCase();
    selectedRoomFilter = "role";
    applyRoomTabs();
    const visibleRooms = filteredRooms();
    if (!visibleRooms.some((room) => Number(room.id) === Number(selectedRoomId))) {
      selectedRoomId = Number(visibleRooms[0]?.id || 0);
    }
    renderRooms(visibleRooms);
    if (selectedRoomId) {
      selectedThreadId = 0;
      await loadThreads(selectedRoomId);
      await loadMessages(selectedRoomId, { refreshRooms: false });
    } else if (messageList) {
      messageList.innerHTML = '<div class="muted">Belum ada room untuk role ini.</div>';
    }
  });

  threadCreateForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!canChat() || !selectedRoomId) return;
    const title = (threadTitleInput?.value || "").trim();
    if (!title) return;
    if (threadCreateButton) threadCreateButton.disabled = true;
    try {
      const payload = await requestJson("/api/chat/thread/create", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ room_id: selectedRoomId, title }),
      });
      if (threadTitleInput) threadTitleInput.value = "";
      selectedThreadId = Number(payload?.data?.id || selectedThreadId);
      await loadThreads(selectedRoomId);
      await loadMessages(selectedRoomId, { refreshRooms: false });
      showChatToast("ok", "Thread berhasil dibuat.");
    } catch (err) {
      showChatToast("error", err.message);
    } finally {
      if (threadCreateButton) threadCreateButton.disabled = false;
    }
  });

  sendForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!canChat() || !selectedRoomId) return;
    const message = (messageInput?.value || "").trim();
    if (!message) return;
    if (sendButton) sendButton.disabled = true;
    try {
      await requestJson("/api/chat/send", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          room_id: selectedRoomId,
          thread_id: selectedThreadId || null,
          message,
        }),
      });
      if (messageInput) messageInput.value = "";
      await loadMessages(selectedRoomId);
    } catch (err) {
      showChatToast("error", err.message);
    } finally {
      if (sendButton) sendButton.disabled = false;
    }
  });

  incidentForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!canIncidents()) return;
    const formData = new FormData(incidentForm);
    if (incidentSubmit) incidentSubmit.disabled = true;
    try {
      await requestForm("/api/incident/create", formData);
      incidentForm.reset();
      if (incidentStatus) incidentStatus.textContent = "Incident berhasil dilaporkan.";
      await loadIncidents();
      if (canChat()) await loadRooms({ refreshSelection: false, silent: true });
    } catch (err) {
      if (incidentStatus) incidentStatus.textContent = err.message;
    } finally {
      if (incidentSubmit) incidentSubmit.disabled = false;
    }
  });

  function bootstrapComm() {
    applyRoomTabs();
    const signature = capabilitySignature();
    if (signature === lastBootstrapSignature) return;
    lastBootstrapSignature = signature;
    if (!canChat()) lastUnreadChatCount = 0;
    if (!canAnnouncements()) lastUnreadAnnouncementCount = 0;
    syncCommTabBadge();
    if (canChat()) loadRooms({ refreshSelection: true });
    if (canAnnouncements()) loadAnnouncements({ silent: true });
    if (canIncidents()) loadIncidents();
    if (!pollingStarted && (canChat() || canAnnouncements() || canIncidents())) {
      pollingStarted = true;
      window.setInterval(() => {
        if (document.hidden) return;
        if (canChat()) loadRooms({ silent: true });
        if (canAnnouncements()) loadAnnouncements({ silent: true });
        if (canIncidents()) loadIncidents();
      }, 30000);
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrapComm);
  window.addEventListener("dsbev1:capabilities-updated", bootstrapComm);
})();
