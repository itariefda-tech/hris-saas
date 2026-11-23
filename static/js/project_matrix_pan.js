/* Shared hand pan: drag without modifiers; modifiers retain native selection.
 * Touch/pen scrolling stays native. Interactive controls never start a pan.
 */
(function () {
  function bindMatrixPan() {
    document.querySelectorAll('[data-matrix-pan]').forEach(container => {
      if (container.dataset.panBound === 'true') return;
      container.dataset.panBound = 'true';
      let drag = null;
      let suppressClick = false;
      const modifier = event => event.shiftKey || event.ctrlKey || event.altKey || event.metaKey;
      const selection = event => container.classList.toggle('is-text-selection', Boolean(modifier(event)));
      const stop = () => {
        drag = null;
        container.classList.remove('is-dragging');
        document.body.classList.remove('is-table-dragging');
      };
      window.addEventListener('keydown', selection);
      window.addEventListener('keyup', selection);
      window.addEventListener('blur', () => { stop(); container.classList.remove('is-text-selection'); });
      window.addEventListener('pagehide', stop);
      container.addEventListener('pointermove', event => { if (!drag) selection(event); });
      container.addEventListener('pointerenter', selection);
      container.addEventListener('pointerleave', () => { if (!drag) container.classList.remove('is-text-selection'); });
      container.addEventListener('pointerdown', event => {
        suppressClick = false;
        if (event.pointerType !== 'mouse' || event.button !== 0 || modifier(event)) return;
        if (event.target.closest('button, a, input, select, textarea, label, [contenteditable="true"]')) return;
        if (container.scrollWidth <= container.clientWidth) return;
        drag = {id: event.pointerId, x: event.clientX, left: container.scrollLeft, moved: false};
      });
      window.addEventListener('pointermove', event => {
        if (!drag || event.pointerId !== drag.id) return;
        if (modifier(event) || event.buttons !== 1) { stop(); selection(event); return; }
        const distance = event.clientX - drag.x;
        if (!drag.moved && Math.abs(distance) <= 4) return;
        drag.moved = true;
        suppressClick = true;
        container.classList.add('is-dragging');
        document.body.classList.add('is-table-dragging');
        event.preventDefault();
        container.scrollLeft = drag.left - distance * 1.35;
      }, {passive: false});
      window.addEventListener('pointerup', stop);
      window.addEventListener('pointercancel', stop);
      container.addEventListener('dragstart', event => { if (drag) event.preventDefault(); });
      container.addEventListener('click', event => {
        if (!suppressClick) return;
        suppressClick = false;
        event.preventDefault(); event.stopImmediatePropagation();
      }, true);
    });
  }

  bindMatrixPan();
  window.initMatrixPan = bindMatrixPan;
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindMatrixPan);
  }
})();
