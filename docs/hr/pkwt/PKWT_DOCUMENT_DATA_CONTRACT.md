# PKWT Document Data Contract

Renderer menerima tiga object: `employee`, `assignment`, dan `contract`. Employee/Assignment dibaca live lalu disimpan sebagai `document_snapshot_json` ketika surat dibuat. Tanggal terbilang dihasilkan dari ISO date oleh formatter Bahasa Indonesia. Template berada di `templates/documents/pkwt_contract.html`; klausul legal wajib direview legal.
