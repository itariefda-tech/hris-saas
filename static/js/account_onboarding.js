(() => {
  "use strict";

  const root = document.querySelector("[data-account-onboarding]");
  if (!root) return;

  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const frame = root.querySelector("[data-camera-frame]");
  const video = root.querySelector("[data-camera-video]");
  const canvas = root.querySelector("[data-camera-canvas]");
  const startButton = root.querySelector("[data-camera-start]");
  const captureButton = root.querySelector("[data-camera-capture]");
  const photoInput = root.querySelector("[data-photo-input]");
  const photoStatus = root.querySelector("[data-photo-status]");
  const passwordStatus = root.querySelector("[data-password-status]");
  const passwordStep = root.querySelector("[data-password-step]");
  const passwordForm = root.querySelector("[data-password-form]");
  const passwordSubmit = root.querySelector("[data-password-submit]");
  const alertBox = root.querySelector("[data-onboarding-alert]");
  let stream = null;
  let photoComplete = root.dataset.photoComplete === "1";

  function showAlert(message, success = false) {
    if (!alertBox) return;
    alertBox.textContent = message || "";
    alertBox.classList.toggle("is-visible", Boolean(message));
    alertBox.classList.toggle("is-success", Boolean(message) && success);
    alertBox.classList.toggle("is-error", Boolean(message) && !success);
  }

  function setBusy(button, busy, busyLabel) {
    if (!button) return;
    if (busy) {
      button.dataset.originalLabel = button.textContent;
      button.textContent = busyLabel;
    } else if (button.dataset.originalLabel) {
      button.textContent = button.dataset.originalLabel;
      delete button.dataset.originalLabel;
    }
    button.disabled = busy;
  }

  function setCameraToggleState({ busy = false, live = false } = {}) {
    if (!startButton) return;
    const label = busy ? "Meminta izin kamera" : live ? "Matikan kamera" : "Aktifkan kamera";
    startButton.textContent = busy ? "…" : live ? "×" : "📷";
    startButton.setAttribute("aria-label", label);
    startButton.setAttribute("title", label);
    startButton.disabled = busy;
  }

  function moveToPasswordStep() {
    passwordStep?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function stopCamera() {
    if (stream) stream.getTracks().forEach((track) => track.stop());
    stream = null;
    if (video) video.srcObject = null;
    frame?.classList.remove("is-live");
    if (captureButton) captureButton.disabled = true;
    setCameraToggleState();
  }

  async function parseResponse(response) {
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.ok === false) {
      throw new Error(payload.message || "Permintaan tidak dapat diproses.");
    }
    return payload;
  }

  async function uploadPhoto(file, source) {
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      showAlert("Foto harus berformat JPEG, PNG, atau WebP.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      showAlert("Ukuran foto maksimal 10MB.");
      return;
    }
    const activeButton = source === "camera" ? captureButton : null;
    setBusy(activeButton, true, "Menyimpan…");
    if (photoInput) photoInput.disabled = true;
    showAlert("");
    try {
      const body = new FormData();
      body.append("csrf_token", csrfToken);
      body.append("capture_source", source);
      body.append("photo", file, file.name || `selfie-${Date.now()}.jpg`);
      const payload = await parseResponse(await fetch(root.dataset.photoUrl, {
        method: "POST",
        body,
        headers: { Accept: "application/json" },
      }));
      photoComplete = true;
      root.dataset.photoComplete = "1";
      if (photoStatus) {
        photoStatus.textContent = "Sudah tersimpan";
        photoStatus.classList.add("is-complete");
      }
      if (passwordStatus) passwordStatus.textContent = "Siap dilanjutkan";
      if (passwordSubmit) passwordSubmit.disabled = false;
      showAlert(payload.message || "Foto referensi tersimpan.", true);
      stopCamera();
      moveToPasswordStep();
    } catch (error) {
      showAlert(error instanceof Error ? error.message : "Foto tidak dapat disimpan.");
    } finally {
      if (photoInput) {
        photoInput.disabled = false;
        photoInput.value = "";
      }
      if (source === "camera") {
        setBusy(activeButton, false, "");
        if (!stream && captureButton) captureButton.disabled = true;
      }
    }
  }

  startButton?.addEventListener("click", async () => {
    if (stream) {
      stopCamera();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      showAlert("Kamera tidak tersedia di browser ini. Gunakan tombol Unggah foto.");
      return;
    }
    setCameraToggleState({ busy: true });
    showAlert("");
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 960 } },
        audio: false,
      });
      video.srcObject = stream;
      await video.play();
      frame?.classList.add("is-live");
      setCameraToggleState({ live: true });
      if (captureButton) captureButton.disabled = false;
    } catch (_error) {
      stopCamera();
      showAlert("Izin kamera tidak tersedia. Anda tetap dapat mengunggah foto.");
    }
  });

  captureButton?.addEventListener("click", () => {
    if (!stream || !video?.videoWidth || !canvas) {
      showAlert("Kamera belum siap. Coba aktifkan kembali atau unggah foto.");
      return;
    }
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    context.translate(canvas.width, 0);
    context.scale(-1, 1);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) {
        showAlert("Selfie tidak dapat diproses. Silakan coba lagi.");
        return;
      }
      uploadPhoto(new File([blob], `selfie-${Date.now()}.jpg`, { type: "image/jpeg" }), "camera");
    }, "image/jpeg", 0.9);
  });

  photoInput?.addEventListener("change", () => {
    const file = photoInput.files?.[0];
    if (file) uploadPhoto(file, "upload");
  });

  passwordForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!photoComplete) {
      showAlert("Simpan foto referensi terlebih dahulu.");
      return;
    }
    const formData = new FormData(passwordForm);
    const currentPassword = String(formData.get("current_password") || "");
    const newPassword = String(formData.get("new_password") || "");
    const newPassword2 = String(formData.get("new_password2") || "");
    if (newPassword.length < 8) {
      showAlert("Password baru minimal 8 karakter.");
      return;
    }
    if (newPassword !== newPassword2) {
      showAlert("Password baru tidak sama.");
      return;
    }
    setBusy(passwordSubmit, true, "Mengaktifkan akun…");
    showAlert("");
    try {
      const payload = await parseResponse(await fetch(root.dataset.passwordUrl, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          new_password2: newPassword2,
        }),
      }));
      passwordForm.reset();
      if (passwordStatus) {
        passwordStatus.textContent = "Aktivasi selesai";
        passwordStatus.classList.add("is-complete");
      }
      showAlert(payload.message || "Aktivasi selesai.", true);
      window.location.assign(payload.next_url || "/dashboard/employee");
    } catch (error) {
      showAlert(error instanceof Error ? error.message : "Password tidak dapat diperbarui.");
      setBusy(passwordSubmit, false, "");
    }
  });

  window.addEventListener("pagehide", stopCamera);
})();
