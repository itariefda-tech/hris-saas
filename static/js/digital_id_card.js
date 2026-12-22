/* Official Digital ID Card Interactive Flip & Print Controller */
(() => {
  const initCard = (root) => {
    if (!root || root.dataset.dicInitialized === "1") return;
    root.dataset.dicInitialized = "1";

    const stage = root.querySelector("[data-dic-stage]");
    const sideButtons = [...root.querySelectorAll("[data-dic-side]")];
    const flipButtons = [...root.querySelectorAll("[data-dic-flip]")];
    const printButtons = [...root.querySelectorAll("[data-dic-print]")];

    const setFlipped = (flipped) => {
      root.classList.toggle("is-flipped", flipped);
      root.dataset.dicFlipped = flipped ? "1" : "0";
      if (stage) stage.setAttribute("aria-pressed", flipped ? "true" : "false");
      sideButtons.forEach((btn) => {
        const active = (btn.dataset.dicSide === "back") === flipped;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-pressed", active ? "true" : "false");
      });
    };

    stage?.addEventListener("click", () => setFlipped(!root.classList.contains("is-flipped")));
    stage?.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        setFlipped(!root.classList.contains("is-flipped"));
      }
    });

    sideButtons.forEach((btn) => {
      btn.addEventListener("click", () => setFlipped(btn.dataset.dicSide === "back"));
    });

    flipButtons.forEach((btn) => {
      btn.addEventListener("click", () => setFlipped(!root.classList.contains("is-flipped")));
    });

    printButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        document.body.classList.add("dic-printing");
        root.classList.add("is-print-target");
        const cleanup = () => {
          document.body.classList.remove("dic-printing");
          root.classList.remove("is-print-target");
          window.removeEventListener("afterprint", cleanup);
        };
        window.addEventListener("afterprint", cleanup);
        window.print();
        setTimeout(cleanup, 1200);
      });
    });

    // Live sync with DSBEV1 profile avatar if employee updates their photo
    const profileAvatar = document.getElementById("profilePhoto");
    const cardImg = root.querySelector("[data-dic-photo-img]");
    if (profileAvatar && cardImg && typeof MutationObserver !== "undefined") {
      const syncPhoto = () => {
        const nextSrc = profileAvatar.getAttribute("src") || "";
        if (nextSrc && !nextSrc.includes("gmi_logo.gif")) {
          cardImg.src = nextSrc;
          cardImg.hidden = false;
          const ph = root.querySelector("[data-dic-photo-placeholder]");
          if (ph) ph.hidden = true;
        }
      };
      new MutationObserver(syncPhoto).observe(profileAvatar, {
        attributes: true,
        attributeFilter: ["src"],
      });
    }
  };

  // Collapsible wrapper support (DSBEV1 top Profile card)
  document.querySelectorAll("[data-dsbev1-id-card-toggle]").forEach((btn) => {
    if (btn.dataset.dicToggleInit === "1") return;
    btn.dataset.dicToggleInit = "1";
    const card = btn.closest("[data-dsbev1-id-card]");
    btn.addEventListener("click", () => {
      if (!card) return;
      const collapsed = card.classList.toggle("is-collapsed");
      btn.setAttribute("aria-expanded", collapsed ? "false" : "true");
    });
  });

  document.querySelectorAll("[data-digital-id-card]").forEach(initCard);
})();
