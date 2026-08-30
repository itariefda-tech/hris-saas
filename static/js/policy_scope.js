(() => {
  document.querySelectorAll('[data-policy-scope-radio], [data-break-scope-radio]').forEach((radio) => {
    radio.addEventListener('change', () => {
      if (!radio.checked) return;
      const source = radio.closest('form')?.querySelector("select[name='scope_type']");
      if (!source) return;
      source.value = radio.value;
      source.dispatchEvent(new Event('change', { bubbles: true }));
    });
  });
})();
