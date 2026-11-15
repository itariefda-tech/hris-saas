"""PDF Report Generator for HRIS SaaS recap tables (Assignment, PKWT, Logistics).

Provides a clean, executive-styled tabular report with dynamic column selection,
metadata banners, automatic column width weighting, and NumberedCanvas page numbering.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _fmt_date(val: Any) -> str:
    """Format YYYY-MM-DD into DD/MM/YYYY."""
    if not val:
        return "-"
    s = str(val).strip()
    parts = s.split("-")
    if len(parts) == 3 and len(parts[0]) == 4:
        return f"{parts[2]}/{parts[1]}/{parts[0]}"
    return s


def _fmt_money(val: Any) -> str:
    """Format integer/float to Indonesian Rupiah string."""
    try:
        num = int(round(float(val or 0)))
        return f"Rp {num:,}".replace(",", ".")
    except (ValueError, TypeError):
        return "-"


ASSIGNMENT_COLUMNS: dict[str, dict[str, Any]] = {
    "no": {"key": "no", "label": "No", "weight": 0.35, "align": "CENTER"},
    "name": {"key": "name", "label": "Nama Employee", "weight": 1.5, "align": "LEFT"},
    "nip": {"key": "nip", "label": "NIP", "weight": 0.85, "align": "CENTER"},
    "period": {"key": "period", "label": "Periode", "weight": 1.25, "align": "CENTER"},
    "position": {"key": "position", "label": "Jabatan", "weight": 1.1, "align": "LEFT"},
    "client": {"key": "client", "label": "Client", "weight": 0.95, "align": "LEFT"},
    "site": {"key": "site", "label": "Project / Site", "weight": 1.25, "align": "LEFT"},
    "status": {"key": "status", "label": "Status", "weight": 0.75, "align": "CENTER"},
}

PKWT_COLUMNS: dict[str, dict[str, Any]] = {
    "no": {"key": "no", "label": "No", "weight": 0.35, "align": "CENTER"},
    "name": {"key": "name", "label": "Nama Employee", "weight": 1.4, "align": "LEFT"},
    "nik": {"key": "nik", "label": "NIK", "weight": 0.85, "align": "CENTER"},
    "site": {"key": "site", "label": "Project / Site", "weight": 1.2, "align": "LEFT"},
    "position": {"key": "position", "label": "Jabatan", "weight": 1.1, "align": "LEFT"},
    "period": {"key": "period", "label": "Periode PKWT", "weight": 1.25, "align": "CENTER"},
    "contract": {"key": "contract", "label": "No. Surat", "weight": 1.15, "align": "LEFT"},
    "history": {"key": "history", "label": "Riwayat PKWT", "weight": 1.05, "align": "LEFT"},
    "status": {"key": "status", "label": "Status", "weight": 0.75, "align": "CENTER"},
    "remaining": {"key": "remaining", "label": "Sisa Hari", "weight": 0.65, "align": "CENTER"},
    "document": {"key": "document", "label": "Dokumen", "weight": 0.75, "align": "CENTER"},
}

LOGISTICS_COLUMNS: dict[str, dict[str, Any]] = {
    "no": {"key": "no", "label": "No", "weight": 0.35, "align": "CENTER"},
    "name": {"key": "name", "label": "Nama Employee", "weight": 1.4, "align": "LEFT"},
    "nik": {"key": "nik", "label": "NIK", "weight": 0.85, "align": "CENTER"},
    "site": {"key": "site", "label": "Project / Site", "weight": 1.2, "align": "LEFT"},
    "position": {"key": "position", "label": "Jabatan", "weight": 1.05, "align": "LEFT"},
    "date": {"key": "date", "label": "Tanggal Form", "weight": 0.85, "align": "CENTER"},
    "total_fee": {"key": "total_fee", "label": "Total Biaya (DP)", "weight": 1.15, "align": "RIGHT"},
    "remaining_balance": {"key": "remaining_balance", "label": "Sisa Piutang (Cicilan)", "weight": 1.2, "align": "RIGHT"},
    "status": {"key": "status", "label": "Status Logistik", "weight": 0.85, "align": "CENTER"},
    "induction": {"key": "induction", "label": "Induksi", "weight": 0.75, "align": "CENTER"},
}


def build_assignment_data_rows(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert raw assignment records into structured table row dictionaries."""
    rows = []
    for idx, item in enumerate(raw_items, 1):
        s_date = _fmt_date(item.get("start_date"))
        e_date = _fmt_date(item.get("end_date"))
        if s_date != "-" and e_date != "-":
            period_str = f"{s_date} - {e_date}"
        elif s_date != "-":
            period_str = f"Mulai {s_date}"
        else:
            period_str = "-"

        rows.append({
            "no": str(idx),
            "name": str(item.get("employee_name") or item.get("employee_email") or "-"),
            "nip": str(item.get("employee_number") or "-"),
            "period": period_str,
            "position": str(item.get("job_title") or "-"),
            "client": str(item.get("client_name") or "-"),
            "site": str(item.get("site_name") or "-"),
            "status": str(item.get("status") or "ACTIVE"),
        })
    return rows


