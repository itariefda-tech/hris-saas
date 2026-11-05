import json
from pathlib import Path

import pytest

from services.pkwt_pdf import PKWTPDFError, build_pkwt_pdf, parse_wage_amount


def _context():
    return {
        "employee": {
            "name": "Employee Sintetis",
            "id_card_number": "ID-SYNTH-001",
            "address": "Alamat Contoh 1",
        },
        "assignment": {"site": "Site Contoh", "position": "Security Officer"},
        "contract": {
            "contract_number": "PKWT-SYNTH-001",
            "agreement_date": "2026-08-26",
            "start_date": "2026-08-27",
            "end_date": "2026-11-30",
        },
    }


def test_parse_wage_amount_requires_positive_whole_rupiah():
    assert parse_wage_amount("5886853") == 5_886_853
    for invalid in (None, "", "0", "-1", "5.886.853", "1.5", "9" * 13):
        with pytest.raises(PKWTPDFError, match="PKWT_WAGE_AMOUNT_INVALID"):
            parse_wage_amount(invalid)


def test_build_pkwt_pdf_fills_contract_values_and_records_manual_wage():
    pdf, snapshot = build_pkwt_pdf(_context(), "5886853")

    assert pdf.startswith(b"%PDF-")
    assert len(pdf) > 20_000
    assert snapshot["wage_amount"] == 5_886_853
    assert snapshot["wage_amount_idr"] == "Rp 5.886.853"
    assert snapshot["wage_amount_words"] == (
        "Lima Juta Delapan Ratus Delapan Puluh Enam Ribu "
        "Delapan Ratus Lima Puluh Tiga"
    )
    assert snapshot["template_version"] == "PKWT_2026"


def test_packaged_template_excludes_reference_employee_personal_data():
    path = Path(__file__).resolve().parents[1] / "templates" / "documents" / "pkwt_2026_template.json"
    source = path.read_text(encoding="utf-8")

    assert "Doni Aprizal" not in source
    assert "3275050504830027" not in source
    assert "Bojong Rawalumbu RT 006/003" not in source
    assert "5.886.853" not in source
    assert "[[EMPLOYEE_NAME]]" in source
    assert "[[WAGE_AMOUNT]]" in source
    assert json.loads(source)["version"] == "PKWT_2026"


def test_build_pkwt_pdf_fails_closed_for_incomplete_contract_context():
    context = _context()
    context["contract"]["contract_number"] = ""

    with pytest.raises(PKWTPDFError, match="PKWT_DOCUMENT_DATA_INCOMPLETE"):
        build_pkwt_pdf(context, "5000000")


def test_incomplete_pdf_context_reports_specific_missing_fields():
    context = _context()
    context["employee"]["id_card_number"] = ""
    context["contract"]["end_date"] = ""

    with pytest.raises(PKWTPDFError) as exc:
        build_pkwt_pdf(context, "5000000")

    assert exc.value.code == "PKWT_DOCUMENT_DATA_INCOMPLETE"
    assert exc.value.missing == ["Nomor KTP Employee", "Tanggal akhir PKWT"]


def test_build_pkwt_pdf_produces_aligned_eight_page_layout():
    import io
    import pypdf

    pdf, snapshot = build_pkwt_pdf(_context(), "5886853")
    reader = pypdf.PdfReader(io.BytesIO(pdf))

    assert len(reader.pages) == 8, f"Expected 8 pages matching reference DOCX/PDF, got {len(reader.pages)}"

    page1_text = reader.pages[0].extract_text()
    assert "PERJANJIAN KERJA WAKTU TERTENTU" in page1_text
    assert "PKWT-SYNTH-001" in page1_text
    assert "Employee Sintetis" in page1_text
    assert "ID-SYNTH-001" in page1_text
    assert "MENERANGKAN TERLEBIH DAHULU" in page1_text
    assert "1. Bahwa pekerjaan" in page1_text
    assert "Pasal 1" in page1_text
    assert "JANGKA WAKTU" in page1_text

    page8_text = reader.pages[7].extract_text()
    assert "PASAL 18" in page8_text
    assert "P E N U T U P" in page8_text
    assert "Ditanda tangani di" in page8_text
    assert "PIHAK PERTAMA" in page8_text
    assert "PIHAK KEDUA" in page8_text
    assert "Alkahfi Leonardi" in page8_text
    assert "Employee Sintetis" in page8_text
    assert "HR Manager" in page8_text

    # Verify exact reference 2 page boundaries
    assert "Pihak Pengguna Jasa" in reader.pages[0].extract_text()
    assert "memberikan ganti rugi." in reader.pages[1].extract_text()
    assert "dapat diterima oleh perusahaan." in reader.pages[2].extract_text()
    assert "kepentingan manajemen perusahaan." in reader.pages[3].extract_text()
    assert "pengguna jasa layanan;" in reader.pages[4].extract_text()
    assert "Menyalahgunakan barang-barang" in reader.pages[5].extract_text()
    assert "atas perintah atasanya." in reader.pages[5].extract_text()
    assert "dapat dilaksanakan." in reader.pages[6].extract_text()

    # Verify footers on pages
    for page in reader.pages:
        txt = page.extract_text()
        assert "Perjanjian Kerja Waktu Tertentu" in txt
        assert "PT . Group Mitra Indonesia" in txt
