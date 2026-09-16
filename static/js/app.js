/* =========================
   SLIDER NAV
   order: 0 login, 1 signup, 2 forgot, 3 tenant
========================= */
const track = document.getElementById("track");
const formViewport = document.querySelector(".card .viewport");
const brandViewport = document.querySelector(".brand-viewport");
const panes = Array.from(document.querySelectorAll(".pane"));
const paneCount = panes.length || 1;
let index = 0;
const authShell = document.querySelector(".auth");
const brandPanel = document.querySelector(".brand");
const formPanel = document.querySelector(".card");
const mobileAuthToggles = Array.from(document.querySelectorAll("[data-mobile-auth-toggle]"));
const mobileAuthMedia = window.matchMedia("(max-width: 900px)");

if (track && paneCount){
  track.style.width = `${paneCount * 100}%`;
  panes.forEach(pane => {
    const basis = `${100 / paneCount}%`;
    pane.style.width = basis;
    pane.style.flex = `0 0 ${basis}`;
  });
}

function setMobileBrandVisible(showBrand){
  if (!authShell) return;
  const isMobile = mobileAuthMedia.matches;
  const active = Boolean(showBrand && isMobile);
  authShell.classList.toggle("show-brand", active);
  if (brandPanel) brandPanel.setAttribute("aria-hidden", isMobile && !active ? "true" : "false");
  if (formPanel) formPanel.setAttribute("aria-hidden", isMobile && active ? "true" : "false");
  mobileAuthToggles.forEach(button => {
    button.setAttribute("aria-expanded", active ? "true" : "false");
  });
  if (active) {
    moveAuthCircles();
  } else {
    randomizeCircles();
    updateAuthPageHeights();
  }
}

mobileAuthToggles.forEach(button => {
  button.addEventListener("click", () => {
    setMobileBrandVisible(!authShell?.classList.contains("show-brand"));
  });
});

if (mobileAuthMedia.addEventListener){
  mobileAuthMedia.addEventListener("change", event => {
    if (!event.matches) setMobileBrandVisible(false);
  });
} else if (mobileAuthMedia.addListener){
  mobileAuthMedia.addListener(event => {
    if (!event.matches) setMobileBrandVisible(false);
  });
}

function go(i){
  index = Math.max(0, Math.min(paneCount - 1, i));
  const step = 100 / paneCount;
  track.style.transform = `translateX(-${index * step}%)`;
  updateAuthPageHeights();
  if (window.matchMedia("(max-width: 900px)").matches) {
    document.querySelector(".card").scrollIntoView({behavior:"smooth", block:"start"});
  }
  randomizeCircles();
  animateCircle();
  moveAuthCircles();
}

const uatRegistrationGate = document.querySelector("[data-uat-registration-gate]");
let uatRegistrationClickCount = 0;
let uatRegistrationLastClickAt = 0;
let uatRegistrationResetTimer = null;

function resetUatRegistrationGate(){
  uatRegistrationClickCount = 0;
  uatRegistrationLastClickAt = 0;
  if (uatRegistrationResetTimer){
    window.clearTimeout(uatRegistrationResetTimer);
    uatRegistrationResetTimer = null;
  }
}

function unlockUatRegistrationGate(el){
  const clickWindowMs = Number.parseInt(el.dataset.uatClickWindowMs, 10) || 700;
  const now = Date.now();
  if (now - uatRegistrationLastClickAt > clickWindowMs){
    uatRegistrationClickCount = 0;
  }
  uatRegistrationClickCount += 1;
  uatRegistrationLastClickAt = now;

  if (uatRegistrationClickCount >= 3){
    resetUatRegistrationGate();
    return true;
  }

  if (uatRegistrationResetTimer) window.clearTimeout(uatRegistrationResetTimer);
  uatRegistrationResetTimer = window.setTimeout(resetUatRegistrationGate, clickWindowMs);
  return false;
}

document.querySelectorAll("[data-go]").forEach(el => {
  el.addEventListener("click", (e) => {
    e.preventDefault();
    if (el === uatRegistrationGate && !unlockUatRegistrationGate(el)) return;
    go(parseInt(el.dataset.go, 10));
  });
});

/* =========================
   THEME (persist + send to backend)
========================= */
const themeBtns = Array.from(document.querySelectorAll(".themeBtn"));
const themeToggle = document.querySelector("[data-theme-toggle]");
const THEME_DEFAULT_OPTIONS = ["dark", "light"];
const THEME_EXTRA_OPTIONS = [];
let THEME_OPTIONS = Array.isArray(window.__GMI_ENABLED_THEMES)
  ? window.__GMI_ENABLED_THEMES
  : ["dark", "light"];
const themeInputs = [
  document.getElementById("themeEmp"),
  document.getElementById("themeAdmin"),
  document.getElementById("themeSignup"),
  document.getElementById("themeForgot"),
];

function normalizeTheme(theme){
  return THEME_OPTIONS.includes(theme) ? theme : (THEME_OPTIONS.includes("dark") ? "dark" : THEME_OPTIONS[0] || "dark");
}

