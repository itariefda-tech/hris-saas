/* ==========================================================================
   HRIS SaaS - Executive Employee Detail Controller
   Handles Sub-navigation, Document Vault (Filter, Card/Table View, Upload,
   Preview, Verify, Reject, Replace), and Micro-Interactions (Copy to Clipboard).
   ========================================================================== */
(() => {
  const container = document.querySelector('[data-exec-detail-container]') || document.querySelector('.employee-detail-shell');
  if (!container || container.dataset.execInitialized) return;
  container.dataset.execInitialized = 'true';

  // --- 1. Sub-Navigation Pane Controller ---
  const navTabs = [...document.querySelectorAll('.exec-nav-tab')];
  const panes = {
    profile: document.querySelector('#exec-pane-profile'),
    'id-card': document.querySelector('#exec-pane-id-card'),
    documents: document.querySelector('#exec-pane-documents'),
    edit: document.querySelector('#exec-pane-edit'),
  };

  const showPane = (targetKey, updateUrl = true) => {
    if (!panes[targetKey]) return;

    navTabs.forEach(tab => {
      const match = tab.dataset.execTarget === targetKey;
      tab.classList.toggle('is-active', match);
      tab.setAttribute('aria-selected', match ? 'true' : 'false');
    });

    Object.entries(panes).forEach(([key, pane]) => {
      if (!pane) return;
      const match = key === targetKey;
      pane.classList.toggle('is-active', match);
      pane.hidden = !match;
    });

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (targetKey === 'documents') {
        url.searchParams.set('section', 'documents');
        url.searchParams.delete('view');
      } else if (targetKey === 'edit') {
        url.searchParams.set('view', 'edit');
        url.searchParams.delete('section');
      } else if (targetKey === 'id-card') {
        url.searchParams.set('view', 'id-card');
        url.searchParams.delete('section');
      } else {
        url.searchParams.delete('section');
        url.searchParams.delete('view');
      }
      window.history.replaceState(window.history.state, '', url.toString());
    }
  };

  navTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      showPane(tab.dataset.execTarget);
    });
  });

  // Quick jump from card "Edit" buttons to edit pane and specific section
  container.querySelectorAll('[data-exec-jump="edit"]').forEach(btn => {
    btn.addEventListener('click', () => {
      showPane('edit');
      const sectionKey = btn.dataset.editSection;
      const targetSection = sectionKey ? container.querySelector(`#section-edit-${sectionKey}`) : null;
      if (targetSection) {
        setTimeout(() => {
          targetSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
          targetSection.classList.add('is-highlighted');
          setTimeout(() => targetSection.classList.remove('is-highlighted'), 2000);
        }, 60);
      } else if (panes.edit) {
        panes.edit.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  // Cancel edit button: return to profile pane
  container.querySelectorAll('[data-exec-cancel-edit]').forEach(btn => {
    btn.addEventListener('click', () => {
      showPane('profile');
      panes.profile?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  // Initial pane selection
  const initialPane = container.dataset.initialPane || 'profile';
  showPane(initialPane, false);

  // --- 1.1 Mode Toggle Hardening: Triple-Click Guard for Legacy Tab Mode ---
  // Smooth migration guard: prevents accidental single clicks. Requires 3 rapid clicks within 800ms to open classic tab mode.
  const classicToggle = container.querySelector('.employee-detail-mode-toggle[href*="mode=classic"], [data-mode-toggle="classic"]')
    || document.querySelector('.employee-detail-mode-toggle[href*="mode=classic"], [data-mode-toggle="classic"]');
  if (classicToggle) {
    let clickCount = 0;
    let resetTimer = null;
    const RAPID_WINDOW_MS = 800;
    const REQUIRED_CLICKS = 3;

    classicToggle.addEventListener('click', (e) => {
      e.preventDefault();
      clearTimeout(resetTimer);
      clickCount += 1;

      // Subtle tactile micro-feedback on each click
      classicToggle.classList.add('is-activating');
      setTimeout(() => classicToggle.classList.remove('is-activating'), 200);

      if (clickCount >= REQUIRED_CLICKS) {
        clickCount = 0;
        const targetUrl = classicToggle.getAttribute('href') || classicToggle.href;
        if (targetUrl) {
          window.location.href = targetUrl;
        }
      } else {
        resetTimer = setTimeout(() => {
          clickCount = 0;
        }, RAPID_WINDOW_MS);
      }
    });

    classicToggle.addEventListener('auxclick', (e) => {
      e.preventDefault();
    });

    classicToggle.addEventListener('dblclick', (e) => {
      e.preventDefault();
    });
  }

  // --- 2. Copy to Clipboard Micro-Interaction ---
  container.querySelectorAll('[data-copy]').forEach(btn => {
    btn.addEventListener('click', async () => {
      const text = btn.dataset.copy;
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        btn.classList.add('is-copied');
        const origTitle = btn.title;
        btn.title = 'Tersalin!';
        setTimeout(() => {
          btn.classList.remove('is-copied');
          btn.title = origTitle;
        }, 2000);
      } catch (_) {
        // Fallback for older browsers
        const textarea = document.createElement('textarea');
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        textarea.remove();
        btn.classList.add('is-copied');
        setTimeout(() => btn.classList.remove('is-copied'), 2000);
      }
    });
  });

  // --- 3. Digital Document Vault Controller ---
  const docWorkspace = container.querySelector('[data-exec-doc-workspace]');
  if (docWorkspace) {
    const uploadAction = docWorkspace.dataset.uploadEndpoint;
    const docBase = uploadAction ? uploadAction.replace(/\/upload$/, '') : '';
    const csrfToken = docWorkspace.dataset.csrfToken ||
                      document.querySelector('input[name="csrf_token"]')?.value ||
                      document.querySelector('meta[name="csrf-token"]')?.content || '';

    const alertBox = docWorkspace.querySelector('[data-exec-doc-alert]');
    const showAlert = (message, type = 'success') => {
      if (!alertBox) return;
      alertBox.className = `exec-doc-alert is-${type}`;
      alertBox.textContent = message;
      alertBox.hidden = false;
      alertBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      if (type === 'success') {
        setTimeout(() => { alertBox.hidden = true; }, 5000);
      }
    };

    const reloadDocuments = () => {
      const url = new URL(window.location.href);
      url.searchParams.set('section', 'documents');
      window.location.href = url.toString();
    };

    // Scroll to upload form
    const scrollToUploadBtn = docWorkspace.querySelector('[data-exec-scroll-to-upload]');
    const uploadBox = docWorkspace.querySelector('#exec-doc-upload-box');
    scrollToUploadBtn?.addEventListener('click', (e) => {
      e.preventDefault();
      uploadBox?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });

    // View Switcher (Grid vs Table)
    const viewButtons = docWorkspace.querySelectorAll('[data-doc-view]');
    const cardsContainer = docWorkspace.querySelector('[data-doc-cards-container]');
    const tableContainer = docWorkspace.querySelector('[data-doc-table-container]');

    viewButtons.forEach(btn => {
      btn.addEventListener('click', () => {
        const view = btn.dataset.docView;
        viewButtons.forEach(b => b.classList.toggle('is-active', b === btn));
        if (view === 'grid') {
          if (cardsContainer) cardsContainer.hidden = false;
          if (tableContainer) tableContainer.hidden = true;
        } else {
          if (cardsContainer) cardsContainer.hidden = true;
          if (tableContainer) tableContainer.hidden = false;
        }
      });
    });

    // Category Filter Pills
    const filterPills = docWorkspace.querySelectorAll('[data-doc-filter]');
    const docCards = [...docWorkspace.querySelectorAll('[data-doc-card-id]')];
    const docRows = [...docWorkspace.querySelectorAll('[data-doc-row]')];

    filterPills.forEach(pill => {
      pill.addEventListener('click', () => {
        const filter = pill.dataset.docFilter;
        filterPills.forEach(p => {
          const active = p === pill;
          p.classList.toggle('is-active', active);
          p.setAttribute('aria-pressed', String(active));
        });

        const matches = item => {
          if (filter === 'all') return true;
          if (filter === 'mobile') return item.dataset.docIsMobile === 'true';
          return item.dataset.docCategory === filter;
        };

        docCards.forEach(card => {
          card.style.display = matches(card) ? '' : 'none';
        });
        docRows.forEach(row => {
          row.style.display = matches(row) ? '' : 'none';
        });
      });
    });

    // Drag and Drop Upload
    const fileInput = docWorkspace.querySelector('#exec-doc-file-input');
    const dropzone = docWorkspace.querySelector('[data-exec-dropzone]');
    const dropzoneText = docWorkspace.querySelector('[data-exec-dropzone-text]');

    if (fileInput && dropzone && dropzoneText) {
      fileInput.addEventListener('change', () => {
        if (fileInput.files && fileInput.files[0]) {
          const f = fileInput.files[0];
          dropzoneText.textContent = `${f.name} (${(f.size / 1024).toFixed(1)} KB)`;
        } else {
          dropzoneText.textContent = 'Pilih berkas atau tarik file ke sini';
        }
      });

      ['dragenter', 'dragover'].forEach(name => {
        dropzone.addEventListener(name, (e) => {
          e.preventDefault();
          dropzone.classList.add('is-dragover');
        });
      });

      ['dragleave', 'drop'].forEach(name => {
        dropzone.addEventListener(name, (e) => {
          e.preventDefault();
          dropzone.classList.remove('is-dragover');
        });
      });

      dropzone.addEventListener('drop', (e) => {
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
          fileInput.files = e.dataTransfer.files;
          fileInput.dispatchEvent(new Event('change'));
        }
      });
    }

    // Upload Submit Button
    const uploadSubmitBtn = docWorkspace.querySelector('[data-exec-upload-now-btn]');
    uploadSubmitBtn?.addEventListener('click', async () => {
      const typeSelect = docWorkspace.querySelector('#exec-doc-type-select');
      const nameInput = docWorkspace.querySelector('#exec-doc-name-input');
      const numberInput = docWorkspace.querySelector('#exec-doc-number-input');
      const issuedInput = docWorkspace.querySelector('#exec-doc-issued-input');
      const expiryInput = docWorkspace.querySelector('#exec-doc-expiry-input');
      const notesInput = docWorkspace.querySelector('#exec-doc-notes-input');

      const docType = typeSelect?.value || '';
      const file = fileInput?.files?.[0];

      if (!docType) {
        showAlert('Silakan pilih jenis dokumen terlebih dahulu.', 'error');
        typeSelect?.focus();
        return;
      }
      if (!file) {
        showAlert('Silakan pilih file berkas dokumen yang ingin diunggah.', 'error');
        fileInput?.focus();
        return;
      }

      const formData = new FormData();
      formData.append('csrf_token', csrfToken);
      formData.append('document_type', docType);
      if (nameInput?.value) formData.append('document_name', nameInput.value.trim());
      if (numberInput?.value) formData.append('document_number', numberInput.value.trim());
      if (issuedInput?.value) formData.append('issued_date', issuedInput.value);
      if (expiryInput?.value) formData.append('expiry_date', expiryInput.value);
      if (notesInput?.value) formData.append('notes', notesInput.value.trim());
      formData.append('file', file);

      uploadSubmitBtn.disabled = true;
      const originalHtml = uploadSubmitBtn.innerHTML;
      uploadSubmitBtn.innerHTML = '<span>Mengunggah dokumen...</span>';

      try {
        const resp = await fetch(uploadAction, {
          method: 'POST',
          headers: {
            'Accept': 'application/json',
            'X-CSRF-Token': csrfToken,
          },
          body: formData,
        });
        const payload = await resp.json();
        if (!resp.ok || !payload.ok) {
          throw new Error(payload.message || payload.error || 'Gagal mengunggah dokumen.');
        }
        showAlert('Dokumen berhasil diunggah!', 'success');
        reloadDocuments();
      } catch (err) {
        showAlert(err.message || 'Terjadi kesalahan saat mengunggah berkas.', 'error');
        uploadSubmitBtn.disabled = false;
        uploadSubmitBtn.innerHTML = originalHtml;
      }
    });

    // Preview Modal
    const previewModal = container.querySelector('[data-doc-preview-modal]');
    const previewTitle = container.querySelector('[data-doc-preview-modal-title]');
    const previewBody = container.querySelector('[data-doc-preview-modal-body]');
    const previewDownload = container.querySelector('[data-doc-preview-modal-download]');
    const previewCloseBtns = container.querySelectorAll('[data-doc-preview-close-btn]');

    previewCloseBtns.forEach(btn => btn.addEventListener('click', () => previewModal?.close()));
    previewModal?.addEventListener('click', (e) => {
      if (e.target === previewModal) previewModal.close();
    });

    docWorkspace.querySelectorAll('.doc-btn-preview').forEach(btn => {
      btn.addEventListener('click', () => {
        const url = btn.dataset.docPreviewUrl;
        const title = btn.dataset.docTitle || 'Dokumen';
        const mime = (btn.dataset.docMime || '').toLowerCase();
        if (previewTitle) previewTitle.textContent = `Pratinjau: ${title}`;
        if (previewDownload) previewDownload.href = url.replace('?preview=1', '');

        if (previewBody) {
          previewBody.innerHTML = '';
          const isImg = mime.includes('image') || /\.(jpg|jpeg|png|webp)($|\?)/i.test(url);
          const isPdf = mime.includes('pdf') || /\.pdf($|\?)/i.test(url);

          if (isImg) {
            const img = document.createElement('img');
            img.src = url;
            img.alt = title;
            img.style.maxWidth = '100%';
            img.style.maxHeight = '70vh';
            img.style.objectFit = 'contain';
            img.style.borderRadius = '8px';
            previewBody.appendChild(img);
          } else if (isPdf) {
            const iframe = document.createElement('iframe');
            iframe.src = url;
            iframe.style.width = '100%';
            iframe.style.height = '70vh';
            iframe.style.border = 'none';
            iframe.style.borderRadius = '8px';
            previewBody.appendChild(iframe);
          } else {
            previewBody.innerHTML = `<div class="exec-doc-empty-state"><p>Format file ini (${mime || 'berkas'}) tidak mendukung pratinjau langsung di browser. Silakan unduh dokumen untuk melihatnya.</p></div>`;
          }
        }
        previewModal?.showModal();
      });
    });

    // Replace File Modal
    const replaceModal = container.querySelector('[data-doc-replace-modal]');
    const replaceForm = replaceModal?.querySelector('[data-doc-replace-form]');
    const replaceTargetLabel = replaceModal?.querySelector('[data-doc-replace-target-label]');
    const replaceInputId = replaceModal?.querySelector('[data-doc-replace-input-id]');
    const replaceInputType = replaceModal?.querySelector('[data-doc-replace-input-type]');
    const replaceInputFile = replaceModal?.querySelector('[data-doc-replace-input-file]');
    const replaceInputNumber = replaceModal?.querySelector('[data-doc-replace-input-number]');
    const replaceInputNotes = replaceModal?.querySelector('[data-doc-replace-input-notes]');
    const replaceStatus = replaceModal?.querySelector('[data-doc-replace-status-text]');
    const replaceCloseBtns = replaceModal?.querySelectorAll('[data-doc-replace-close-btn]') || [];

    replaceCloseBtns.forEach(btn => btn.addEventListener('click', () => replaceModal?.close()));
    replaceModal?.addEventListener('click', (e) => {
      if (e.target === replaceModal) replaceModal.close();
    });

    docWorkspace.querySelectorAll('.doc-btn-replace').forEach(btn => {
      btn.addEventListener('click', () => {
        const docId = btn.dataset.docId;
        const docName = btn.dataset.docName || 'Dokumen';
        const docType = btn.dataset.docType || '';

        if (replaceTargetLabel) replaceTargetLabel.textContent = docName;
        if (replaceInputId) replaceInputId.value = docId;
        if (replaceInputType) replaceInputType.value = docType;
        if (replaceInputFile) replaceInputFile.value = '';
        if (replaceInputNumber) replaceInputNumber.value = '';
        if (replaceInputNotes) replaceInputNotes.value = '';
        if (replaceStatus) {
          replaceStatus.textContent = '';
          replaceStatus.hidden = true;
        }
        replaceModal?.showModal();
      });
    });

    replaceForm?.addEventListener('submit', async (e) => {
      e.preventDefault();
      const file = replaceInputFile?.files?.[0];
      if (!file) {
        if (replaceStatus) {
          replaceStatus.textContent = 'Silakan pilih berkas pengganti.';
          replaceStatus.hidden = false;
        }
        return;
      }

      const formData = new FormData();
      formData.append('csrf_token', csrfToken);
      formData.append('replace_document_id', replaceInputId.value);
      formData.append('document_type', replaceInputType.value || 'other');
      formData.append('file', file);
      if (replaceInputNumber?.value) formData.append('document_number', replaceInputNumber.value.trim());
      if (replaceInputNotes?.value) formData.append('notes', replaceInputNotes.value.trim());

      const submitBtn = replaceForm.querySelector('[data-doc-replace-submit-btn]');
      if (submitBtn) submitBtn.disabled = true;
      if (replaceStatus) {
        replaceStatus.textContent = 'Menyimpan dan memperbarui berkas...';
        replaceStatus.hidden = false;
      }

      try {
        const resp = await fetch(uploadAction, {
          method: 'POST',
          headers: {
            'Accept': 'application/json',
            'X-CSRF-Token': csrfToken,
          },
          body: formData,
        });
        const payload = await resp.json();
        if (!resp.ok || !payload.ok) {
          throw new Error(payload.message || payload.error || 'Gagal mengganti berkas.');
        }
        replaceModal?.close();
        showAlert('File dokumen berhasil diganti dan diperbarui!', 'success');
        reloadDocuments();
      } catch (err) {
        if (replaceStatus) {
          replaceStatus.textContent = err.message || 'Gagal mengganti file.';
          replaceStatus.hidden = false;
        }
        if (submitBtn) submitBtn.disabled = false;
      }
    });

    // Verification, Rejection & Archival Handlers
    docWorkspace.querySelectorAll('.doc-btn-verify').forEach(btn => {
      btn.addEventListener('click', async () => {
        const docId = btn.dataset.docId;
        if (!confirm('Verifikasi dan sahkan dokumen ini?')) return;
        btn.disabled = true;
        try {
          const resp = await fetch(`${docBase}/${docId}/verify`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
              'X-CSRF-Token': csrfToken,
            },
            body: JSON.stringify({ verification_status: 'verified' }),
          });
          const payload = await resp.json();
          if (!resp.ok || !payload.ok) throw new Error(payload.message || payload.error || 'Verifikasi gagal.');
          showAlert('Dokumen berhasil diverifikasi!', 'success');
          reloadDocuments();
        } catch (err) {
          showAlert(err.message, 'error');
          btn.disabled = false;
        }
      });
    });

    docWorkspace.querySelectorAll('.doc-btn-reject').forEach(btn => {
      btn.addEventListener('click', async () => {
        const docId = btn.dataset.docId;
        const reason = prompt('Masukkan alasan penolakan dokumen (keterangan akan dicatat di status dokumen):');
        if (reason === null) return;
        if (!reason.trim()) {
          alert('Alasan penolakan tidak boleh kosong.');
          return;
        }
        btn.disabled = true;
        try {
          const resp = await fetch(`${docBase}/${docId}/verify`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
              'X-CSRF-Token': csrfToken,
            },
            body: JSON.stringify({ verification_status: 'rejected', notes: reason.trim() }),
          });
          const payload = await resp.json();
          if (!resp.ok || !payload.ok) throw new Error(payload.message || payload.error || 'Penolakan gagal.');
          showAlert('Dokumen ditolak dengan catatan.', 'success');
          reloadDocuments();
        } catch (err) {
          showAlert(err.message, 'error');
          btn.disabled = false;
        }
      });
    });

    docWorkspace.querySelectorAll('.doc-btn-archive').forEach(btn => {
      btn.addEventListener('click', async () => {
        const docId = btn.dataset.docId;
        if (!confirm('Arsipkan dokumen ini? Berkas tidak akan dihapus permanen tetapi tidak lagi tampil di daftar aktif.')) return;
        btn.disabled = true;
        try {
          const resp = await fetch(`${docBase}/${docId}/archive`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
              'X-CSRF-Token': csrfToken,
            },
          });
          const payload = await resp.json();
          if (!resp.ok || !payload.ok) throw new Error(payload.message || payload.error || 'Pengarsipan gagal.');
          showAlert('Dokumen berhasil diarsipkan.', 'success');
          reloadDocuments();
        } catch (err) {
          showAlert(err.message, 'error');
          btn.disabled = false;
        }
      });
    });
  }
  
  // --- 4. Executive Edit Form Controller ---
  const editForm = container.querySelector('#exec-employee-edit-form');
  if (editForm) {
    // 4.1 Sticky Section Anchor Navigation
    const anchorPills = [...editForm.querySelectorAll('.exec-anchor-pill')];
    const editSections = [...editForm.querySelectorAll('.exec-edit-section')];

    anchorPills.forEach(pill => {
      pill.addEventListener('click', (e) => {
        e.preventDefault();
        const targetId = pill.getAttribute('href');
        const targetEl = container.querySelector(targetId);
        if (targetEl) {
          targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
          anchorPills.forEach(p => p.classList.toggle('is-active', p === pill));
        }
      });
    });

    // 4.2 ScrollSpy for active anchor pill
    if (window.IntersectionObserver && editSections.length > 0) {
      const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
          if (entry.isIntersecting) {
            const id = entry.target.id;
            anchorPills.forEach(pill => {
              const href = pill.getAttribute('href');
              pill.classList.toggle('is-active', href === `#${id}`);
            });
          }
        });
      }, {
        rootMargin: '-80px 0px -60% 0px',
        threshold: 0.1
      });

      editSections.forEach(sec => observer.observe(sec));
    }

    // 4.3 NIP Generator Modal Dialog
    const nipDialog = container.querySelector('[data-employee-nip-dialog]');
    if (nipDialog) {
      const nipOpenBtn = editForm.querySelector('[data-employee-nip-open]');
      const nipCloseBtns = nipDialog.querySelectorAll('[data-employee-nip-close]');
      const nipForm = nipDialog.querySelector('[data-employee-nip-generator-form]');
      const nipDateInput = nipDialog.querySelector('[data-employee-nip-first-join-date]');
      const nipGroupInput = nipDialog.querySelector('[data-employee-nip-group]');
      const nipPreview = nipDialog.querySelector('[data-employee-nip-preview]');
      const nipError = nipDialog.querySelector('[data-employee-nip-error]');
      const nipSuccess = container.querySelector('[data-employee-nip-success]');
      const nipSubmitBtn = nipDialog.querySelector('[data-employee-nip-generate]');
      const nipTargetInput = editForm.querySelector('#exec-edit-nip');
      const groupCodeInput = editForm.querySelector('[data-employee-group-code]');
      const hireDateInput = editForm.querySelector('#exec-edit-hire-date');
      const csrfToken = editForm.querySelector('input[name="csrf_token"]')?.value || '';

      const previewNip = () => {
        if (!nipPreview) return;
        const dateVal = (nipDateInput?.value || '').replace(/-/g, '');
        const shortDate = dateVal.length >= 8 ? dateVal.slice(2, 8) : 'YYMMDD';
        const groupVal = nipGroupInput?.value || 'KK';
        nipPreview.value = `${shortDate}${groupVal}XXXXX`;
      };

      nipOpenBtn?.addEventListener('click', () => {
        if (hireDateInput?.value && nipDateInput) {
          nipDateInput.value = hireDateInput.value;
        }
        if (groupCodeInput?.value && nipGroupInput) {
          nipGroupInput.value = groupCodeInput.value;
        }
        if (nipError) nipError.hidden = true;
        previewNip();
        nipDialog.showModal();
        nipDateInput?.focus();
      });

      nipCloseBtns.forEach(btn => btn.addEventListener('click', () => nipDialog.close()));
      nipDialog.addEventListener('click', (e) => {
        if (e.target === nipDialog) nipDialog.close();
      });

      nipDateInput?.addEventListener('input', previewNip);
      nipGroupInput?.addEventListener('change', previewNip);

      nipForm?.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (nipError) nipError.hidden = true;
        if (nipSubmitBtn) {
          nipSubmitBtn.disabled = true;
          nipSubmitBtn.textContent = 'Generating…';
        }

        try {
          const resp = await fetch('/api/employees/nip/generate', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
              ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
            },
            body: JSON.stringify({
              first_join_date: nipDateInput?.value || '',
              employee_group_code: nipGroupInput?.value || '',
              employee_id: nipDialog.dataset.employeeId || null,
            }),
          });
          const payload = await resp.json();
          if (!resp.ok || !payload.ok) {
            throw new Error(payload.message || payload.code || 'Gagal menghasilkan NIP.');
          }

          const generated = payload.data?.nip || '';
          if (nipTargetInput) {
            nipTargetInput.value = generated;
            nipTargetInput.dataset.generatedNip = generated;
            nipTargetInput.dataset.nipSource = 'GENERATOR';
          }
          if (hireDateInput && payload.data?.first_join_date) {
            hireDateInput.value = payload.data.first_join_date;
          }
          if (groupCodeInput && payload.data?.employee_group_code) {
            groupCodeInput.value = payload.data.employee_group_code;
          }
          nipDialog.close();
          if (nipSuccess) {
            nipSuccess.hidden = false;
            setTimeout(() => { nipSuccess.hidden = true; }, 4000);
          }
        } catch (err) {
          if (nipError) {
            nipError.textContent = err.message || 'Gagal membuat NIP.';
            nipError.hidden = false;
          }
        } finally {
          if (nipSubmitBtn) {
            nipSubmitBtn.disabled = false;
            nipSubmitBtn.textContent = 'Generate NIP';
          }
        }
      });

      nipTargetInput?.addEventListener('input', () => {
        const wasGen = nipTargetInput.dataset.generatedNip;
        const isOverride = Boolean(wasGen && nipTargetInput.value !== wasGen);
        nipTargetInput.dataset.nipSource = isOverride ? 'MANUAL' : (wasGen ? 'GENERATOR' : 'MANUAL');
      });
    }

    // 4.4 Form Submit Validation UX
    editForm.addEventListener('submit', (e) => {
      const requiredInputs = [...editForm.querySelectorAll('input[required], select[required]')];
      let firstInvalid = null;
      for (const input of requiredInputs) {
        if (!input.value || !input.value.trim()) {
          firstInvalid = input;
          break;
        }
      }
      if (firstInvalid) {
        e.preventDefault();
        const alertEl = editForm.querySelector('[data-exec-form-alert]');
        if (alertEl) {
          alertEl.textContent = 'Mohon lengkapi seluruh kolom wajib bertanda bintang (*) sebelum menyimpan.';
          alertEl.hidden = false;
          alertEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        firstInvalid.focus();
      }
    });
  }

  // =========================================================================
  // --- 5. PTKP Decision Assistant & Log PTKP Modal Controller ---
  // =========================================================================
  (() => {
    // 5.1 PTKP Decision Assistant on the Edit Form
    const maritalSelect = document.getElementById('exec-edit-marital-status');
    const dependentsInput = document.getElementById('exec-edit-dependents');
    const spouseRadios = document.querySelectorAll('input[name="spouse_has_income"]');
    const ptkpSelect = document.getElementById('exec-edit-ptkp');
    const applyBtn = document.getElementById('exec-btn-apply-ptkp');

    const genMarital = document.getElementById('exec-gen-marital');
    const genDependents = document.getElementById('exec-gen-dependents');
    const genSpouse = document.getElementById('exec-gen-spouse');
    const genBadge = document.getElementById('exec-gen-badge');
    const genNominal = document.getElementById('exec-gen-nominal');
    const genDesc = document.getElementById('exec-gen-desc');

    const getRecommendation = (marital, depCount, spouseIncome) => {
      const isMarried = (marital === 'married' || marital === 'Menikah');
      let dep = parseInt(depCount, 10);
      if (isNaN(dep) || dep < 0) dep = 0;
      if (dep > 3) dep = 3;

      if (!isMarried) {
        const nom = 54000000 + dep * 4500000;
        return {
          code: `TK/${dep}`,
          nominal: nom,
          nominalFormatted: 'Rp ' + nom.toLocaleString('id-ID'),
          description: `Tidak kawin, ${dep === 0 ? 'tanpa tanggungan' : dep + ' tanggungan'}`
        };
      } else {
        if (spouseIncome) {
          const nom = 112500000 + dep * 4500000;
          return {
            code: `K/I/${dep}`,
            nominal: nom,
            nominalFormatted: 'Rp ' + nom.toLocaleString('id-ID'),
            description: `Kawin, penghasilan istri digabung, ${dep === 0 ? 'tanpa tanggungan' : dep + ' tanggungan'}`
          };
        } else {
          const nom = 58500000 + dep * 4500000;
          return {
            code: `K/${dep}`,
            nominal: nom,
            nominalFormatted: 'Rp ' + nom.toLocaleString('id-ID'),
            description: `Kawin, ${dep === 0 ? 'tanpa tanggungan' : dep + ' tanggungan'}`
          };
        }
      }
    };

    let currentRec = null;

    const updateAssistant = (autoApply = true) => {
      if (!genBadge) return;
      const marital = maritalSelect ? maritalSelect.value : 'single';
      const isMarried = (marital === 'married' || marital === 'Menikah');
      const dep = dependentsInput ? dependentsInput.value : '0';
      let spouseIncome = false;
      spouseRadios.forEach(r => {
        if (r.checked && r.value === '1') spouseIncome = true;
      });

      // Update spouse toggle disabled state if not married
      const spouseRow = document.getElementById('exec-spouse-income-row');
      const spouseHint = document.getElementById('exec-spouse-income-hint');
      if (spouseRow && spouseHint) {
        if (!isMarried) {
          spouseHint.textContent = 'Hanya berlaku jika status pernikahan Menikah (karyawan lajang/cerai otomatis TK).';
        } else {
          spouseHint.textContent = 'Pilih "Ya" jika penghasilan istri digabung (K/I) dalam pelaporan pajak.';
        }
      }

      currentRec = getRecommendation(marital, dep, spouseIncome);

      // Update label summaries
      const maritalLabels = {
        single: 'Lajang',
        married: 'Menikah',
        divorced: 'Cerai Hidup',
        widowed: 'Cerai Mati'
      };
      if (genMarital) genMarital.textContent = maritalLabels[marital] || marital || '-';
      if (genDependents) genDependents.textContent = `${Math.max(0, Math.min(3, parseInt(dep, 10) || 0))} tanggungan`;
      if (genSpouse) genSpouse.textContent = spouseIncome ? 'Ya (Digabung)' : 'Tidak';

      // Update recommendation display
      genBadge.textContent = currentRec.code;
      if (genNominal) genNominal.textContent = `${currentRec.nominalFormatted} / tahun`;
      if (genDesc) genDesc.textContent = currentRec.description;

      // Auto-apply recommendation to select dropdown
      if (autoApply && ptkpSelect && currentRec && currentRec.code) {
        ptkpSelect.value = currentRec.code;
      }

      // Sync target PTKP & spouse income to Detail Panel "Finansial, BPJS & Perpajakan"
      const detailPtkpEl = document.getElementById('exec-detail-ptkp-value') || document.querySelector('[data-detail-ptkp]');
      if (detailPtkpEl && currentRec && currentRec.code) {
        detailPtkpEl.textContent = currentRec.code;
      }
      const detailSpouseEl = document.getElementById('exec-detail-spouse-income-value') || document.querySelector('[data-detail-spouse-income]');
      if (detailSpouseEl) {
        detailSpouseEl.textContent = spouseIncome ? 'Ya (Digabung - K/I)' : 'Tidak';
      }
    };

    if (maritalSelect) maritalSelect.addEventListener('change', () => updateAssistant(true));
    if (dependentsInput) {
      dependentsInput.addEventListener('input', () => updateAssistant(true));
      dependentsInput.addEventListener('change', () => updateAssistant(true));
    }
    spouseRadios.forEach(r => r.addEventListener('change', () => updateAssistant(true)));

    // Initialize assistant on page load with auto-selected recommendation
    updateAssistant(true);

    // 5.2 Log PTKP Modal Controller
    const logModal = document.getElementById('exec-ptkp-log-modal');
    if (!logModal) return;

    const logOpenBtns = document.querySelectorAll('[data-ptkp-log-open]');
    const logCloseBtns = logModal.querySelectorAll('[data-ptkp-log-close-btn]');
    const employeeId = container?.dataset.employeeId;
    const apiUrl = logModal.dataset.apiUrl || `/dashboard/admin/employees/${employeeId}/ptkp-history`;
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || container?.dataset.csrfToken || '';

    const modalTitle = document.getElementById('exec-ptkp-log-title');
    const modalSubtitle = document.getElementById('exec-ptkp-log-subtitle');
    const tbody = document.getElementById('modal-ptkp-tbody');
    const countBadge = document.getElementById('modal-ptkp-count');

    const currCode = document.getElementById('modal-ptkp-curr-code');
    const currNominal = document.getElementById('modal-ptkp-curr-nominal');
    const currMarital = document.getElementById('modal-ptkp-curr-marital');
    const currDep = document.getElementById('modal-ptkp-curr-dependents');
    const currSpouse = document.getElementById('modal-ptkp-curr-spouse');
    const currDesc = document.getElementById('modal-ptkp-curr-desc');

    const addForm = document.getElementById('exec-ptkp-add-form');
    const addSection = document.getElementById('exec-ptkp-add-section');
    const formError = document.getElementById('modal-ptkp-form-error');
    const submitBtn = document.getElementById('modal-ptkp-submit-btn');

    // Add Form internal recommendation
    const modalMarital = document.getElementById('modal-add-marital');
    const modalDep = document.getElementById('modal-add-dependents');
    const modalSpouseRadios = document.querySelectorAll('input[name="modal_spouse_income"]');
    const modalPtkpSelect = document.getElementById('modal-add-ptkp-select');

    const updateModalAddRecommendation = () => {
      if (!modalPtkpSelect) return;
      const marital = modalMarital ? modalMarital.value : 'single';
      const dep = modalDep ? modalDep.value : '0';
      let spouseIncome = false;
      modalSpouseRadios.forEach(r => {
        if (r.checked && r.value === '1') spouseIncome = true;
      });
      const rec = getRecommendation(marital, dep, spouseIncome);
      modalPtkpSelect.value = rec.code;
    };

    if (modalMarital) modalMarital.addEventListener('change', updateModalAddRecommendation);
    if (modalDep) {
      modalDep.addEventListener('input', updateModalAddRecommendation);
      modalDep.addEventListener('change', updateModalAddRecommendation);
    }
    modalSpouseRadios.forEach(r => r.addEventListener('change', updateModalAddRecommendation));

    const renderHistoryTable = (historyList) => {
      if (!tbody) return;
      if (!historyList || historyList.length === 0) {
        tbody.innerHTML = `
          <tr>
            <td colspan="8" style="text-align:center; padding:32px 16px; color:var(--muted);">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" style="margin-bottom:8px; opacity:0.6;"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
              <div>Belum ada riwayat perubahan PTKP untuk employee ini.</div>
              <small style="opacity:0.8;">Gunakan form di atas untuk mencatat riwayat periode (misal: penyesuaian UAT Mei 2026 ke sekarang).</small>
            </td>
          </tr>
        `;
        if (countBadge) countBadge.textContent = '0 Riwayat';
        return;
      }

      if (countBadge) countBadge.textContent = `${historyList.length} Riwayat`;

      tbody.innerHTML = historyList.map(item => {
        const isKI = item.ptkp_status.startsWith('K/I');
        const periodStr = item.effective_month_end
          ? `${item.effective_month_label} &mdash; ${item.effective_month_end_label}`
          : `<strong>${item.effective_month_label}</strong> &mdash; <em>Sekarang</em>`;
        const spouseBadge = item.spouse_has_income
          ? `<span class="exec-ptkp-tag-yes">Ya (Digabung)</span>`
          : `<span class="exec-ptkp-tag-no">Tidak</span>`;

        return `
          <tr data-history-row-id="${item.id}">
            <td style="font-weight:700;">${periodStr}</td>
            <td>
              <span class="exec-ptkp-badge-tag ${isKI ? 'exec-ptkp-badge-tag--ki' : ''}">
                ${item.ptkp_status}
              </span>
            </td>
            <td style="font-weight:750; font-variant-numeric:tabular-nums;">${item.nominal_formatted}</td>
            <td>
              <div>${item.marital_label}</div>
              <small class="muted">${item.number_of_dependents} tanggungan</small>
            </td>
            <td>${spouseBadge}</td>
            <td>${item.reason}</td>
            <td>
              <div>${item.created_by_name}</div>
              <small class="muted">${item.created_at ? item.created_at.slice(0, 16) : '-'}</small>
            </td>
            <td style="text-align:center;">
              <button type="button" class="exec-ptkp-del-btn" data-delete-id="${item.id}" title="Hapus riwayat ini">
                Hapus
              </button>
            </td>
          </tr>
        `;
      }).join('');

      // Attach delete listeners
      tbody.querySelectorAll('[data-delete-id]').forEach(btn => {
        btn.addEventListener('click', async () => {
          const histId = btn.dataset.deleteId;
          if (!confirm('Apakah Anda yakin ingin menghapus catatan riwayat PTKP ini?')) return;
          btn.disabled = true;
          btn.textContent = '...';
          try {
            const resp = await fetch(`/dashboard/admin/employees/${employeeId}/ptkp-history/${histId}/delete`, {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
              }
            });
            const res = await resp.json();
            if (!resp.ok || !res.ok) throw new Error(res.message || 'Gagal menghapus.');
            loadHistory();
          } catch (err) {
            alert(err.message || 'Gagal menghapus riwayat.');
            btn.disabled = false;
            btn.textContent = 'Hapus';
          }
        });
      });
    };

    const loadHistory = async () => {
      if (!tbody) return;
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:24px;" class="muted">Memuat data riwayat...</td></tr>`;
      try {
        const resp = await fetch(apiUrl, {
          headers: { 'Accept': 'application/json' }
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) throw new Error(data.message || 'Gagal memuat data riwayat.');

        // Update modal header subtitle
        if (modalSubtitle) {
          modalSubtitle.textContent = `Employee: ${data.employee_name} (${data.employee_number})`;
        }

        // Update current KPI cards
        if (data.current) {
          const cur = data.current;
          if (currCode) currCode.textContent = cur.ptkp_status || '-';
          if (currNominal) currNominal.textContent = cur.nominal_formatted || '-';
          if (currMarital) currMarital.textContent = cur.marital_label || '-';
          if (currDep) currDep.textContent = `${cur.number_of_dependents} Tanggungan`;
          if (currSpouse) currSpouse.textContent = cur.spouse_has_income ? 'Ya (Digabung)' : 'Tidak';
          if (currDesc) currDesc.textContent = cur.description || '-';

          // Sync to detail panel "Finansial, BPJS & Perpajakan"
          const detailPtkpEl = document.getElementById('exec-detail-ptkp-value') || document.querySelector('[data-detail-ptkp]');
          if (detailPtkpEl && cur.ptkp_status && cur.ptkp_status !== '-') {
            detailPtkpEl.textContent = cur.ptkp_status;
          }
          const detailSpouseEl = document.getElementById('exec-detail-spouse-income-value') || document.querySelector('[data-detail-spouse-income]');
          if (detailSpouseEl && cur.spouse_has_income !== undefined) {
            detailSpouseEl.textContent = cur.spouse_has_income ? 'Ya (Digabung - K/I)' : 'Tidak';
          }
        }

        renderHistoryTable(data.history);
      } catch (err) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding:24px; color:#ef4444;">${err.message || 'Terjadi kesalahan saat memuat.'}</td></tr>`;
      }
    };

    // Open Modal Handlers
    logOpenBtns.forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        if (formError) formError.hidden = true;
        if (addSection) addSection.open = false;
        logModal.showModal();
        loadHistory();
      });
    });

    // Close Modal Handlers
    logCloseBtns.forEach(btn => {
      btn.addEventListener('click', () => logModal.close());
    });

    logModal.addEventListener('click', (e) => {
      if (e.target === logModal) logModal.close();
    });

    // Submit Add Entry Form
    if (addForm) {
      addForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (formError) formError.hidden = true;
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = 'Menyimpan...';
        }

        let spouseIncome = false;
        modalSpouseRadios.forEach(r => {
          if (r.checked && r.value === '1') spouseIncome = true;
        });

        const payload = {
          effective_month: document.getElementById('modal-add-eff-from')?.value || '',
          effective_month_end: document.getElementById('modal-add-eff-to')?.value || '',
          marital_status: modalMarital?.value || 'single',
          number_of_dependents: parseInt(modalDep?.value || '0', 10),
          spouse_has_income: spouseIncome ? 1 : 0,
          ptkp_status: modalPtkpSelect?.value || 'TK/0',
          reason: document.getElementById('modal-add-reason')?.value || 'Penyesuaian periode UAT Payroll',
        };

        try {
          const resp = await fetch(apiUrl, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'Accept': 'application/json',
              ...(csrfToken ? { 'X-CSRF-Token': csrfToken } : {})
            },
            body: JSON.stringify(payload),
          });
          const res = await resp.json();
          if (!resp.ok || !res.ok) throw new Error(res.message || 'Gagal menyimpan riwayat PTKP.');

          if (addSection) addSection.open = false;
          addForm.reset();
          loadHistory();

          // Also update detail page text if currently viewing
          const detailPtkpVal = document.querySelector('.exec-data-item strong.exec-data-value');
          // If on edit page, select value
          if (ptkpSelect && payload.ptkp_status) {
            ptkpSelect.value = payload.ptkp_status;
          }
        } catch (err) {
          if (formError) {
            formError.textContent = err.message || 'Gagal menyimpan riwayat.';
            formError.hidden = false;
          }
        } finally {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = 'Simpan ke Riwayat PTKP';
          }
        }
      });
    }

    // Automatically sync target PTKP from API on initial load
    const syncCurrentPtkpFromApi = async () => {
      if (!apiUrl) return;
      try {
        const resp = await fetch(apiUrl, {
          headers: { 'Accept': 'application/json' }
        });
        const data = await resp.json();
        if (resp.ok && data.ok && data.current) {
          const cur = data.current;
          const detailPtkpEl = document.getElementById('exec-detail-ptkp-value') || document.querySelector('[data-detail-ptkp]');
          if (detailPtkpEl && cur.ptkp_status && cur.ptkp_status !== '-') {
            detailPtkpEl.textContent = cur.ptkp_status;
          }
          const detailSpouseEl = document.getElementById('exec-detail-spouse-income-value') || document.querySelector('[data-detail-spouse-income]');
          if (detailSpouseEl && cur.spouse_has_income !== undefined) {
            detailSpouseEl.textContent = cur.spouse_has_income ? 'Ya (Digabung - K/I)' : 'Tidak';
          }
        }
      } catch (e) {
        // silent fallback
      }
    };
    syncCurrentPtkpFromApi();

  })();

})();
