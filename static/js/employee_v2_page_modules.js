(function(){
  const pageModules = {
    attendance: ["attendance", "attendance_check", "attendance_selfie_bank", "attendance_selfie", "attendance_permission", "attendance_report", "selfie"],
    patrol: ["emergency", "patrol", "patrol_gate", "patrol_incident", "patrol_evidence"],
    guardtur: ["guardtur", "guardtur_map", "guardtur_scanner", "guardtur_report", "guardtur_setup"],
    personal: ["personal", "personal_documents", "personal_hr", "personal_payroll", "personal_settings"],
  };

  function resolveModule(pageKey){
    return Object.entries(pageModules).find(([, pages]) => pages.includes(pageKey))?.[0] || "general";
  }

  function markModule(){
    const root = document.querySelector("[data-v2-page]");
    if (!root) return;
    const pageKey = root.dataset.v2Page || "general";
    const moduleName = resolveModule(pageKey);
    root.dataset.v2Module = moduleName;
    document.body.dataset.v2Module = moduleName;
  }

  window.EmployeeV2ModuleRegistry = {
    pageModules,
    resolveModule,
    markModule,
  };

  markModule();
  window.addEventListener("employeev2:after-init", markModule);
})();
