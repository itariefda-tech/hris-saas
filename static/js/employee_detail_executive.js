/* ==========================================================================
   HRIS SaaS - Executive Employee Detail Controller
   Handles Sub-navigation, Document Vault (Filter, Card/Table View, Upload,
   Preview, Verify, Reject, Replace), and Micro-Interactions (Copy to Clipboard).
   ========================================================================== */
(() => {
  const container = document.querySelector('[data-exec-detail-container]');
  if (!container || container.dataset.execInitialized) return;
  container.dataset.execInitialized = 'true';

  // --- 1. Sub-Navigation Pane Controller ---
  const navTabs = [...container.querySelectorAll('.exec-nav-tab')];
  const panes = {
    profile: container.querySelector('#exec-pane-profile'),
    documents: container.querySelector('#exec-pane-documents'),
    edit: container.querySelector('#exec-pane-edit'),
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

  // Quick jump from card "Edit" buttons to edit pane
  container.querySelectorAll('[data-exec-jump="edit"]').forEach(btn => {
    btn.addEventListener('click', () => {
      showPane('edit');
      const editPane = panes.edit;
      if (editPane) {
        editPane.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  // Initial pane selection
  const initialPane = container.dataset.initialPane || 'profile';
  showPane(initialPane, false);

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
        filterPills.forEach(p => p.classList.toggle('is-active', p === pill));

        const matches = (item, isCard = true) => {
          if (filter === 'all') return true;
          if (filter === 'mobile') {
            return isCard ? item.dataset.docIsMobile === 'true' : item.querySelector('.employee-doc-source-badge.is-mobile') !== null;
          }
          return isCard ? item.dataset.docCategory === filter : true;
        };

        docCards.forEach(card => {
          card.style.display = matches(card, true) ? '' : 'none';
        });
        docRows.forEach(row => {
          row.style.display = matches(row, false) ? '' : 'none';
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
})();
