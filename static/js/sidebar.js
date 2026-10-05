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
})();
