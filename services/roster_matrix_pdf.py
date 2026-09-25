"""PDF renderer for the canonical Work Schedule matrix read model."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


PAGE_SIZE = landscape(A3)
OFF_FILL = colors.HexColor("#ff1f1f")
WEEKEND_FILL = colors.HexColor("#f1f5f9")
HEADER_FILL = colors.HexColor("#f8fafc")
GRID_COLOR = colors.HexColor("#111827")


def _fit_text(value: object, width: float, font: str, size: float) -> str:
    text = str(value or "-")
    if stringWidth(text, font, size) <= width:
        return text
    suffix = "..."
    while text and stringWidth(text + suffix, font, size) > width:
        text = text[:-1]
    return (text + suffix) if text else suffix


def _draw_centered(c: canvas.Canvas, text: object, x: float, y: float, width: float, *, font: str = "Helvetica", size: float = 7) -> None:
    value = _fit_text(text, max(1, width - 4), font, size)
    c.setFont(font, size)
    c.drawCentredString(x + width / 2, y, value)


def _draw_header(c: canvas.Canvas, matrix: dict[str, Any], *, company_name: str, logo_path: str | Path | None, document_number: str, page_number: int, page_count: int, x: float, top: float, width: float) -> float:
    height = 29 * mm
    bottom = top - height
    c.setStrokeColor(GRID_COLOR)
    c.setLineWidth(0.8)
    c.rect(x, bottom, width, height, stroke=1, fill=0)
    if logo_path and Path(logo_path).is_file():
        try:
            c.drawImage(str(logo_path), x + 4 * mm, bottom + 3 * mm, width=18 * mm, height=23 * mm, preserveAspectRatio=True, mask="auto")
        except Exception:
            pass
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(x + width / 2, top - 6 * mm, "SCHEDULE / JADWAL TUGAS SECURITY")
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(x + width / 2, top - 11 * mm, company_name.upper())
    info_x = x + 29 * mm
    info_y = top - 17 * mm
    c.setFont("Helvetica-Bold", 7.5)
    c.drawString(info_x, info_y, "PROJECT")
    c.drawString(info_x, info_y - 5 * mm, "PERIODE")
    c.setFont("Helvetica", 7.5)
    c.drawString(info_x + 17 * mm, info_y, f": {matrix.get('project_name') or '-'}")
    c.drawString(info_x + 17 * mm, info_y - 5 * mm, f": {matrix.get('period_label') or '-'}")
    right_x = x + width - 48 * mm
    c.setFont("Helvetica-Bold", 8)
    c.drawString(right_x, info_y, f"NO : {document_number or '-'}")
    c.setFont("Helvetica", 6.5)
    c.drawString(right_x, info_y - 5 * mm, f"Halaman {page_number}/{page_count}")
    return bottom


def _draw_matrix_page(c: canvas.Canvas, matrix: dict[str, Any], rows: list[dict[str, Any]], *, x: float, top: float, width: float) -> float:
    days = matrix.get("days") or []
    no_w, name_w, job_w, hk_w, off_w = 9 * mm, 43 * mm, 23 * mm, 10 * mm, 10 * mm
    date_w = (width - no_w - name_w - job_w - hk_w - off_w) / max(1, len(days))
    head_1, head_2, row_h = 7 * mm, 8 * mm, 6.3 * mm
    header_h = head_1 + head_2
    y = top - header_h
    c.setStrokeColor(GRID_COLOR)
    c.setLineWidth(0.45)
    c.setFillColor(HEADER_FILL)
    c.rect(x, y, width, header_h, stroke=1, fill=1)
    c.setFillColor(colors.black)
    cursor = x
    for label, col_w in (("NO", no_w), ("NAMA", name_w), ("JABATAN", job_w)):
        c.rect(cursor, y, col_w, header_h, stroke=1, fill=0)
        _draw_centered(c, label, cursor, y + header_h / 2 - 2.5, col_w, font="Helvetica-Bold", size=6.5)
        cursor += col_w
    date_span = date_w * len(days)
    c.rect(cursor, y + head_2, date_span, head_1, stroke=1, fill=0)
    _draw_centered(c, matrix.get("header_shift_strip") or "P | S | M | OFF", cursor, y + head_2 + 2.2 * mm, date_span, font="Helvetica-Bold", size=6.5)
    for day in days:
        if day.get("is_weekend"):
            c.setFillColor(WEEKEND_FILL)
            c.rect(cursor, y, date_w, head_2, stroke=1, fill=1)
            c.setFillColor(colors.black)
        else:
            c.rect(cursor, y, date_w, head_2, stroke=1, fill=0)
        _draw_centered(c, day.get("day_name"), cursor, y + 4.6 * mm, date_w, size=4.7)
        _draw_centered(c, day.get("day"), cursor, y + 1.6 * mm, date_w, font="Helvetica-Bold", size=6)
        cursor += date_w
    for label, col_w in (("H.K", hk_w), ("OFF", off_w)):
        c.rect(cursor, y, col_w, header_h, stroke=1, fill=0)
        _draw_centered(c, label, cursor, y + header_h / 2 - 2.5, col_w, font="Helvetica-Bold", size=6.5)
        cursor += col_w
    for row in rows:
        y -= row_h
        cursor = x
        for index, (value, col_w) in enumerate(((row.get("no"), no_w), (row.get("employee_name"), name_w), (row.get("job_title"), job_w))):
            c.rect(cursor, y, col_w, row_h, stroke=1, fill=0)
            if index == 1:
                c.setFont("Helvetica", 6.2)
                c.drawString(cursor + 1.4 * mm, y + 2 * mm, _fit_text(value, col_w - 2.8 * mm, "Helvetica", 6.2))
            else:
                _draw_centered(c, value, cursor, y + 2 * mm, col_w, size=6.2)
            cursor += col_w
        for day in days:
            cell = (row.get("cells") or {}).get(day.get("date"))
            is_off = bool(cell and cell.get("is_off"))
            if is_off:
                c.setFillColor(OFF_FILL)
                c.rect(cursor, y, date_w, row_h, stroke=1, fill=1)
                c.setFillColor(colors.black)
            elif day.get("is_weekend"):
                c.setFillColor(WEEKEND_FILL)
                c.rect(cursor, y, date_w, row_h, stroke=1, fill=1)
                c.setFillColor(colors.black)
            else:
                c.rect(cursor, y, date_w, row_h, stroke=1, fill=0)
            _draw_centered(c, cell.get("shift_code") if cell else "-", cursor, y + 2 * mm, date_w, font="Helvetica-Bold", size=6.2)
            cursor += date_w
        for value, col_w in ((row.get("total_hk", 0), hk_w), (row.get("total_off", 0), off_w)):
            c.rect(cursor, y, col_w, row_h, stroke=1, fill=0)
            _draw_centered(c, value, cursor, y + 2 * mm, col_w, font="Helvetica-Bold", size=6.2)
            cursor += col_w
    y -= row_h
    c.rect(x, y, no_w + name_w + job_w, row_h, stroke=1, fill=0)
    c.setFont("Helvetica-Bold", 6.3)
    c.drawRightString(x + no_w + name_w + job_w - 2 * mm, y + 2 * mm, "TOTAL PERSONIL BERTUGAS :")
    cursor = x + no_w + name_w + job_w
    for day in days:
        total = (matrix.get("daily_totals") or {}).get(day.get("date"), {}).get("working_count", 0)
        c.rect(cursor, y, date_w, row_h, stroke=1, fill=0)
        _draw_centered(c, total, cursor, y + 2 * mm, date_w, font="Helvetica-Bold", size=6)
        cursor += date_w
    for value, col_w in ((matrix.get("grand_total_hk", 0), hk_w), (matrix.get("grand_total_off", 0), off_w)):
        c.rect(cursor, y, col_w, row_h, stroke=1, fill=0)
        _draw_centered(c, value, cursor, y + 2 * mm, col_w, font="Helvetica-Bold", size=6.2)
        cursor += col_w
    return y


def _draw_footer(c: canvas.Canvas, matrix: dict[str, Any], *, x: float, top: float, width: float) -> None:
    legend = matrix.get("legend") or []
    row_h = 4 * mm
    height = max(29 * mm, (10 + 4 * (len(legend) + 1)) * mm)
    bottom = top - height
    legend_w = 90 * mm
    c.setStrokeColor(GRID_COLOR)
    c.setLineWidth(0.5)
    c.rect(x, bottom, width, height, stroke=1, fill=0)
    c.line(x + legend_w, bottom, x + legend_w, top)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(x + legend_w / 2, top - 4 * mm, "KODE & JAM SHIFT")
    legend_y = top - 8 * mm
    code_w, shift_w = 14 * mm, 39 * mm
    for label, start_x, col_w in (("KODE", x, code_w), ("SHIFT", x + code_w, shift_w), ("WAKTU", x + code_w + shift_w, legend_w - code_w - shift_w)):
        c.rect(start_x, legend_y - row_h, col_w, row_h, stroke=1, fill=0)
        _draw_centered(c, label, start_x, legend_y - row_h + 1.7 * mm, col_w, font="Helvetica-Bold", size=5.7)
    legend_y -= row_h
    for item in legend:
        legend_y -= row_h
        if item.get("is_off"):
            c.setFillColor(OFF_FILL)
            c.rect(x, legend_y, code_w, row_h, stroke=1, fill=1)
            c.setFillColor(colors.black)
        else:
            c.rect(x, legend_y, code_w, row_h, stroke=1, fill=0)
        _draw_centered(c, item.get("code"), x, legend_y + 1.7 * mm, code_w, font="Helvetica-Bold", size=5.7)
        c.rect(x + code_w, legend_y, shift_w, row_h, stroke=1, fill=0)
        c.setFont("Helvetica", 5.7)
        c.drawString(x + code_w + 1.2 * mm, legend_y + 1.7 * mm, _fit_text(item.get("name"), shift_w - 2.4 * mm, "Helvetica", 5.7))
        time_w = legend_w - code_w - shift_w
        c.rect(x + code_w + shift_w, legend_y, time_w, row_h, stroke=1, fill=0)
        _draw_centered(c, item.get("time"), x + code_w + shift_w, legend_y + 1.7 * mm, time_w, size=5.4)
    sigs = matrix.get("signatures") or {}
    blocks = [
        ("Diperiksa & Disetujui Oleh,", sigs.get("reviewed_1_name"), sigs.get("reviewed_1_title") or "HRD. Department"),
        ("Diperiksa & Disetujui Oleh,", sigs.get("reviewed_2_name"), sigs.get("reviewed_2_title") or "Operation Dept."),
        ("Diketahui Oleh,", sigs.get("acknowledged_name"), sigs.get("acknowledged_title") or "Koord. Chief"),
        ("Diserahkan Oleh,", sigs.get("submitted_name"), sigs.get("submitted_title") or "Danru"),
    ]
    sig_x = x + legend_w
    sig_w = (width - legend_w) / len(blocks)
    for index, (label, name, title) in enumerate(blocks):
        bx = sig_x + index * sig_w
        if index:
            c.line(bx, bottom, bx, top)
        _draw_centered(c, label, bx, top - 5 * mm, sig_w, font="Helvetica-Bold", size=5.7)
        underline_y = bottom + 8 * mm
        c.line(bx + 8 * mm, underline_y, bx + sig_w - 8 * mm, underline_y)
        _draw_centered(c, name or "(                                      )", bx, underline_y + 1.5 * mm, sig_w, font="Helvetica-Bold" if name else "Helvetica", size=5.7)
        _draw_centered(c, title, bx, bottom + 3 * mm, sig_w, font="Helvetica-Oblique", size=5.7)


def render_roster_matrix_pdf(matrix: dict[str, Any], *, company_name: str, logo_path: str | Path | None = None, document_number: str = "-") -> bytes:
    """Render the existing matrix read model to an A3 landscape PDF."""
    rows = list(matrix.get("rows") or [])
    if not rows:
        raise ValueError("Matriks roster tidak memiliki Employee untuk diekspor.")
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=PAGE_SIZE, pageCompression=1)
    c.setTitle(f"Jadwal Tugas Security - {matrix.get('project_name') or 'Project'}")
    c.setAuthor(company_name)
    page_w, page_h = PAGE_SIZE
    margin = 10 * mm
    content_w = page_w - 2 * margin
    chunks = [rows[index:index + 25] for index in range(0, len(rows), 25)]
    for page_index, page_rows in enumerate(chunks, start=1):
        matrix_top = _draw_header(c, matrix, company_name=company_name, logo_path=logo_path, document_number=document_number, page_number=page_index, page_count=len(chunks), x=margin, top=page_h - margin, width=content_w) - 2 * mm
        table_bottom = _draw_matrix_page(c, matrix, page_rows, x=margin, top=matrix_top, width=content_w)
        if page_index == len(chunks):
            _draw_footer(c, matrix, x=margin, top=table_bottom - 2 * mm, width=content_w)
        c.showPage()
    c.save()
    return buffer.getvalue()