function setTheme(theme){
  const normalized = normalizeTheme(theme);
  document.documentElement.setAttribute("data-theme", normalized);
  localStorage.setItem("gmi_theme", normalized);
  localStorage.setItem("theme", normalized);
  themeBtns.forEach(b => b.classList.toggle("active", b.dataset.theme === normalized));
  if (themeToggle){
    themeToggle.classList.toggle("active", normalized === "light");
    themeToggle.setAttribute("data-current-theme", normalized);
    themeToggle.setAttribute("title", `Theme: ${normalized}`);
  }
  themeInputs.forEach(inp => { if (inp) inp.value = normalized; });
}

themeBtns.forEach(btn => {
  btn.addEventListener("click", () => setTheme(btn.dataset.theme));
});
if (themeToggle){
  themeToggle.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    setTheme(next);
  });
}

const initialTheme = normalizeTheme(window.__GMI_INITIAL_THEME || document.documentElement.getAttribute("data-theme") || "light");
const storedTheme = normalizeTheme(localStorage.getItem("theme") || localStorage.getItem("gmi_theme") || initialTheme);
const savedTheme = THEME_EXTRA_OPTIONS.includes(storedTheme) && !THEME_EXTRA_OPTIONS.includes(initialTheme)
  ? initialTheme
  : storedTheme;
setTheme(savedTheme);

function currentTheme(){
  return normalizeTheme(document.documentElement.getAttribute("data-theme") || "light");
}

function csrfJsonHeaders(){
  const headers = {"Content-Type": "application/json"};
  if (window.__GMI_CSRF_TOKEN){
    headers["X-CSRF-Token"] = window.__GMI_CSRF_TOKEN;
  }
  return headers;
}

function csrfHeaders(){
  if (!window.__GMI_CSRF_TOKEN) return {};
  return {"X-CSRF-Token": window.__GMI_CSRF_TOKEN};
}

function apiUrlCandidates(path){
  const normalized = path.startsWith("/") ? path : `/${path}`;
  const urls = [normalized];
  if (window.location.protocol === "http:" || window.location.protocol === "https:" || window.location.protocol === "file:"){
    urls.push(`http://127.0.0.1:5000${normalized}`);
    urls.push(`http://localhost:5000${normalized}`);
  }
  return Array.from(new Set(urls));
}

async function fetchApi(path, options = {}){
  let lastError = null;
  for (const url of apiUrlCandidates(path)){
    try {
      const requestOptions = {...options};
      if (url.startsWith("http://") || url.startsWith("https://")){
        requestOptions.credentials = "include";
      }
      return await fetch(url, requestOptions);
    } catch (err){
      lastError = err;
    }
  }
  throw lastError || new Error("Request gagal.");
}

/* =========================
   CLOCK (HH:MM, blink ':', no seconds)
========================= */
const hhEl = document.getElementById("hh");
const mmEl = document.getElementById("mm");
const dateText = document.getElementById("dateText");

function pad2(n){ return String(n).padStart(2,"0"); }

function tick(){
  if (document.hidden) return;
  const d = new Date();
  hhEl.textContent = pad2(d.getHours());
  mmEl.textContent = pad2(d.getMinutes());

  const days = ["Min","Sen","Sel","Rab","Kam","Jum","Sab"];
  const months = ["Jan","Feb","Mar","Apr","Mei","Jun","Jul","Agu","Sep","Okt","Nov","Des"];
  dateText.textContent = `${days[d.getDay()]}, ${d.getDate()} ${months[d.getMonth()]}`;
}
tick();
setInterval(tick, 1000);

/* =========================
   OWNER GLOBAL DISPLAY
========================= */
const heroLogo = document.getElementById("heroLogo");
const heroLogoImg = heroLogo ? heroLogo.querySelector("img") : null;
const heroLabel = document.getElementById("heroLabel");
const heroClock = document.getElementById("heroClock");
const marqueeToasts = Array.from(document.querySelectorAll(".toast[data-marquee]"));
const inviteCodeWrap = document.getElementById("inviteCodeWrap");
const inviteCodeInput = document.getElementById("inviteCode");
const brandCircles = document.querySelector(".brand-circles");
const formCircles = document.querySelector(".card .decor-circles");
let circlesLocked = false;
const defaultDisplaySettings = {
  logo: true,
  label: true,
  clock: true,
  notice: false,
  invite: false,
  heroCircles: true,
  formCircles: true,
  lockCircles: false,
  companyLabel: "GroupMitraIndonesia",
  logoUrl: "/static/img/gmi_logo.gif",
  primaryKey: "both",
  attendanceModes: {
    gps_selfie: false,
    gps: true,
    qr: true,
  },
};
const displayBoolKeys = ["logo", "label", "clock", "notice", "invite", "heroCircles", "formCircles", "lockCircles"];
const displayPrimaryKeys = new Set(["both", "email", "phone"]);
const attendanceModeOrder = ["gps_selfie", "gps", "qr"];
let displaySettingsState = normalizeDisplaySettings(window.__GMI_OWNER_DISPLAY_SETTINGS);

const defaultLabel = heroLabel ? heroLabel.textContent.trim() : "";

function setHidden(el, hidden){
  if(!el) return;
  el.classList.toggle("is-hidden", hidden);
}

