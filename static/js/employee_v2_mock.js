(function(){
  const sheet = document.querySelector("[data-panic-sheet]");
  const openButtons = document.querySelectorAll("[data-mock-panic]");
  const closeButton = document.querySelector("[data-panic-close]");
  const sendButton = document.querySelector("[data-panic-send]");

  function openSheet(){
    if (!sheet) return;
    sheet.hidden = false;
  }

  function closeSheet(){
    if (!sheet) return;
    sheet.hidden = true;
  }

  openButtons.forEach((button) => {
    button.addEventListener("click", openSheet);
  });

  closeButton?.addEventListener("click", closeSheet);

  sheet?.addEventListener("click", (event) => {
    if (event.target === sheet) closeSheet();
  });

  sendButton?.addEventListener("click", () => {
    sendButton.textContent = "Panic terkirim";
    sendButton.disabled = true;
    window.setTimeout(() => {
      closeSheet();
      sendButton.textContent = "Kirim Panic";
      sendButton.disabled = false;
    }, 1200);
  });
})();