def build_pkwt_data_rows(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert raw PKWT contract records into structured table row dictionaries."""
    rows = []
    for idx, item in enumerate(raw_items, 1):
        emp = item.get("employee") or {}
        assign = item.get("assignment") or {}
        s_date = _fmt_date(item.get("start_date"))
        e_date = _fmt_date(item.get("end_date"))
        if s_date != "-" and e_date != "-":
            period_str = f"{s_date} - {e_date}"
        elif s_date != "-":
            period_str = f"Mulai {s_date}"
        else:
            period_str = "-"

        hist = item.get("employee_pkwt_history") or {}
        hist_label = hist.get("contract_label") or hist.get("sequence_label") or "-"

        rem_days = item.get("remaining_days")
        if rem_days is not None:
            rem_str = f"{rem_days} hari" if rem_days > 0 else ("0 hari" if rem_days == 0 else "Lewat")
        else:
            rem_str = "-"

        rows.append({
            "no": str(idx),
            "name": str(emp.get("name") or "-"),
            "nik": str(emp.get("nik") or emp.get("ktp_number") or "-"),
            "site": str(assign.get("site") or "-"),
            "position": str(assign.get("position") or "-"),
            "period": period_str,
            "contract": str(item.get("contract_number") or "-"),
            "history": str(hist_label),
            "status": str(item.get("contract_status") or "-"),
            "remaining": rem_str,
            "document": str(item.get("document_status") or "-"),
        })
    return rows


def build_logistics_data_rows(raw_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert raw onboarding logistics checklists into structured table row dictionaries."""
    rows = []
    for idx, item in enumerate(raw_items, 1):
        emp_name = str(item.get("employee_name") or item.get("candidate_name") or "-")
        emp_nik = str(item.get("employee_nik") or "-")
        site_name = str(item.get("site_name") or item.get("project_name") or "-")
        pos_name = str(item.get("position_name") or "-")
        form_date = _fmt_date(item.get("form_date"))

        tot_fee = _fmt_money(item.get("total_fee"))
        dp_fee = _fmt_money(item.get("down_payment"))
        fee_str = f"{tot_fee} (DP: {dp_fee})"

        rem_bal = _fmt_money(item.get("remaining_balance"))
        inst_cnt = item.get("installment_count")
        inst_amt = _fmt_money(item.get("monthly_installment"))
        if inst_cnt:
            bal_str = f"{rem_bal} ({inst_cnt}x @ {inst_amt})"
        else:
            bal_str = rem_bal

        comp_status = str(item.get("completeness_status") or "-")
        induct = "SUDAH" if item.get("operational_induction_passed") else "BELUM"

        rows.append({
            "no": str(idx),
            "name": emp_name,
            "nik": emp_nik,
            "site": site_name,
            "position": pos_name,
            "date": form_date,
            "total_fee": fee_str,
            "remaining_balance": bal_str,
            "status": comp_status,
            "induction": induct,
        })
    return rows


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and draw total page counts and footers."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def draw_page_decorations(self, page_count: int) -> None:
        self.saveState()
        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#64748b"))

        page_w = self._pagesize[0] if hasattr(self, "_pagesize") else landscape(A4)[0]

        # Footer line
        self.setStrokeColor(colors.HexColor("#e2e8f0"))
        self.setLineWidth(0.6)
        self.line(12 * mm, 11 * mm, page_w - 12 * mm, 11 * mm)

        # Left footer: System & Confidentiality
        self.drawString(
            12 * mm,
            7.5 * mm,
            "HRIS SaaS  |  Dokumen Resmi Operasional Internal (Confidential)",
        )

        # Right footer: Page X of Y
        page_str = f"Halaman {self._pageNumber} dari {page_count}"
        self.drawRightString(page_w - 12 * mm, 7.5 * mm, page_str)
        self.restoreState()


def render_recap_pdf(
    *,
    title: str,
    subtitle: str = "",
    company_name: str = "PT. GRUP MITRA INDONESIA",
    logo_path: str | Path | None = None,
    filters_info: list[tuple[str, str]] | None = None,
    columns: list[dict[str, Any]],
    data_rows: list[dict[str, Any]],
    user_name: str = "Admin",
) -> bytes:
    """Generate an executive-styled PDF report table from filtered data and selected columns."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
    )

    usable_width = landscape(A4)[0] - 24 * mm  # ~273 mm = ~774 pt

    styles = getSampleStyleSheet()

    header_title_style = ParagraphStyle(
        "HeaderTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=14.5,
        textColor=colors.HexColor("#0f172a"),
    )
    header_subtitle_style = ParagraphStyle(
        "HeaderSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=10.5,
        textColor=colors.HexColor("#475569"),
    )
    company_name_style = ParagraphStyle(
        "CompanyName",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=11.5,
        textColor=colors.HexColor("#1d4ed8"),
        alignment=TA_RIGHT,
    )
    company_sub_style = ParagraphStyle(
        "CompanySub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.2,
        leading=9.5,
        textColor=colors.HexColor("#64748b"),
        alignment=TA_RIGHT,
    )

    filter_val_style = ParagraphStyle(
        "FilterVal",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.2,
        leading=9.2,
        textColor=colors.HexColor("#0f172a"),
    )

    col_header_style = ParagraphStyle(
        "ColHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.2,
        leading=9.2,
        textColor=colors.white,
        alignment=TA_CENTER,
    )
    cell_left_style = ParagraphStyle(
        "CellLeft",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#1e293b"),
        alignment=TA_LEFT,
    )
    cell_center_style = ParagraphStyle(
        "CellCenter",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#1e293b"),
        alignment=TA_CENTER,
    )
    cell_right_style = ParagraphStyle(
        "CellRight",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#1e293b"),
        alignment=TA_RIGHT,
    )

    elements: list[Any] = []

    # 1. Top Header Row
    print_time_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    top_left_content = [
        Paragraph(title.upper(), header_title_style),
        Spacer(1, 1.2 * mm),
        Paragraph(subtitle or f"Laporan Rekapitulasi Data Terintegrasi  ·  Dicetak oleh: {user_name} ({print_time_str})", header_subtitle_style),
    ]
    top_right_content = [
        Paragraph(company_name.upper(), company_name_style),
        Spacer(1, 1 * mm),
        Paragraph("Operational Workforce & HR Management System", company_sub_style),
    ]

    header_table = Table(
        [[top_left_content, top_right_content]],
        colWidths=[usable_width * 0.65, usable_width * 0.35],
    )
    header_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    elements.append(header_table)
    elements.append(Spacer(1, 2.5 * mm))

    # 2. Filter & Metadata Summary Box
    filters = list(filters_info or [])
    filters.append(("Waktu Cetak", print_time_str))
    filters.append(("Total Data", f"{len(data_rows)} Baris"))

    chunk_size = 4
    filter_cells = []
    for i in range(0, len(filters), chunk_size):
        chunk = filters[i:i + chunk_size]
        row_cells = []
        for lbl, val in chunk:
            p = Paragraph(f"<b>{lbl}:</b> {val or '-'}", filter_val_style)
            row_cells.append(p)
        while len(row_cells) < chunk_size:
            row_cells.append(Paragraph("", filter_val_style))
        filter_cells.append(row_cells)

    filter_box_col_w = usable_width / chunk_size
    filter_box = Table(filter_cells, colWidths=[filter_box_col_w] * chunk_size)
    filter_box.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#cbd5e1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#f1f5f9")),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )
    elements.append(filter_box)
    elements.append(Spacer(1, 3 * mm))

    # 3. Main Data Table with Selected Columns
    if not columns:
        columns = [{"key": "no", "label": "No", "weight": 0.5, "align": "CENTER"}]

    total_weight = sum(col.get("weight", 1.0) for col in columns)
    col_widths = [(col.get("weight", 1.0) / total_weight) * usable_width for col in columns]

    header_row = [
        Paragraph(col.get("label", "").upper(), col_header_style)
        for col in columns
    ]

    table_data = [header_row]

    if not data_rows:
        empty_p = Paragraph("<i>Tidak ada data yang sesuai dengan kriteria filter yang dipilih.</i>", cell_center_style)
        empty_row = [empty_p] + [""] * (len(columns) - 1)
        table_data.append(empty_row)
    else:
        for idx, row_dict in enumerate(data_rows, 1):
            row_cells = []
            for col in columns:
                key = col.get("key", "")
                align = col.get("align", "LEFT").upper()
                val = row_dict.get(key)
                if val is None or val == "":
                    val = "-"
                val_str = str(val)

                if align == "CENTER":
                    style = cell_center_style
                elif align == "RIGHT":
                    style = cell_right_style
                else:
                    style = cell_left_style

                if key in {"status", "induction"}:
                    status_upper = val_str.upper()
                    if status_upper in {"ACTIVE", "LENGKAP", "SUDAH", "YES", "RENEWED"}:
                        color_hex = "#059669"
                    elif status_upper in {"EXPIRING", "KURANG", "PENDING"}:
                        color_hex = "#d97706"
                    elif status_upper in {"EXPIRED", "ENDED", "STOPPED", "BELUM", "NO"}:
                        color_hex = "#dc2626"
                    else:
                        color_hex = "#475569"
                    cell_html = f"<b><font color='{color_hex}'>{val_str}</font></b>"
                    row_cells.append(Paragraph(cell_html, cell_center_style))
                else:
                    row_cells.append(Paragraph(val_str, style))

            table_data.append(row_cells)

    main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.8),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#94a3b8")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
    ]

    for r_idx in range(1, len(table_data)):
        if r_idx % 2 == 0:
            table_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#f8fafc")))
        else:
            table_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.white))
        table_styles.append(("TOPPADDING", (0, r_idx), (-1, r_idx), 2.8))
        table_styles.append(("BOTTOMPADDING", (0, r_idx), (-1, r_idx), 2.8))

    if not data_rows:
        table_styles.append(("SPAN", (0, 1), (-1, 1)))

    main_table.setStyle(TableStyle(table_styles))
    elements.append(main_table)

    doc.build(elements, canvasmaker=NumberedCanvas)
    return buffer.getvalue()


def render_logistics_checklist_pdf(
    checklist: dict[str, Any],
    *,
    company_name: str = "PT. GRUP MITRA INDONESIA",
    user_name: str = "Admin",
) -> bytes:
    """Generate official single document PDF for Onboarding & Logistics Checklist."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=14 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ChecklistTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#0f172a"),
        alignment=TA_CENTER,
    )
    subtitle_style = ParagraphStyle(
        "ChecklistSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#1e293b"),
        alignment=TA_CENTER,
    )
    desc_style = ParagraphStyle(
        "ChecklistDesc",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#64748b"),
        alignment=TA_CENTER,
    )
    section_heading = ParagraphStyle(
        "ChecklistSectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1e40af"),
        spaceBefore=5,
        spaceAfter=2.5,
    )
    cell_style = ParagraphStyle(
        "ChecklistCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#1e293b"),
    )
    cell_bold = ParagraphStyle(
        "ChecklistCellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#0f172a"),
    )
    cell_center = ParagraphStyle(
        "ChecklistCellCenter",
        parent=cell_style,
        alignment=TA_CENTER,
    )
    th_style = ParagraphStyle(
        "ChecklistTH",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#0f172a"),
        alignment=TA_CENTER,
    )

    story: list[Any] = []

    # 1. Header Banner
    story.append(Paragraph(company_name.upper(), title_style))
    story.append(Paragraph("FORM CEKLIST PROSES KEPEGAWAIAN", subtitle_style))
    story.append(
        Paragraph(
            "(Tanda Terima Registrasi, Administrasi, Distribusi Logistik & Induksi Operasional)",
            desc_style,
        )
    )
    story.append(Spacer(1, 2.5 * mm))

    # 2. Metadata Box
    emp_name = str(checklist.get("employee_name") or "-")
    emp_nik = str(checklist.get("employee_nik") or "-")
    site_name = str(checklist.get("site_name") or "-")
    pos_name = str(checklist.get("position_name") or "-")
    form_date = _fmt_date(checklist.get("form_date"))
    status_kelengkapan = str(checklist.get("completeness_status") or "KURANG")

    meta_rows = [
        [
            Paragraph("<b>Nama Karyawan:</b> " + emp_name, cell_style),
            Paragraph("<b>Project / Site:</b> " + site_name, cell_style),
        ],
        [
            Paragraph("<b>NIK:</b> " + emp_nik, cell_style),
            Paragraph("<b>Jabatan:</b> " + pos_name, cell_style),
        ],
        [
            Paragraph("<b>Tanggal Form:</b> " + form_date, cell_style),
            Paragraph(
                "<b>Status Kelengkapan:</b> <font color='"
                + ("#16a34a" if status_kelengkapan == "LENGKAP" else "#dc2626")
                + "'><b>"
                + status_kelengkapan
                + "</b></font>",
                cell_style,
            ),
        ],
    ]
    meta_table = Table(meta_rows, colWidths=[93 * mm, 93 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 2.5 * mm))

    # 3. Bagian 1: Tanda Terima Registrasi
    story.append(Paragraph("1. TANDA TERIMA BIAYA REGISTRASI & ANGSURAN PAYROLL", section_heading))
    reg = checklist.get("registration_fee") or {}
    total_fee = _fmt_money(reg.get("total_amount") or 0)
    paid_fee = _fmt_money(reg.get("paid_amount") or 0)
    remain_fee = _fmt_money(reg.get("remaining_amount") or 0)
    inst_count = str(reg.get("installment_count") or 0)
    monthly_ded = _fmt_money(reg.get("monthly_deduction") or 0)

    fee_data = [
        [
            Paragraph("<b>Total Biaya Registrasi</b>", cell_style),
            Paragraph("<b>Bayar Tunai (Cash)</b>", cell_style),
            Paragraph("<b>Sisa Tagihan</b>", cell_style),
            Paragraph("<b>Periode Angsuran</b>", cell_style),
            Paragraph("<b>Potongan Payroll / Bulan</b>", cell_style),
        ],
        [
            Paragraph(total_fee, cell_bold),
            Paragraph(paid_fee, cell_style),
            Paragraph(remain_fee, cell_bold),
            Paragraph(f"{inst_count} Bulan", cell_style),
            Paragraph(monthly_ded, cell_bold),
        ],
    ]
    fee_table = Table(fee_data, colWidths=[38 * mm, 37 * mm, 37 * mm, 36 * mm, 38 * mm])
    fee_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    story.append(fee_table)
    story.append(Spacer(1, 2.5 * mm))

    # 4. Bagian 2: Kelengkapan Berkas Administrasi
    story.append(Paragraph("2. KELENGKAPAN BERKAS ADMINISTRASI RECRUITMENT", section_heading))
    admin_docs = checklist.get("admin_docs") or []
    doc_data = [
        [
            Paragraph("No", th_style),
            Paragraph("Nama Dokumen Persyaratan", th_style),
            Paragraph("Status Berkas", th_style),
            Paragraph("Keterangan / Catatan", th_style),
        ]
    ]
    for idx, d in enumerate(admin_docs, 1):
        is_sub = bool(d.get("is_submitted"))
        st_text = "<font color='#16a34a'><b>[✓] Lengkap</b></font>" if is_sub else "<font color='#dc2626'>[  ] Belum</font>"
        doc_data.append(
            [
                Paragraph(str(idx), cell_center),
                Paragraph(str(d.get("doc_name") or "-"), cell_style),
                Paragraph(st_text, cell_center),
                Paragraph(str(d.get("notes") or "-"), cell_style),
            ]
        )
    doc_table = Table(doc_data, colWidths=[10 * mm, 80 * mm, 36 * mm, 60 * mm])
    doc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(doc_table)
    story.append(Spacer(1, 2.5 * mm))

    # 5. Bagian 3: Tanda Terima Distribusi Logistik
    story.append(Paragraph("3. TANDA TERIMA DISTRIBUSI LOGISTIK & SERAGAM", section_heading))
    log_items = checklist.get("logistics_items") or []
    log_data = [
        [
            Paragraph("No", th_style),
            Paragraph("Kategori", th_style),
            Paragraph("Nama Item Logistik", th_style),
            Paragraph("Ukuran", th_style),
            Paragraph("Qty", th_style),
            Paragraph("Status Penerimaan", th_style),
            Paragraph("Keterangan", th_style),
        ]
    ]
    cat_labels = {
        "UNIFORM_SHOES": "Pakaian & Sepatu",
        "ACCESSORIES": "Aksesoris & Atribut",
        "TACTICAL_ID": "Peralatan Tugas & ID",
    }
    for idx, itm in enumerate(log_items, 1):
        is_recv = str(itm.get("received_status") or "").upper() == "RECEIVED"
        st_text = "<font color='#16a34a'><b>[✓] Diterima</b></font>" if is_recv else "<font color='#dc2626'>[  ] Kurang</font>"
        cat_name = cat_labels.get(itm.get("category"), itm.get("category") or "-")
        log_data.append(
            [
                Paragraph(str(idx), cell_center),
                Paragraph(cat_name, cell_style),
                Paragraph(str(itm.get("item_name") or "-"), cell_style),
                Paragraph(str(itm.get("size") or "-"), cell_center),
                Paragraph(str(itm.get("quantity") or 0), cell_center),
                Paragraph(st_text, cell_center),
                Paragraph(str(itm.get("notes") or "-"), cell_style),
            ]
        )
    log_table = Table(log_data, colWidths=[8 * mm, 34 * mm, 52 * mm, 16 * mm, 14 * mm, 30 * mm, 32 * mm])
    log_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 1.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8),
            ]
        )
    )
    story.append(log_table)
    story.append(Spacer(1, 2.5 * mm))

    # 6. Bagian 4: Induksi Operasional & Catatan
    story.append(Paragraph("4. INDUKSI OPERASIONAL & CATATAN KHUSUS", section_heading))
    ind_passed = bool(checklist.get("operational_induction_passed"))
    ind_status_str = "<font color='#16a34a'><b>[✓] LULUS INDUKSI OPERASIONAL</b></font>" if ind_passed else "<font color='#dc2626'><b>[  ] BELUM LULUS INDUKSI</b></font>"
    ind_date_str = _fmt_date(checklist.get("induction_date"))
    ind_notes_str = str(checklist.get("notes") or "-")

    ind_data = [
        [
            Paragraph("<b>Status Induksi:</b> " + ind_status_str, cell_style),
            Paragraph("<b>Tanggal Induksi:</b> " + ind_date_str, cell_style),
        ],
        [
            Paragraph("<b>Catatan / Instruksi Khusus:</b> " + ind_notes_str, cell_style),
            Paragraph("", cell_style),
        ],
    ]
    ind_table = Table(ind_data, colWidths=[93 * mm, 93 * mm])
    ind_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("SPAN", (0, 1), (1, 1)),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(ind_table)
    story.append(Spacer(1, 4 * mm))

    # 7. Signature Block
    sig_data = [
        [
            Paragraph("Yang Menyerahkan,<br/><b>Petugas HR / Logistik</b>", cell_center),
            Paragraph("Mengetahui,<br/><b>Operations / Project Lead</b>", cell_center),
            Paragraph("Yang Menerima,<br/><b>Karyawan / Anggota</b>", cell_center),
        ],
        [
            Paragraph("<br/><br/><br/>( ..................................... )", cell_center),
            Paragraph("<br/><br/><br/>( ..................................... )", cell_center),
            Paragraph(f"<br/><br/><br/>( <b>{emp_name}</b> )", cell_center),
        ],
    ]
    sig_table = Table(sig_data, colWidths=[62 * mm, 62 * mm, 62 * mm])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(KeepTogether(sig_table))

    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