function normalizeAttendanceModes(rawModes){
  const source = rawModes && typeof rawModes === "object" ? rawModes : {};
  const modes = {};
  attendanceModeOrder.forEach(mode => {
    modes[mode] = typeof source[mode] === "boolean"
      ? source[mode]
      : Boolean(defaultDisplaySettings.attendanceModes[mode]);
  });
  if (modes.gps_selfie && modes.gps){
    modes.gps_selfie = false;
  }
  if (!modes.gps_selfie && !modes.gps && !modes.qr){
    modes.gps_selfie = true;
  }
  return modes;
}

function normalizeDisplaySettings(rawSettings){
  const source = rawSettings && typeof rawSettings === "object" ? rawSettings : {};
  const settings = {...defaultDisplaySettings};
  displayBoolKeys.forEach(key => {
    settings[key] = typeof source[key] === "boolean" ? source[key] : defaultDisplaySettings[key];
  });
  const label = typeof source.companyLabel === "string"
    ? source.companyLabel
    : (typeof source.company_label === "string" ? source.company_label : defaultDisplaySettings.companyLabel);
  settings.companyLabel = label;
  const logoUrl = typeof source.logoUrl === "string"
    ? source.logoUrl
    : (typeof source.logo_url === "string" ? source.logo_url : defaultDisplaySettings.logoUrl);
  settings.logoUrl = logoUrl || defaultDisplaySettings.logoUrl;
  const primaryKey = String(source.primaryKey || source.primary_key || defaultDisplaySettings.primaryKey).toLowerCase();
  settings.primaryKey = displayPrimaryKeys.has(primaryKey) ? primaryKey : defaultDisplaySettings.primaryKey;
  settings.attendanceModes = normalizeAttendanceModes(source.attendanceModes || source.attendance_modes);
  return settings;
}

function applyDisplaySettings(settings){
  displaySettingsState = normalizeDisplaySettings(settings);
  if (heroLabel){
    heroLabel.textContent = (displaySettingsState.companyLabel || "").trim() || defaultLabel || "Label";
  }
  if (heroLogoImg){
    heroLogoImg.src = displaySettingsState.logoUrl || defaultDisplaySettings.logoUrl;
  }
  if (typeof applyPrimaryKeyMode === "function"){
    applyPrimaryKeyMode(displaySettingsState.primaryKey);
  }
  syncHero();
}

function syncHero(){
  setHidden(heroLogo, !displaySettingsState.logo);
  setHidden(heroLabel, !displaySettingsState.label);
  setHidden(heroClock, !displaySettingsState.clock);
  marqueeToasts.forEach(t => t.classList.toggle("marquee-hidden", !displaySettingsState.notice));
  const inviteEnabled = Boolean(displaySettingsState.invite);
  setHidden(inviteCodeWrap, !inviteEnabled);
  if (inviteCodeInput) {
    if (!inviteEnabled) {
      inviteCodeInput.value = "SUDAHBYADMIN";
    } else if (inviteCodeInput.value === "SUDAHBYADMIN") {
      inviteCodeInput.value = "";
    }
  }
  setHidden(brandCircles, !displaySettingsState.heroCircles);
  setHidden(formCircles, !displaySettingsState.formCircles);
  circlesLocked = Boolean(displaySettingsState.lockCircles);
  document.querySelectorAll(".brand-circle, .decor-circles .circle").forEach(el => {
    el.classList.toggle("is-locked", circlesLocked);
  });
}

function loadDisplaySettings(){
  applyDisplaySettings(displaySettingsState);
}

loadDisplaySettings();

const brandTrack = document.getElementById("brandTrack");
const brandPages = brandTrack ? Array.from(brandTrack.querySelectorAll("[data-brand-page]")) : [];
const brandPageButtons = Array.from(document.querySelectorAll("[data-brand-go]"));
const brandPageKeys = brandPages.map(page => page.dataset.brandPage).filter(Boolean);
let brandPageIndex = 0;

if (brandTrack && brandPages.length){
  brandTrack.style.width = `${brandPages.length * 100}%`;
  brandPages.forEach(page => {
    const basis = `${100 / brandPages.length}%`;
    page.style.width = basis;
    page.style.flex = `0 0 ${basis}`;
  });
}

function brandGo(key){
  if (!brandTrack || !brandPages.length) return;
  const routeKey = brandPageKeys.includes(key) ? key : "brand1";
  brandPageIndex = Math.max(0, brandPageKeys.indexOf(routeKey));
  const step = 100 / brandPages.length;
  brandTrack.style.transform = `translateX(-${brandPageIndex * step}%)`;
  brandTrack.dataset.brandRoute = routeKey;
  brandPages.forEach(page => {
    page.classList.toggle("active", page.dataset.brandPage === routeKey);
  });
  brandPageButtons.forEach(button => {
    const active = button.dataset.brandGo === routeKey;
    button.classList.toggle("active", active);
    button.setAttribute("aria-selected", active ? "true" : "false");
  });
  updateAuthPageHeights();
  moveAuthCircles();
}

function getOuterBlockHeight(element){
  if (!element) return 0;
  const style = window.getComputedStyle(element);
  const marginTop = parseFloat(style.marginTop) || 0;
  const marginBottom = parseFloat(style.marginBottom) || 0;
  return element.getBoundingClientRect().height + marginTop + marginBottom;
}

function getPanelPaddingY(element){
  if (!element) return 0;
  const style = window.getComputedStyle(element);
  return (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0);
}

