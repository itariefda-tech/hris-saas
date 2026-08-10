---
title: "PKWT Document Data Contract"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/pkwt.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# PKWT Document Data Contract

Renderer menerima tiga object: `employee`, `assignment`, dan `contract`. Employee/Assignment dibaca live lalu disimpan sebagai `document_snapshot_json` ketika surat dibuat. Tanggal terbilang dihasilkan dari ISO date oleh formatter Bahasa Indonesia. Template berada di `templates/documents/pkwt_contract.html`; klausul legal wajib direview legal.
