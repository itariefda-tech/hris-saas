/* Add Employee only: presentation adapter over the shared multipart form.
   Canonical standard: templates/dashboard/projects/_style.html & employee_detail_executive.css */
(() => {
  const form = document.querySelector('#employee-create-form[data-create-initial-mode]');
  const modeAction = document.querySelector('[data-employee-create-mode-action]');
  const modeButton = modeAction?.querySelector('[data-employee-create-mode]');
  if (!form || !modeButton || form.dataset.wizardInitialized) return;
  form.dataset.wizardInitialized = 'true';
  // Temporary UAT navigation: restore to true after operator acceptance.
  // Final-submit validation below remains mandatory in either mode.
  const requireSequentialValidation = false;

  const steps = [
    {title: 'Identitas & Kontak', groups: ['personal', 'legal-compliance']},
    {title: 'Data Kepegawaian', groups: ['employment', 'payroll-finance']},
    {title: 'Data Pendukung', groups: ['education-experience', 'additional-information']},
    {title: 'Tinjau & Simpan', groups: []},
  ];
  const panels = [...form.querySelectorAll('[data-employee-create-parent-panel]')];
  const actions = form.querySelector('.employee-create-actions');
  const save = actions.querySelector('[type="submit"]');
  const alert = form.querySelector('[data-employee-submit-alert]');
  const originalSaveLabel = save.textContent;
  let current = 0;
  let dirty = false;
  let busy = false;
  const isWizard = () => form.dataset.createMode === 'v2';
  const number = index => String(index + 1).padStart(2, '0');
  const create = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const modeField = create('input');
  modeField.type = 'hidden';
  modeField.name = 'employee_create_mode';
  form.append(modeField);

  /* Metadata mapping for panels to create executive headers with distinct colors */
  const panelMetaMap = {
    'personal-basic': {
      title: 'Basic Information',
      subtitle: 'Data identitas pokok pegawai, NIP resmi, nama lengkap, kontak pribadi, dan alamat domisili',
      accent: 'blue',
      badge: 'Wajib Diisi',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'
    },
    'personal-family': {
      title: 'Family Information',
      subtitle: 'Informasi keluarga inti, nama pasangan, hubungan keluarga, dan jumlah tanggungan',
      accent: 'green',
      badge: 'Keluarga',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>'
    },
    'personal-emergency': {
      title: 'Emergency Contact',
      subtitle: 'Kontak darurat yang dapat segera dihubungi saat situasi darurat operasional',
      accent: 'amber',
      badge: 'Darurat',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>'
    },
    'legal': {
      title: 'Legal & Compliance',
      subtitle: 'Nomor KTP, NPWP, Paspor, BPJS Ketenagakerjaan, BPJS Kesehatan, dan kepatuhan hukum',
      accent: 'purple',
      badge: 'Legalitas',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
    },
    'employment-detail': {
      title: 'Employment Detail',
      subtitle: 'Tanggal bergabung (hire date), status kepegawaian (Active/Probation/Contract), dan tipe kerja',
      accent: 'blue',
      badge: 'Status Kerja',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>'
    },
    'employment-reporting': {
      title: 'Reporting Structure',
      subtitle: 'Atasan langsung (Direct Supervisor), evaluator kinerja, dan alur persetujuan operasional',
      accent: 'purple',
      badge: 'Hirarki',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M18 6a9 9 0 0 1-9 9"/><path d="M6 18V9"/></svg>'
    },
    'employment-work': {
      title: 'Work Information',
      subtitle: 'Penempatan Site/Branch operasional, Departemen organisasi, Jabatan, dan Job Level',
      accent: 'green',
      badge: 'Penempatan',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>'
    },
    'payroll': {
      title: 'Payroll & Finance',
      subtitle: 'Informasi rekening bank transfer gaji, kantor cabang, atas nama rekening, dan status PTKP',
      accent: 'amber',
      badge: 'Payroll',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="1" y="4" width="22" height="16" rx="2" ry="2"/><line x1="1" y1="10" x2="23" y2="10"/></svg>'
    },
    'education': {
      title: 'Education',
      subtitle: 'Riwayat jenjang pendidikan formal terakhir, institusi, jurusan, dan tahun kelulusan',
      accent: 'blue',
      badge: 'Pendidikan',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/></svg>'
    },
    'work-experience': {
      title: 'Work Experience',
      subtitle: 'Riwayat pengalaman kerja profesional terdahulu di perusahaan dan posisi sebelumnya',
      accent: 'green',
      badge: 'Pengalaman',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>'
    },
    'certification': {
      title: 'Certification',
      subtitle: 'Sertifikasi keahlian profesional, nomor sertifikat resmi, penerbit, dan masa berlaku',
      accent: 'amber',
      badge: 'Sertifikasi',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/></svg>'
    },
    'physical': {
      title: 'Physical Information',
      subtitle: 'Tinggi dan berat badan, ukuran seragam kerja, sepatu safety, dan data fisik operasional',
      accent: 'purple',
      badge: 'Data Fisik',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'
    },
    'notes': {
      title: 'Notes',
      subtitle: 'Catatan tambahan administratif HR, memo penempatan, atau catatan orientasi pegawai',
      accent: 'amber',
      badge: 'Catatan',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>'
    },
    'documents': {
      title: 'Documents',
      subtitle: 'Upload file berkas salinan KTP, CV, ijazah, sertifikat, atau dokumen pendukung',
      accent: 'blue',
      badge: 'Berkas Dokumen',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>'
    }
  };

  const resolvePanelKey = panel => {
    const childKey = panel.dataset.employeeCreateChildPanel;
    const parentKey = panel.closest('[data-employee-create-parent-panel]')?.dataset.employeeCreateParentPanel;
    const id = panel.id || '';
    if (childKey === 'basic' || id.includes('personal-basic')) return 'personal-basic';
    if (childKey === 'family' || id.includes('personal-family')) return 'personal-family';
    if (childKey === 'emergency' || id.includes('personal-emergency')) return 'personal-emergency';
    if (parentKey === 'legal-compliance' || childKey === 'legal' || id.includes('legal')) return 'legal';
    if (childKey === 'detail' || id.includes('employment-detail')) return 'employment-detail';
    if (childKey === 'reporting' || id.includes('employment-reporting')) return 'employment-reporting';
    if (childKey === 'work' || id.includes('employment-work')) return 'employment-work';
    if (parentKey === 'payroll-finance' || childKey === 'payroll' || id.includes('payroll')) return 'payroll';
    if (childKey === 'education' || id.includes('education')) return 'education';
    if (childKey === 'work-experience' || id.includes('work-experience')) return 'work-experience';
    if (childKey === 'certification' || id.includes('certification')) return 'certification';
    if (childKey === 'physical' || id.includes('physical') || id.includes('profile')) return 'physical';
    if (childKey === 'notes' || id.includes('notes')) return 'notes';
    if (childKey === 'documents' || id.includes('documents')) return 'documents';
    return null;
  };

  const decoratePanel = panel => {
    if (panel.dataset.panelDecorated) return;
    const key = resolvePanelKey(panel);
    if (!key) return;
    const meta = panelMetaMap[key];
    if (!meta) return;
    panel.dataset.panelDecorated = 'true';
    panel.classList.add('exec-card');

    const existingH4 = panel.querySelector(':scope > h4');
    if (existingH4) {
      existingH4.hidden = true;
      existingH4.style.display = 'none';
    }

    const header = create('header', `employee-wizard-panel-header employee-wizard-panel-header--${meta.accent} exec-card__header`);
    header.innerHTML = `
      <div class="employee-wizard-panel-title-wrap exec-card__title-wrap">
        <div class="employee-wizard-panel-icon employee-wizard-panel-icon--${meta.accent} exec-card__icon exec-card__icon--${meta.accent}">
          ${meta.icon}
        </div>
        <div>
          <h4 class="employee-wizard-panel-title">${meta.title}</h4>
          <p class="employee-wizard-panel-subtitle">${meta.subtitle}</p>
        </div>
      </div>
      <div class="employee-wizard-panel-badges">
        <span class="exec-badge-pill exec-badge-pill--${meta.accent}">${meta.badge}</span>
      </div>
    `;

    const body = create('div', 'employee-wizard-panel-body exec-card__body');
    const childNodes = [...panel.childNodes].filter(node => node !== header && node !== existingH4);
    panel.append(header);
    body.append(...childNodes);
    panel.append(body);
  };

  const decorateAllPanels = () => {
    form.querySelectorAll('.employee-create-child-panel').forEach(decoratePanel);
  };

  const navigation = create('nav', 'employee-wizard-nav');
  navigation.setAttribute('aria-label', 'Tahap pengisian Employee');
  const list = create('ol', 'employee-wizard-steps');
  const buttons = steps.map((step, index) => {
    const li = create('li');
    const button = create('button', 'employee-wizard-step');
    button.type = 'button';
    button.dataset.wizardStep = String(index);
    button.append(create('span', 'employee-wizard-number', number(index)), create('strong', '', step.title), create('small'));
    button.addEventListener('click', () => navigate(index));
    li.append(button);
    list.append(li);
    return button;
  });
  navigation.append(list);
  const revealActiveStep = () => {
    if (!isWizard()) return;
    const activeRect = buttons[current].getBoundingClientRect();
    const navRect = navigation.getBoundingClientRect();
    navigation.scrollLeft += activeRect.left - navRect.left - (navigation.clientWidth - activeRect.width) / 2;
  };
  new ResizeObserver(revealActiveStep).observe(navigation);
  const review = create('section', 'employee-wizard-review');
  review.dataset.wizardReview = '';
  review.setAttribute('aria-label', 'Tinjau isian Employee');
  const back = create('button', 'btn secondary employee-wizard-back', '← Kembali');
  back.type = 'button';
  back.addEventListener('click', () => navigate(current - 1));
  const next = create('button', 'btn employee-wizard-next');
  next.type = 'button';
  next.addEventListener('click', () => navigate(current + 1));
  form.querySelector('.employee-create-binder-toolbar').before(navigation);
  actions.before(review);
  actions.prepend(back);
  actions.append(next);

  const stepOf = control => {
    const key = control.closest('[data-employee-create-parent-panel]')?.dataset.employeeCreateParentPanel;
    return steps.findIndex(step => step.groups.includes(key));
  };
  const controlsFor = index => panels.filter(panel => steps[index].groups.includes(panel.dataset.employeeCreateParentPanel))
    .flatMap(panel => [...panel.querySelectorAll('input, select, textarea')]);
  const labelOf = control => {
    const label = control.labels?.[0]?.cloneNode(true);
    label?.querySelectorAll('.sr-only, .employee-required-mark').forEach(node => node.remove());
    return (label?.textContent || control.name || 'Field').trim();
  };
  const documentValidity = () => {
    for (const row of form.querySelectorAll('[data-employee-document-row]')) {
      const file = row.querySelector('[data-employee-document-file]');
      const metadata = [...row.querySelectorAll('[data-employee-document-field]')].some(control => control.value.trim());
      file?.setCustomValidity(metadata && !file.files.length ? 'Pilih file untuk dokumen ini.' : '');
    }
  };
  const showError = message => {
    alert.textContent = message;
    alert.hidden = false;
    alert.scrollIntoView({block: 'center'});
  };
  const validateThrough = last => {
    documentValidity();
    for (let index = 0; index <= Math.min(last, 2); index += 1) {
      const invalid = controlsFor(index).find(control => control.willValidate && !control.validity.valid);
      if (invalid) {
        showStep(index, false);
        showError(`Lengkapi atau perbaiki: ${labelOf(invalid)}.`);
        invalid.focus();
        invalid.reportValidity();
        return false;
      }
    }
    return true;
  };

  const reviewMeta = [
    {
      title: 'Identitas & Kontak',
      subtitle: 'Ringkasan biodata diri, kependudukan resmi, kontak darurat, dan identitas legal',
      accent: 'blue',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'
    },
    {
      title: 'Data Kepegawaian',
      subtitle: 'Ringkasan status kepegawaian, penempatan operasional, struktur atasan, dan payroll',
      accent: 'green',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="2" y="7" width="20" height="14" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/></svg>'
    },
    {
      title: 'Data Pendukung',
      subtitle: 'Ringkasan riwayat pendidikan, sertifikasi keahlian, data fisik, dan dokumen terlampir',
      accent: 'purple',
      icon: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>'
    }
  ];

  const renderReview = () => {
    review.replaceChildren();
    steps.slice(0, 3).forEach((step, index) => {
      const meta = reviewMeta[index];
      const section = create('section', 'employee-wizard-review-card exec-card');
      const header = create('header', `employee-wizard-panel-header employee-wizard-panel-header--${meta.accent} exec-card__header`);

      const titleWrap = create('div', 'employee-wizard-panel-title-wrap exec-card__title-wrap');
      const iconBox = create('div', `employee-wizard-panel-icon employee-wizard-panel-icon--${meta.accent} exec-card__icon exec-card__icon--${meta.accent}`);
      iconBox.innerHTML = meta.icon;

      const textCol = create('div');
      textCol.append(
        create('h4', 'employee-wizard-panel-title', `${number(index)} · ${step.title}`),
        create('p', 'employee-wizard-panel-subtitle', meta.subtitle)
      );
      titleWrap.append(iconBox, textCol);

      const edit = create('button', 'btn secondary exec-quick-edit-btn', 'Ubah');
      edit.type = 'button';
      edit.setAttribute('aria-label', `Ubah ${step.title}`);
      edit.addEventListener('click', () => navigate(index));

      header.append(titleWrap, edit);

      const body = create('div', 'employee-wizard-panel-body exec-card__body');
      const values = create('dl', 'exec-data-list');
      controlsFor(index).forEach(control => {
        if (control.disabled || ['hidden', 'button', 'submit'].includes(control.type)) return;
        let value = control.value.trim();
        if (control.type === 'file') value = [...control.files].map(file => file.name).join(', ');
        else if (control.type === 'checkbox') value = control.checked ? 'Ya' : 'Tidak';
        else if (control.tagName === 'SELECT') value = value ? control.selectedOptions[0]?.textContent.trim() : '';
        if (!value) return;
        const row = create('div', 'exec-data-item');
        // Employee-entered values and filenames must never become HTML.
        row.append(create('dt', 'exec-data-label', labelOf(control)), create('dd', 'exec-data-value', value));
        values.append(row);
      });
      body.append(values.childElementCount ? values : create('p', 'exec-data-empty', 'Belum ada data tambahan.'));
      section.append(header, body);
      review.append(section);
    });
    review.append(create('p', 'employee-create-note', 'Simpan menjalankan proses Add Employee yang berlaku, termasuk setup akun dan Assignment sesuai pilihan serta kesiapan data.'));
  };

  function showStep(index, focus = true) {
    current = Math.max(0, Math.min(index, 3));
    modeAction.hidden = current !== 0;
    panels.forEach(panel => {
      panel.hidden = !steps[current].groups.includes(panel.dataset.employeeCreateParentPanel);
      panel.classList.toggle('is-active', !panel.hidden);
      panel.querySelectorAll('[data-employee-create-child-panel]').forEach(child => { child.hidden = false; });
    });
    buttons.forEach((button, i) => {
      button.classList.toggle('is-complete', requireSequentialValidation && i < current);
      if (i === current) button.setAttribute('aria-current', 'step');
      else button.removeAttribute('aria-current');
      button.querySelector('small').textContent = i === current ? 'Sedang diisi' : !requireSequentialValidation ? 'Dapat dibuka' : i < current ? 'Selesai' : 'Berikutnya';
    });
    back.hidden = current === 0;
    next.hidden = current === 3;
    next.textContent = current === 2 ? 'Tinjau isian →' : `Lanjut ke ${number(current + 1)} →`;
    save.hidden = current !== 3;
    review.hidden = current !== 3;
    if (current === 3) renderReview();
    window.requestAnimationFrame(revealActiveStep);
    if (focus) {
      buttons[current].focus({preventScroll: true});
      navigation.scrollIntoView({block: 'start'});
    }
  }

  function navigate(index) {
    if (busy || index < 0 || index > 3) return;
    if (requireSequentialValidation && index > current && !validateThrough(index - 1)) return;
    alert.hidden = true;
    showStep(index);
  }

  function setMode(mode, updateUrl = true) {
    if (busy) return;
    const wizard = mode === 'v2';
    form.dataset.createMode = wizard ? 'v2' : 'classic';
    modeField.value = wizard ? 'v2' : 'classic';
    modeField.disabled = !wizard;
    form.noValidate = wizard;
    navigation.hidden = !wizard;
    modeButton.dataset.employeeCreateMode = wizard ? 'classic' : 'v2';
    const modeLabel = wizard ? 'Mode Tab' : 'Mode Wizard';
    modeButton.title = modeLabel;
    modeButton.setAttribute('aria-label', modeLabel);
    modeButton.querySelectorAll('[data-mode-icon]').forEach(icon => {
      const hidden = icon.dataset.modeIcon !== modeButton.dataset.employeeCreateMode;
      icon.toggleAttribute('hidden', hidden);
      icon.style.display = hidden ? 'none' : 'block';
    });
    save.textContent = wizard ? 'Simpan Employee' : originalSaveLabel;
    const pageHeading = document.querySelector('.topbar__title');
    if (pageHeading) pageHeading.textContent = wizard ? 'Add Employee V2' : 'Add Employee';

    // Restore the existing tab controller when returning to classic mode.
    if (wizard) {
      decorateAllPanels();
      form.querySelectorAll('.employee-wizard-panel-header').forEach(h => { h.hidden = false; });
      form.querySelectorAll('.employee-create-child-panel > h4').forEach(h => {
        h.hidden = true;
        h.style.display = 'none';
      });
      form.before(modeAction);
      panels.forEach(panel => {
        panel.removeAttribute('role');
        panel.querySelectorAll('[role="tabpanel"]').forEach(child => child.removeAttribute('role'));
      });
      showStep(current, false);
    } else {
      form.querySelectorAll('.employee-wizard-panel-header').forEach(h => { h.hidden = true; });
      form.querySelectorAll('.employee-create-child-panel > h4').forEach(h => {
        h.hidden = false;
        h.style.display = '';
      });
      const toolbar = form.querySelector('.employee-create-binder-toolbar');
      const toolbarActions = toolbar.querySelector('.employee-create-binder-actions') || toolbar;
      toolbarActions.append(modeAction);
      modeAction.hidden = false;
      back.hidden = next.hidden = review.hidden = true;
      save.hidden = false;
      panels.forEach(panel => {
        panel.setAttribute('role', 'tabpanel');
        panel.querySelectorAll('[data-employee-create-child-panel]').forEach(child => child.setAttribute('role', 'tabpanel'));
      });
      form.querySelector('[data-employee-create-parent-tab="personal"]').click();
    }
    if (updateUrl) {
      const url = new URL(window.location.href);
      if (wizard) url.searchParams.set('mode', 'v2');
      else url.searchParams.set('mode', 'classic');
      window.history.replaceState(window.history.state, '', url);
    }
  }

  modeButton.addEventListener('click', () => setMode(modeButton.dataset.employeeCreateMode));
  form.addEventListener('invalid', event => {
    if (!isWizard()) return;
    const index = stepOf(event.target);
    if (index >= 0) showStep(index, false);
  }, true);
  form.addEventListener('keydown', event => {
    if (isWizard() && current < 3 && event.key === 'Enter' && event.target.tagName === 'INPUT' && !['file', 'checkbox'].includes(event.target.type)) {
      event.preventDefault();
      navigate(current + 1);
    }
  });
  const markDirty = () => { dirty = true; };
  form.addEventListener('input', markDirty);
  form.addEventListener('change', markDirty);
  form.addEventListener('click', event => {
    if (event.target.closest('[data-employee-document-remove]')) markDirty();
  });
  // Generation is shared with classic; it assigns values programmatically.
  document.querySelector('[data-employee-nip-generator-form]')?.addEventListener('submit', markDirty);
  window.addEventListener('beforeunload', event => {
    if (!dirty && !busy) return;
    event.preventDefault();
    event.returnValue = '';
  });
  form.addEventListener('submit', async event => {
    if (!isWizard()) { if (!event.defaultPrevented) dirty = false; return; }
    if (event.defaultPrevented) return;
    event.preventDefault();
    if (busy) return;
    if (current !== 3) { navigate(current + 1); return; }
    if (!validateThrough(2)) return;
    const body = new FormData(form);
    busy = true;
    form.inert = true;
    modeButton.disabled = true;
    save.disabled = true;
    save.textContent = 'Menyimpan…';
    form.setAttribute('aria-busy', 'true');
    alert.hidden = true;
    try {
      const response = await fetch(form.action, {method: 'POST', body, headers: {Accept: 'application/json'}});
      const json = response.headers.get('content-type')?.includes('application/json') ? await response.json() : null;
      if (response.ok && json?.ok && json.redirect_url) {
        dirty = false;
        busy = false;
        window.location.assign(json.redirect_url);
        return;
      }
      if (response.status >= 500 || (response.ok && !json)) throw new Error('uncertain');
      showError(json?.message || json?.error || 'Penyimpanan ditolak. Periksa sesi login, izin, dan data form sebelum mencoba kembali.');
    } catch (_) {
      showError('Status penyimpanan belum dapat dipastikan. Periksa List Employee sebelum mencoba lagi agar tidak membuat data ganda. Isian tetap tersedia di halaman ini.');
    } finally {
      busy = false;
      form.inert = false;
      modeButton.disabled = false;
      form.removeAttribute('aria-busy');
      save.disabled = false;
      save.textContent = 'Simpan Employee';
    }
  });

  setMode(form.dataset.createInitialMode, false);
})();