function updateAuthPageHeights(){
  window.requestAnimationFrame(() => {
    if (formPanel && formViewport) {
      const topbar = formPanel.querySelector(".topbar");
      const formChrome = getOuterBlockHeight(topbar);
      const nextFormHeight = Math.max(0, formPanel.clientHeight - formChrome);
      formViewport.style.height = `${nextFormHeight}px`;
    }

    if (brandPanel && brandViewport) {
      const brandPager = brandPanel.querySelector(".brand-pager");
      const brandChrome = getPanelPaddingY(brandPanel) + getOuterBlockHeight(brandPager);
      const nextBrandHeight = Math.max(0, brandPanel.clientHeight - brandChrome);
      brandViewport.style.height = `${nextBrandHeight}px`;
    }
  });
}

if (window.ResizeObserver && (panes.length || brandPages.length)){
  const authPageResizeObserver = new ResizeObserver(() => updateAuthPageHeights());
  [...panes, ...brandPages].forEach(page => authPageResizeObserver.observe(page));
}

window.addEventListener("resize", updateAuthPageHeights);

brandPageButtons.forEach(button => {
  button.addEventListener("click", () => brandGo(button.dataset.brandGo));
});

const heroTrack = document.getElementById("heroTrack");
const heroTabs = Array.from(document.querySelectorAll("[data-hero-go]"));
const heroPanes = heroTrack ? Array.from(heroTrack.children) : [];
const heroPaneCount = heroPanes.length;
if (heroTrack && heroPaneCount){
  heroTrack.style.width = `${heroPaneCount * 100}%`;
  heroPanes.forEach(pane => {
    const basis = `${100 / heroPaneCount}%`;
    pane.style.width = basis;
    pane.style.flex = `0 0 ${basis}`;
  });
}
const heroGalleryMainImage = document.getElementById("heroGalleryMainImage");
const heroGalleryData = document.getElementById("heroGalleryData");
const heroGalleryFileInput = document.getElementById("heroGalleryFileInput");
const heroGalleryCameraInput = document.getElementById("heroGalleryCameraInput");
const heroGalleryFileBtn = document.getElementById("heroGalleryFileBtn");
const heroGalleryCameraBtn = document.getElementById("heroGalleryCameraBtn");
const heroGalleryUploadStatus = document.getElementById("heroGalleryUploadStatus");
const HERO_GALLERY_TAB_INDEX = Math.max(0, heroPanes.findIndex(pane => pane.querySelector("#heroGalleryMainImage")));
const HERO_GALLERY_AUTO_SLIDE_MS = 5000;
let heroGalleryImages = [];
let heroIndex = 0;
let heroGalleryIndex = 0;
let heroGalleryIntervalId = null;

if (heroGalleryData){
  try {
    const parsed = JSON.parse(heroGalleryData.textContent || "[]");
    if (Array.isArray(parsed)){
      heroGalleryImages = parsed.filter(src => typeof src === "string" && src.trim() !== "");
    }
  } catch (_err) {
    heroGalleryImages = [];
  }
}

if (!heroGalleryImages.length && heroGalleryMainImage?.getAttribute("src")){
  heroGalleryImages = [heroGalleryMainImage.getAttribute("src")];
}

function renderHeroGalleryImage(){
  if (!heroGalleryMainImage) return;
  if (!heroGalleryImages.length){
    heroGalleryMainImage.removeAttribute("src");
    heroGalleryMainImage.classList.add("is-hidden");
    return;
  }
  heroGalleryMainImage.classList.remove("is-hidden");
  heroGalleryMainImage.src = heroGalleryImages[heroGalleryIndex];
}

function stopHeroGalleryAutoSlide(){
  if (heroGalleryIntervalId !== null){
    window.clearInterval(heroGalleryIntervalId);
    heroGalleryIntervalId = null;
  }
}

function startHeroGalleryAutoSlide(){
  stopHeroGalleryAutoSlide();
  if (!heroGalleryMainImage || heroGalleryImages.length <= 1 || heroIndex !== HERO_GALLERY_TAB_INDEX){
    return;
  }
  heroGalleryIntervalId = window.setInterval(() => {
    heroGalleryIndex = (heroGalleryIndex + 1) % heroGalleryImages.length;
    renderHeroGalleryImage();
  }, HERO_GALLERY_AUTO_SLIDE_MS);
}

function setHeroGalleryUploadStatus(message, state){
  if (!heroGalleryUploadStatus) return;
  heroGalleryUploadStatus.textContent = message || "";
  if (state){
    heroGalleryUploadStatus.dataset.state = state;
  } else {
    delete heroGalleryUploadStatus.dataset.state;
  }
}

function addHeroGalleryImage(nextUrl){
  if (typeof nextUrl !== "string" || !nextUrl.trim()) return;
  const cleanUrl = nextUrl.trim();
  if (!heroGalleryImages.includes(cleanUrl)){
    heroGalleryImages.push(cleanUrl);
  }
  if (heroGalleryImages.length === 1){
    heroGalleryIndex = 0;
  }
  renderHeroGalleryImage();
  if (heroIndex === HERO_GALLERY_TAB_INDEX){
    startHeroGalleryAutoSlide();
  }
}

