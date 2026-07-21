# PKWT Data Mapping

| XLSX | Canonical source | Document |
|---|---|---|
| NIK, Nama | Employee | snapshot saat generate |
| Alamat, No KTP | Employee profile/address | snapshot saat generate |
| Project, Jabatan, Penempatan | Assignment -> Client/Site | snapshot saat generate |
| Awal/Akhir, Tgl Perjanjian, PKWT Ke-, No Surat, Status | `employee_contracts` PKWT | snapshot saat generate |
| Terbilang | formatter Bahasa Indonesia | generated, tidak disimpan manual |

Import hanya mencocokkan NIK dan Assignment existing; tidak membuat Employee atau Assignment.
