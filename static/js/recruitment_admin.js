(function () {
  "use strict";
  const root = document.querySelector("[data-recruitment-admin]");
  const dialog = document.querySelector("[data-recruitment-detail]");
  if (!root || !dialog) return;
  const body = dialog.querySelector("[data-detail-body]");
  const title = dialog.querySelector("[data-detail-title]");
  const feedback = root.querySelector("[data-recruitment-feedback]");
  const detailTemplate = dialog.dataset.detailUrlTemplate;
  const acceptTemplate = dialog.dataset.acceptUrlTemplate;

  const esc = (value) => String(value == null || value === "" ? "-" : value).replace(/[&<>'"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[c]));
  const url = (template, id) => template.replace("__ID__", encodeURIComponent(id));
  function setFeedback(message, error) {
    feedback.textContent = message || "";
    feedback.hidden = !message;
    feedback.classList.toggle("is-error", Boolean(error));
  }
  async function api(path, options) {
    const response = await fetch(path, {credentials:"same-origin", ...options});
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || !payload.ok) throw new Error(payload.message || "Permintaan gagal.");
    return payload.data;
  }
  function detailCard(label, value) { return `<article><span>${esc(label)}</span><strong>${esc(value)}</strong></article>`; }
  async function openDetail(id) {
    title.textContent = "Detail Pelamar";
    body.innerHTML = '<div class="recruitment-loading">Memuat data pelamar…</div>';
    dialog.showModal();
    try {
      const item = await api(url(detailTemplate, id));
      const p = item.payload || {};
      title.textContent = item.full_name;
      const documents = (item.documents || []).map((doc) => `<a href="${esc(doc.download_url)}">${esc(doc.document_type.replaceAll("_", " "))} · ${esc(doc.original_filename)}</a>`).join("") || "<span>Belum ada dokumen</span>";
      body.innerHTML = `<div class="detail-grid">
        ${detailCard("Nomor lamaran", item.application_number)}${detailCard("Status", item.status)}${detailCard("Lokasi pilihan", item.preferred_location)}
        ${detailCard("Email", item.email)}${detailCard("Telepon", item.phone)}${detailCard("Tanggal lahir", item.birth_date)}
        ${detailCard("Pendidikan", item.last_education)}${detailCard("Sertifikat Security", item.security_certificate_level.replaceAll("_", " "))}${detailCard("Pengalaman Security", item.security_experience_years + " tahun")}
        ${detailCard("Alamat KTP", p.address_id)}${detailCard("Kota", p.city)}${detailCard("Siap mulai", item.available_start_date)}
        ${detailCard("KTA", p.kta_number)}${detailCard("SKCK", p.skck_number)}${detailCard("SIM", [p.driving_license_a,p.driving_license_b,p.driving_license_c].filter(Boolean).join(", "))}
      </div><section class="detail-section"><h3>Pengalaman terakhir</h3><div class="detail-grid">${detailCard("Perusahaan",p.experience_1_company)}${detailCard("Jabatan",p.experience_1_position)}${detailCard("Tugas",p.experience_1_responsibilities)}</div></section><section class="detail-section"><h3>Dokumen privat</h3><div class="detail-documents">${documents}</div><p class="muted">Hanya pengguna HR berizin yang dapat mengunduh dokumen untuk verifikasi.</p></section>`;
    } catch (error) { body.innerHTML = `<div class="recruitment-loading">${esc(error.message)}</div>`; }
  }
  async function acceptApplicant(toggle) {
    const id = toggle.dataset.applicationId;
    const name = toggle.dataset.name;
    if (!window.confirm(`Terima ${name} dan buat satu Employee berstatus Draft? Aksi ini tidak membuat akun atau Assignment.`)) {
      toggle.checked = false;
      return;
    }
    toggle.disabled = true;
    try {
      const result = await api(url(acceptTemplate, id), {
        method:"POST",
        headers:{"Content-Type":"application/json","X-CSRF-Token":window.__GMI_CSRF_TOKEN || ""},
        body:JSON.stringify({expected_revision:Number(toggle.dataset.revision || 0)})
      });
      setFeedback(`${name} diterima. Employee Draft berhasil dibuat.`, false);
      window.location.href = result.employee_url;
    } catch (error) {
      toggle.checked = false;
      toggle.disabled = false;
      setFeedback(error.message, true);
    }
  }
  root.addEventListener("click", (event) => {
    const button = event.target.closest("[data-view-application]");
    if (button) openDetail(button.dataset.viewApplication);
  });
  root.addEventListener("change", (event) => {
    const toggle = event.target.closest("[data-accept-toggle]");
    if (toggle && toggle.checked) acceptApplicant(toggle);
  });
  dialog.querySelector("[data-close-detail]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });
})();