async function uploadHeroGalleryFile(file){
  if (!file) return;
  const formData = new FormData();
  formData.append("image", file);
  setHeroGalleryUploadStatus("Mengunggah gambar...", "loading");
  try {
    const response = await fetchApi("/api/hero-gallery/upload", {
      method: "POST",
      headers: csrfHeaders(),
      body: formData,
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || !payload.ok){
      throw new Error(payload.message || "Upload gambar gagal.");
    }
    addHeroGalleryImage(payload.url || "");
    setHeroGalleryUploadStatus("Upload berhasil.", "success");
  } catch (err){
    const message = err instanceof Error ? err.message : "Upload gambar gagal.";
    setHeroGalleryUploadStatus(message, "error");
  }
}

function bindHeroGalleryUploadButton(button, input){
  if (!button || !input) return;
  button.addEventListener("click", () => input.click());
  input.addEventListener("change", async () => {
    const file = input.files && input.files[0];
    input.value = "";
    if (!file) return;
    await uploadHeroGalleryFile(file);
  });
}

function heroGo(i){
  if (!heroTrack || !heroPaneCount) return;
  heroIndex = Math.max(0, Math.min(heroPaneCount - 1, i));
  const step = 100 / heroPaneCount;
  heroTrack.style.transform = `translateX(-${heroIndex * step}%)`;
  heroTabs.forEach(btn => {
    btn.classList.toggle("active", parseInt(btn.dataset.heroGo, 10) === heroIndex);
  });
  if (heroIndex === HERO_GALLERY_TAB_INDEX){
    startHeroGalleryAutoSlide();
  } else {
    stopHeroGalleryAutoSlide();
  }
}

heroTabs.forEach(btn => {
  btn.addEventListener("click", () => {
    heroGo(parseInt(btn.dataset.heroGo, 10));
  });
});

renderHeroGalleryImage();
bindHeroGalleryUploadButton(heroGalleryFileBtn, heroGalleryFileInput);
bindHeroGalleryUploadButton(heroGalleryCameraBtn, heroGalleryCameraInput);
document.addEventListener("visibilitychange", () => {
  if (document.hidden){
    stopHeroGalleryAutoSlide();
    return;
  }
  if (heroIndex === HERO_GALLERY_TAB_INDEX){
    startHeroGalleryAutoSlide();
  }
});

brandGo("brand1");
heroGo(0);

/* =========================
   LOGIN METHOD TOGGLE
========================= */
function setAssistAlert(id, message, state = ""){
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = message || "";
  if (state){
    el.dataset.state = state;
  } else {
    delete el.dataset.state;
  }
}

function syncLoginAssistAlert(method){
  setAssistAlert(
    "loginAssistAlert",
    method === "phone"
      ? "Siap masuk dengan no telp akun."
      : "Siap masuk dengan email akun."
  );
}

function initLoginToggles(){
  const scopes = Array.from(document.querySelectorAll("[data-login-scope]"));
  scopes.forEach(scope => {
    const methodInput = scope.querySelector("[data-login-method-input]");
    const resetMethodInput = scope.querySelector("[data-reset-method-input]");
    const buttons = Array.from(scope.querySelectorAll("[data-login-method-btn]"));
    const fields = Array.from(scope.querySelectorAll("[data-login-field]"));
    if (!methodInput || !buttons.length || !fields.length) return;

    function syncResetMethod(nextMethod){
      if (!resetMethodInput) return;
      resetMethodInput.value = nextMethod === "phone" ? "whatsapp_otp" : "email_link";
    }

    function setMethod(method){
      const nextMethod = method === "phone" ? "phone" : "email";
      methodInput.value = nextMethod;
      syncResetMethod(nextMethod);
      buttons.forEach(btn => {
        const active = btn.dataset.loginMethodBtn === nextMethod;
        btn.classList.toggle("active", active);
        btn.setAttribute("aria-pressed", active ? "true" : "false");
      });
      fields.forEach(field => {
        const show = field.dataset.loginField === nextMethod;
        field.classList.toggle("is-hidden", !show);
        field.querySelectorAll("input").forEach(input => {
          input.disabled = !show;
          input.required = show;
        });
      });
      if (scope.id === "form-emp"){
        syncLoginAssistAlert(nextMethod);
      }
    }

    buttons.forEach(btn => {
      btn.addEventListener("click", () => setMethod(btn.dataset.loginMethodBtn));
    });

    setMethod(methodInput.value || "email");
  });
}

function getLoginMethod(formId){
  const form = document.getElementById(formId);
  return form?.querySelector("[data-login-method-input]")?.value || "email";
}

initLoginToggles();

function applyPrimaryKeyMode(mode){
  const scopes = Array.from(document.querySelectorAll("[data-login-scope]"));
  const nextMode = mode === "email" || mode === "phone" ? mode : "both";
  scopes.forEach(scope => {
    const methodInput = scope.querySelector("[data-login-method-input]");
    const resetMethodInput = scope.querySelector("[data-reset-method-input]");
    const switchWrap = scope.querySelector(".login-switch");
    const buttons = Array.from(scope.querySelectorAll("[data-login-method-btn]"));
    const fields = Array.from(scope.querySelectorAll("[data-login-field]"));
    if (!methodInput || !fields.length) return;

    if (nextMode === "both"){
      if (switchWrap) switchWrap.classList.remove("is-hidden");
      const current = methodInput.value || "email";
      methodInput.value = current === "phone" ? "phone" : "email";
    } else {
      if (switchWrap) switchWrap.classList.add("is-hidden");
      methodInput.value = nextMode;
    }

    if (resetMethodInput){
      resetMethodInput.value = methodInput.value === "phone" ? "whatsapp_otp" : "email_link";
    }

    const showMethod = methodInput.value;
    buttons.forEach(btn => {
      const active = btn.dataset.loginMethodBtn === showMethod;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    fields.forEach(field => {
      const show = field.dataset.loginField === showMethod;
      field.classList.toggle("is-hidden", !show);
      field.querySelectorAll("input").forEach(input => {
        input.disabled = !show;
        input.required = show;
      });
    });
    if (scope.id === "form-emp"){
      syncLoginAssistAlert(showMethod);
    }
  });
}

/* =========================
   SELFIE INDICATOR
========================= */
const selfieInput = document.getElementById("suSelfie");
if (selfieInput){
  const selfieWrap = selfieInput.closest(".selfie-pick");
  const updateSelfieIndicator = () => {
    const hasFile = Boolean(selfieInput.files && selfieInput.files.length);
    if (selfieWrap) selfieWrap.classList.toggle("has-file", hasFile);
    if (!hasFile){
      setAssistAlert("signupAssistAlert", "Selfie belum diterima.");
      return;
    }
    const file = selfieInput.files[0];
    if (file.type && !file.type.toLowerCase().startsWith("image/")){
      setAssistAlert("signupAssistAlert", "File selfie harus berupa gambar.", "err");
      return;
    }
    setAssistAlert("signupAssistAlert", "Foto selfie sudah diterima.", "ok");
  };
  selfieInput.addEventListener("change", updateSelfieIndicator);
  updateSelfieIndicator();
}

/* =========================
   PASSWORD TOGGLES
========================= */
function togglePass(inputId, btnId){
  const input = document.getElementById(inputId);
  const btn = document.getElementById(btnId);
  if(!input || !btn) return;

  const eyeOpen = '<svg class="eye" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M12 5c-4.5 0-8.4 2.9-10 7 1.6 4.1 5.5 7 10 7s8.4-2.9 10-7c-1.6-4.1-5.5-7-10-7Zm0 12a5 5 0 1 1 0-10 5 5 0 0 1 0 10Zm0-2.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z" fill="currentColor" opacity="0.85"/></svg>';
  const eyeClosed = '<svg class="eye" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="m4.2 3 16 16-1.2 1.2-2.3-2.3A12.2 12.2 0 0 1 12 19c-4.5 0-8.4-2.9-10-7a12.7 12.7 0 0 1 3.5-4.9L3 4.2 4.2 3Zm3.2 4.4a10.7 10.7 0 0 0-2.6 3.6c1.4 3.3 4.6 5.5 8.2 5.5 1 0 2-.2 2.8-.5l-2-2A5 5 0 0 1 9.9 10l-2.5-2.6Zm5 1.3 3.9 4A2.5 2.5 0 0 0 12 12.5c0-.6.2-1.2.4-1.8Zm5-2.1 1.6 1.6c.7.9 1.2 1.8 1.6 2.8-1.6 4.1-5.5 7-10 7-.7 0-1.4-.1-2-.2l-1.4-1.4c1 .4 2 .6 3.4.6 3.6 0 6.8-2.2 8.2-5.5a10.7 10.7 0 0 0-1.4-2.3l-.8-.8c-.5-.5-1-.9-1.6-1.2Z" fill="currentColor" opacity="0.85"/></svg>';

  function render(show){
    btn.innerHTML = show ? eyeClosed : eyeOpen;
    btn.setAttribute("aria-label", show ? "Sembunyikan password" : "Lihat password");
  }

  render(false);
  btn.addEventListener("click", () => {
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    render(show);
  });
}
togglePass("empPass","toggleEmpPass");

/* =========================
   TOAST HELPERS
========================= */
function toast(el, msg, type){
  el.classList.remove("ok","err","show");
  el.textContent = msg;
  el.classList.add("show", type === "ok" ? "ok" : "err");
}

function setBusy(form, on){
  form.querySelectorAll("button").forEach(btn => {
    btn.disabled = on;
  });
  form.setAttribute("aria-busy", on ? "true" : "false");
}

let tenantRequestReturnTimer = null;

async function postJSON(url, payload){
  const res = await fetch(url, {
    method: "POST",
    headers: csrfJsonHeaders(),
    body: JSON.stringify(payload || {})
  });

  let data = {};
  try { data = await res.json(); } catch (e) { data = {}; }

  const ok = res.ok && data.ok !== false;
  return {
    ok,
    message: data.message || (ok ? "Berhasil." : "Gagal."),
    next: data.next_url || data.next || null
  };
}

/* =========================
   FORM HANDLERS
========================= */
function bindForm(formId, toastId, buildPayload, endpoint){
  const form = document.getElementById(formId);
  const toastEl = document.getElementById(toastId);
  if(!form || !toastEl) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = buildPayload();
    if(!payload) return;

    setBusy(form, true);
    try{
      const result = await postJSON(endpoint, payload);
      if (formId === "form-emp"){
        setAssistAlert("loginAssistAlert", result.message, result.ok ? "ok" : "err");
      }
      if (formId === "form-tenant"){
        setAssistAlert("tenantAssistAlert", result.message, result.ok ? "ok" : "err");
        if (result.ok) {
          form.reset();
          if (tenantRequestReturnTimer) clearTimeout(tenantRequestReturnTimer);
          tenantRequestReturnTimer = setTimeout(() => {
            go(0);
            const successMessage = "Permintaan pendaftaran Akun Bisnis berhasil. Silakan menunggu persetujuan.";
            setAssistAlert("loginAssistAlert", successMessage, "ok");
            toast(document.getElementById("toast-emp"), successMessage, "ok");
          }, 5000);
        }
      }
      toast(toastEl, result.message, result.ok ? "ok" : "err");
      if(result.ok && result.next){
        setTimeout(() => { window.location.href = result.next; }, 350);
      }
    }catch(err){
      if (formId === "form-emp"){
        setAssistAlert("loginAssistAlert", "Terjadi masalah jaringan saat login.", "err");
      }
      toast(toastEl, "Terjadi masalah jaringan.", "err");
    }finally{
      setBusy(form, false);
    }
  });
}

function getValue(id){ return (document.getElementById(id)?.value || "").trim(); }

bindForm(
  "form-emp",
  "toast-emp",
  () => {
    const method = getLoginMethod("form-emp");
    const identifier = method === "phone" ? getValue("empPhone") : getValue("empEmail");
    const pw = getValue("empPass");
    if(!identifier || !pw){
      const msg = method === "phone"
        ? "Isi nomor telp dan password dulu."
        : "Isi email dan password dulu.";
      setAssistAlert("loginAssistAlert", msg, "err");
      toast(document.getElementById("toast-emp"), msg, "err");
      return null;
    }
    setAssistAlert("loginAssistAlert", "Memeriksa akun.", "busy");
    return { identifier, login_type: method, password: pw, theme: currentTheme() };
  },
  "/api/auth/login"
);

function bindSignupMultipart(){
  const form = document.getElementById("form-signup");
  const toastEl = document.getElementById("toast-signup");
  if (!form || !toastEl) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const method = getLoginMethod("form-signup");
    const companyCode = getValue("companyCode").toUpperCase().replace(/[^A-Z0-9]/g, "");
    const inv = getValue("inviteCode");
    const identifier = method === "phone" ? getValue("suPhone") : getValue("suEmail");
    const p1 = getValue("suPass");
    const p2 = getValue("suPass2");
    const selfieInput = document.getElementById("suSelfie");
    const selfieFile = selfieInput?.files?.[0];

    if(!companyCode){
      setAssistAlert("signupAssistAlert", "Kode perusahaan wajib diisi.", "err");
      toast(toastEl, "Kode perusahaan wajib.", "err");
      return;
    }
    if(!inv){
      setAssistAlert("signupAssistAlert", "Kode undangan wajib diisi.", "err");
      toast(toastEl, "Kode undangan wajib.", "err");
      return;
    }
    if(!identifier){
      const msg = method === "phone"
        ? "No telp wajib diisi."
        : "Email wajib diisi.";
      setAssistAlert("signupAssistAlert", msg, "err");
      toast(toastEl, msg, "err");
      return;
    }
    if(p1.length < 6){
      setAssistAlert("signupAssistAlert", "Password minimal 6 karakter.", "err");
      toast(toastEl, "Password minimal 6 karakter.", "err");
      return;
    }
    if(p1 !== p2){
      setAssistAlert("signupAssistAlert", "Password tidak sama.", "err");
      toast(toastEl, "Password tidak sama.", "err");
      return;
    }
    if(!selfieFile){
      setAssistAlert("signupAssistAlert", "Selfie wajib untuk daftar.", "err");
      toast(toastEl, "Selfie wajib untuk daftar.", "err");
      return;
    }
    setAssistAlert("signupAssistAlert", "Foto selfie siap dikirim.", "ok");

    const formData = new FormData();
    formData.append("company_code", companyCode);
    formData.append("invite_code", inv);
    formData.append("login_type", method);
    formData.append("identifier", identifier);
    if (method === "email") {
      formData.append("email", identifier);
    } else {
      formData.append("phone", identifier);
    }
    formData.append("password", p1);
    formData.append("password2", p2);
    formData.append("theme", currentTheme());
    formData.append("selfie", selfieFile);

    setBusy(form, true);
    try{
      setAssistAlert("signupAssistAlert", "Mengirim data register dan foto selfie.", "busy");
      const res = await fetch("/api/auth/signup", {
        method: "POST",
        body: formData,
      });
      let data = {};
      try { data = await res.json(); } catch (err) { data = {}; }
      const ok = res.ok && data.ok !== false;
      toast(toastEl, data.message || (ok ? "Berhasil." : "Gagal."), ok ? "ok" : "err");
      if (ok) {
        setAssistAlert("signupAssistAlert", "Foto selfie berhasil disimpan. Akun berhasil dibuat.", "ok");
        form.reset();
        const signupSelfieWrap = document.getElementById("suSelfie")?.closest(".selfie-pick");
        if (signupSelfieWrap) signupSelfieWrap.classList.remove("has-file");
        // Otomatis kembali ke halaman login setelah 2 detik
        setTimeout(() => {
          go(0); // Kembali ke form login (index 0)
        }, 2000);
      } else {
        setAssistAlert("signupAssistAlert", data.message || "Register gagal.", "err");
      }
    }catch(err){
      setAssistAlert("signupAssistAlert", "Terjadi masalah jaringan saat register.", "err");
      toast(toastEl, "Terjadi masalah jaringan.", "err");
    }finally{
      setBusy(form, false);
    }
  });
}

