(function () {
  function bindRosterContinuationBulk() {
    const bulkForm = document.querySelector('[data-roster-continuation-bulk-form]');
    if (!bulkForm || bulkForm.dataset.bound === '1') return;
    bulkForm.dataset.bound = '1';

    const cyclesField = bulkForm.querySelector('[data-roster-continuation-cycles]');
    const errorMessage = bulkForm.querySelector('[data-roster-continuation-bulk-error]');
    const submitButton = bulkForm.querySelector('button[type="submit"]');

    bulkForm.addEventListener('submit', (event) => {
      const forms = Array.from(document.querySelectorAll('[data-roster-continuation-form]'));
      const cycles = [];
      let message = '';

      if (forms.length < 2) {
        message = 'Generate semua siklus memerlukan sedikitnya dua pola aktif.';
      }

      forms.forEach((form) => {
        const templateId = form.querySelector('[name="template_id"]')?.value || '';
        const crewIds = Array.from(form.querySelectorAll('[name="crew_ids"]:checked'))
          .map((input) => input.value);

        if (!templateId) {
          message = 'Pola siklus tidak valid. Muat ulang halaman.';
        } else if (!crewIds.length) {
          message = 'Pilih minimal satu regu pada setiap siklus.';
        }

        cycles.push({ template_id: templateId, crew_ids: crewIds });
      });

      if (message) {
        event.preventDefault();
        if (errorMessage) {
          errorMessage.textContent = message;
          errorMessage.hidden = false;
          errorMessage.focus();
        }
        return;
      }

      if (errorMessage) {
        errorMessage.textContent = '';
        errorMessage.hidden = true;
      }
      if (cyclesField) cyclesField.value = JSON.stringify(cycles);
      if (submitButton) {
        submitButton.disabled = true;
        submitButton.textContent = 'Membuat Roster…';
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindRosterContinuationBulk, { once: true });
  } else {
    bindRosterContinuationBulk();
  }
})();
