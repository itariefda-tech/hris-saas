(() => {
  const shell = document.querySelector(".shell");
  const toggleBtn = document.getElementById("btnToggleSidebar");
  if (!shell || !toggleBtn || toggleBtn.dataset.sidebarReady) return;
  toggleBtn.dataset.sidebarReady = "1";
  const STORAGE_KEY = "gmi_sidebar_collapsed";

  function setCollapsed(collapsed) {
    shell.classList.toggle("sidebar-collapsed", collapsed);
    toggleBtn.setAttribute("aria-expanded", String(!collapsed));
  }

  let collapsed = false;
  if (shell.dataset.autoCollapse === "true") {
    collapsed = true;
  } else {
    try {
      collapsed = localStorage.getItem(STORAGE_KEY) === "1";
    } catch (err) {
      // The sidebar remains usable when storage is unavailable.
    }
  }
  setCollapsed(collapsed);

  document.querySelectorAll('[data-nav-disclosure]').forEach(parent => {
    const children = document.getElementById(parent.getAttribute('aria-controls'));
    if (!children) return;
    parent.addEventListener('click', event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
      const expanded = parent.getAttribute('aria-expanded') === 'true';
      children.hidden = expanded;
      parent.setAttribute('aria-expanded', String(!expanded));
      // Opening navigates to the default page; closing keeps the current page.
      if (expanded || parent.closest('.nav-disclosure').classList.contains('active')) {
        event.preventDefault();
      }
    });
  });

  toggleBtn.addEventListener("click", () => {
    const next = !shell.classList.contains("sidebar-collapsed");
    setCollapsed(next);
    try {
      localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
    } catch (err) {
      // Ignore storage failures.
    }
  });

  // --- Sidebar Style Mode (Modern vs Classic) ---
  const STYLE_STORAGE_KEY = "gmi_sidebar_style";
  const modeSwitch = document.getElementById("btnToggleSidebarMode");
  const modeStatusText = document.getElementById("sidebarModeStatusText");
  const modeCard = document.getElementById("sidebarModeCard");

  function setSidebarStyle(style, persist = true) {
    const isModern = style !== "classic";
    const canonicalStyle = isModern ? "modern" : "classic";
    document.documentElement.setAttribute("data-sidebar-style", canonicalStyle);
    if (modeSwitch) {
      modeSwitch.setAttribute("aria-checked", String(isModern));
      modeSwitch.setAttribute(
        "title",
        isModern ? "Beralih ke Mode Lama (Klasik)" : "Beralih ke Mode Baru (Modern)"
      );
    }
    if (modeStatusText) {
      modeStatusText.textContent = isModern ? "Mode Baru" : "Mode Lama";
    }
    if (modeCard) {
      modeCard.setAttribute(
        "title",
        isModern ? "Gaya Sidebar: Mode Baru (Klik untuk beralih ke Mode Lama)" : "Gaya Sidebar: Mode Lama (Klik untuk beralih ke Mode Baru)"
      );
    }
    if (persist) {
      try {
        localStorage.setItem(STYLE_STORAGE_KEY, canonicalStyle);
      } catch (err) {
        // Storage unavailable fallback
      }
    }
  }

  let currentStyle = "modern";
  try {
    const saved = localStorage.getItem(STYLE_STORAGE_KEY);
    if (saved) {
      currentStyle = saved;
    } else {
      const docAttr = document.documentElement.getAttribute("data-sidebar-style");
      if (docAttr) currentStyle = docAttr;
    }
  } catch (err) {}
  setSidebarStyle(currentStyle, false);

  if (modeSwitch) {
    modeSwitch.addEventListener("click", (e) => {
      e.stopPropagation();
      const current = document.documentElement.getAttribute("data-sidebar-style") || "modern";
      const next = current === "modern" ? "classic" : "modern";
      setSidebarStyle(next, true);
    });
  }

  if (modeCard) {
    modeCard.addEventListener("click", (e) => {
      if (modeSwitch && (e.target === modeSwitch || modeSwitch.contains(e.target))) return;
      const current = document.documentElement.getAttribute("data-sidebar-style") || "modern";
      const next = current === "modern" ? "classic" : "modern";
      setSidebarStyle(next, true);
    });
  }
})();