bindForm(
  "form-forgot",
  "toast-forgot",
  () => {
    const loginType = getLoginMethod("form-forgot");
    const identifier = loginType === "phone" ? getValue("fpPhone") : getValue("fpEmail");
    const resetMethod = document.getElementById("fpMethod")?.value || "whatsapp_otp";
    if(!identifier){
      const msg = loginType === "phone"
        ? "No telp wajib diisi."
        : "Email wajib diisi.";
      toast(document.getElementById("toast-forgot"), msg, "err");
      return null;
    }
    return { identifier, login_type: loginType, method: resetMethod, theme: currentTheme() };
  },
  "/api/auth/forgot"
);

bindForm(
  "form-tenant",
  "toast-tenant",
  () => {
    const payload = {
      company_name: getValue("tenantCompanyInline"),
      organization_type: getValue("tenantOrgTypeInline"),
      estimated_employees: getValue("tenantEmployeesInline"),
      estimated_branches: getValue("tenantBranchesInline"),
      contact_name: getValue("tenantContactInline"),
      contact_email: getValue("tenantEmailInline"),
      contact_phone: getValue("tenantPhoneInline"),
      needs_guard_tour: document.getElementById("tenantGuardTourInline")?.checked || false,
      notes: getValue("tenantNotesInline"),
      theme: currentTheme(),
    };
    if (!payload.company_name || !payload.contact_name || !payload.contact_email || !payload.contact_phone){
      const msg = "Nama organisasi, PIC, email, dan WhatsApp wajib diisi.";
      setAssistAlert("tenantAssistAlert", msg, "err");
      toast(document.getElementById("toast-tenant"), msg, "err");
      return null;
    }
    setAssistAlert("tenantAssistAlert", "Mengirim permintaan akun bisnis.", "busy");
    return payload;
  },
  "/api/tenant/register"
);

