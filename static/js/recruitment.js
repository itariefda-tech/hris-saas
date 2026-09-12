(function () {
  "use strict";
  const form = document.getElementById("recruitmentForm");
  if (!form) return;
  const steps = Array.from(form.querySelectorAll("[data-step]"));
  const tabs = Array.from(document.querySelectorAll("[data-step-go]"));
  const previous = form.querySelector("[data-prev]");
  const next = form.querySelector("[data-next]");
  const submit = form.querySelector("[data-submit]");
  const count = form.querySelector("[data-step-count]");
  const progress = document.querySelector("[data-progress-bar]");
  const alert = document.querySelector("[data-form-alert]");
  let active = 0;

  function showAlert(message) {
    alert.textContent = message || "";
    alert.hidden = !message;
    if (message) alert.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function showStep(index, shouldScroll = true) {
    active = Math.max(0, Math.min(steps.length - 1, index));
    steps.forEach((step, i) => {
      const selected = i === active;
      step.hidden = !selected;
      step.classList.toggle("is-active", selected);
    });
    tabs.forEach((tab, i) => {
      tab.classList.toggle("is-active", i === active);
      tab.classList.toggle("is-complete", i < active);
      tab.setAttribute("aria-current", i === active ? "step" : "false");
    });
    previous.hidden = active === 0;
    next.hidden = active === steps.length - 1;
    submit.hidden = active !== steps.length - 1;
    count.textContent = `Bagian ${active + 1} dari ${steps.length}`;
    progress.style.width = `${((active + 1) / steps.length) * 100}%`;
    showAlert("");
    if (shouldScroll) document.querySelector(".form-shell").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function validateStep(index) {
    const controls = Array.from(steps[index].querySelectorAll("input,select,textarea"));
    const invalid = controls.find((control) => !control.checkValidity());
    if (invalid) {
      invalid.reportValidity();
      invalid.focus({ preventScroll: true });
      invalid.scrollIntoView({ behavior: "smooth", block: "center" });
      showAlert("Lengkapi field wajib atau perbaiki format data pada bagian ini.");
      return false;
    }
    return true;
  }

  next.addEventListener("click", () => {
    if (validateStep(active)) showStep(active + 1);
  });
  previous.addEventListener("click", () => showStep(active - 1));
  tabs.forEach((tab, index) => tab.addEventListener("click", () => {
    if (index <= active || validateStep(active)) showStep(index);
  }));

  form.querySelectorAll('input[type="file"]').forEach((input) => {
    input.addEventListener("change", () => {
      const label = input.closest(".upload-card").querySelector("[data-file-name]");
      const file = input.files && input.files[0];
      label.textContent = file ? file.name : "Pilih file";
      if (file && file.size > 5 * 1024 * 1024) {
        input.setCustomValidity("Ukuran file maksimal 5 MB.");
        input.reportValidity();
      } else {
        input.setCustomValidity("");
      }
    });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!validateStep(active) || !form.checkValidity()) {
      const invalidStep = steps.findIndex((step) => step.querySelector(":invalid"));
      if (invalidStep >= 0) showStep(invalidStep);
      form.reportValidity();
      return;
    }
    submit.disabled = true;
    submit.textContent = "Mengirim…";
    showAlert("");
    try {
      const response = await fetch(form.action, { method: "POST", body: new FormData(form), credentials: "same-origin" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok || !payload.ok) {
        const field = payload.details && payload.details.field;
        const control = field ? form.elements.namedItem(field) : null;
        if (control && control.closest("[data-step]")) {
          showStep(Number(control.closest("[data-step]").dataset.step));
          control.focus();
        }
        throw new Error(payload.message || "Lamaran belum dapat dikirim.");
      }
      form.hidden = true;
      document.querySelector(".step-tabs").hidden = true;
      document.querySelector(".progress-track").hidden = true;
      document.querySelector(".form-intro").hidden = true;
      const success = document.querySelector("[data-success-state]");
      success.querySelector("[data-application-number]").textContent = payload.data.application_number;
      success.hidden = false;
      success.focus();
    } catch (error) {
      showAlert(error.message || "Lamaran belum dapat dikirim. Periksa koneksi lalu coba kembali.");
      submit.disabled = false;
      submit.textContent = "Kirim Lamaran";
    }
  });

  showStep(0, false);
})();
