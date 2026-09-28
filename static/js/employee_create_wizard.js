/* Add Employee only: presentation adapter over the shared multipart form. */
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
  const renderReview = () => {
    review.replaceChildren();
    steps.slice(0, 3).forEach((step, index) => {
      const section = create('section', 'employee-wizard-review-card');
      const titlebar = create('div', 'employee-wizard-review-title');
      const edit = create('button', 'btn secondary', 'Ubah');
      edit.type = 'button';
      edit.setAttribute('aria-label', `Ubah ${step.title}`);
      edit.addEventListener('click', () => navigate(index));
      titlebar.append(create('h4', '', `${number(index)} · ${step.title}`), edit);
      const values = create('dl');
      controlsFor(index).forEach(control => {
        if (control.disabled || ['hidden', 'button', 'submit'].includes(control.type)) return;
        let value = control.value.trim();
        if (control.type === 'file') value = [...control.files].map(file => file.name).join(', ');
        else if (control.type === 'checkbox') value = control.checked ? 'Ya' : 'Tidak';
        else if (control.tagName === 'SELECT') value = value ? control.selectedOptions[0]?.textContent.trim() : '';
        if (!value) return;
        const row = create('div');
        // Employee-entered values and filenames must never become HTML.
        row.append(create('dt', '', labelOf(control)), create('dd', '', value));
        values.append(row);
      });
      section.append(titlebar, values.childElementCount ? values : create('p', '', 'Belum ada data tambahan.'));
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
      form.before(modeAction);
      panels.forEach(panel => {
        panel.removeAttribute('role');
        panel.querySelectorAll('[role="tabpanel"]').forEach(child => child.removeAttribute('role'));
      });
      showStep(current, false);
    } else {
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