function syncTenantBranchField(){
  const orgSelect = document.querySelector("[data-tenant-org-type-inline]");
  const branchWrap = document.querySelector("[data-tenant-branch-wrap-inline]");
  const branchInput = document.querySelector("[data-tenant-branch-input-inline]");
  if (!orgSelect || !branchWrap || !branchInput) return;
  const show = orgSelect.value === "multi_branch";
  branchWrap.classList.toggle("is-hidden", !show);
  branchInput.disabled = !show;
  if (!show) branchInput.value = "";
}
document.querySelector("[data-tenant-org-type-inline]")?.addEventListener("change", syncTenantBranchField);
syncTenantBranchField();

bindSignupMultipart();

// Default view: employee login
go(0);

/* =========================
   RANDOM DECOR CIRCLES (each load)
========================= */
function randomizeCircles(){
  if (circlesLocked) return;
  const wrap = document.querySelector(".decor-circles");
  if(!wrap) return;
  const w = wrap.clientWidth;
  const h = wrap.clientHeight;
  if(!w || !h) return;

  const el = wrap.querySelector(".circle");
  if(!el) return;
  const size = el.offsetWidth || 0;
  const rand = (min, max) => min + Math.random() * (max - min);
  const edgeBand = [
    () => ({ x: rand(size * -0.76, size * -0.60), y: rand(size * -0.34, h - size * 0.24) }),
    () => ({ x: rand(w - size * 0.40, w - size * 0.24), y: rand(size * -0.34, h - size * 0.24) }),
    () => ({ x: rand(size * -0.34, w - size * 0.24), y: rand(size * -0.76, size * -0.60) }),
    () => ({ x: rand(size * -0.34, w - size * 0.24), y: rand(h - size * 0.40, h - size * 0.24) }),
  ];
  const point = edgeBand[Math.floor(Math.random() * edgeBand.length)]();
  const x = Math.round(point.x);
  const y = Math.round(point.y);
  requestAnimationFrame(() => {
    el.style.left = `${x}px`;
    el.style.top = `${y}px`;
    el.style.right = "auto";
    el.style.bottom = "auto";
  });
}

window.addEventListener("load", () => {
  randomizeCircles();
  animateCircle();
  moveAuthCircles();
});

function animateCircle(){
  const el = document.querySelector(".decor-circles .circle");
  if(!el) return;
  el.classList.remove("animate");
  void el.offsetWidth;
  el.classList.add("animate");
}

function moveAuthCircles(){
  if (circlesLocked) return;
  const wrap = document.querySelector(".brand-circles");
  if(!wrap) return;
  const w = wrap.clientWidth;
  const h = wrap.clientHeight;
  if(!w || !h) return;

  wrap.querySelectorAll(".brand-circle").forEach(el => {
    const size = el.offsetWidth || 0;
    const minX = -0.2 * w;
    const maxX = w - size * 0.2;
    const minY = -0.2 * h;
    const maxY = h - size * 0.2;
    const x = Math.round(minX + Math.random() * (maxX - minX));
    const y = Math.round(minY + Math.random() * (maxY - minY));
    el.style.left = `${x}px`;
    el.style.top = `${y}px`;
  });
}
