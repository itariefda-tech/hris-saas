"""PDF rendering for the approved PKWT 2026 contract template."""

from __future__ import annotations

import json
import re
import xml.sax.saxutils as saxutils
from datetime import date
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.pkwt import date_in_indonesian_words


_TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "templates" / "documents" / "pkwt_2026_template.json"
_MONTHS = (
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
)
_SMALL = ("Nol", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh", "Delapan", "Sembilan", "Sepuluh", "Sebelas")
_PAGE_SPLIT_INDICES = {29, 66, 101, 133, 165, 199, 225}


class PKWTPDFError(ValueError):
    def __init__(self, code: str, missing: list[str] | None = None):
        super().__init__(code)
        self.code = code
        self.missing = list(missing or [])


def parse_wage_amount(value: object) -> int:
    """Accept only a positive whole Rupiah amount supplied for this export."""
    raw = str(value or "").strip()
    if not re.fullmatch(r"[0-9]{1,12}", raw):
        raise PKWTPDFError("PKWT_WAGE_AMOUNT_INVALID")
    amount = int(raw)
    if amount < 1:
        raise PKWTPDFError("PKWT_WAGE_AMOUNT_INVALID")
    return amount


def _number_words(value: int) -> str:
    if value < 12:
        return _SMALL[value]
    if value < 20:
        return _number_words(value - 10) + " Belas"
    if value < 100:
        return _number_words(value // 10) + " Puluh" + (" " + _number_words(value % 10) if value % 10 else "")
    if value < 200:
        return "Seratus" + (" " + _number_words(value - 100) if value > 100 else "")
    if value < 1000:
        return _number_words(value // 100) + " Ratus" + (" " + _number_words(value % 100) if value % 100 else "")
    if value < 2000:
        return "Seribu" + (" " + _number_words(value - 1000) if value > 1000 else "")
    if value < 1_000_000:
        return _number_words(value // 1000) + " Ribu" + (" " + _number_words(value % 1000) if value % 1000 else "")
    if value < 1_000_000_000:
        return _number_words(value // 1_000_000) + " Juta" + (" " + _number_words(value % 1_000_000) if value % 1_000_000 else "")
    return _number_words(value // 1_000_000_000) + " Miliar" + (" " + _number_words(value % 1_000_000_000) if value % 1_000_000_000 else "")


def _date_label(value: str) -> str:
    parsed = date.fromisoformat(value)
    return f"{parsed.day} {_MONTHS[parsed.month - 1]} {parsed.year}"


def _require_context(context: dict) -> tuple[dict, dict, dict]:
    employee = context.get("employee") or {}
    assignment = context.get("assignment") or {}
    contract = context.get("contract") or {}
    required = {
        "Nama Employee": employee.get("name"),
        "Nomor KTP Employee": employee.get("id_card_number"),
        "Alamat Employee": employee.get("address"),
        "Site Assignment": assignment.get("site"),
        "Jabatan Assignment": assignment.get("position"),
        "Nomor PKWT": contract.get("contract_number"),
        "Tanggal perjanjian": contract.get("agreement_date"),
        "Tanggal mulai PKWT": contract.get("start_date"),
        "Tanggal akhir PKWT": contract.get("end_date"),
    }
    missing = [label for label, value in required.items() if not str(value or "").strip()]
    if missing:
        raise PKWTPDFError("PKWT_DOCUMENT_DATA_INCOMPLETE", missing=missing)
    return employee, assignment, contract


def _font_names() -> tuple[str, str]:
    """Detect and register Calibri or equivalent font family."""
    win_fonts = Path("C:/Windows/Fonts")
    f_norm = win_fonts / "calibri.ttf"
    f_bold = win_fonts / "calibrib.ttf"
    f_ital = win_fonts / "calibrii.ttf"
    f_bi = win_fonts / "calibriz.ttf"

    croscore_dir = Path("/usr/share/fonts/truetype/crosextra")
    c_norm = croscore_dir / "Carlito-Regular.ttf"
    c_bold = croscore_dir / "Carlito-Bold.ttf"
    c_ital = croscore_dir / "Carlito-Italic.ttf"
    c_bi = croscore_dir / "Carlito-BoldItalic.ttf"

    candidates = [
        (f_norm, f_bold, f_ital, f_bi),
        (c_norm, c_bold, c_ital, c_bi),
    ]

    for norm, bold, ital, bi in candidates:
        if norm.exists() and bold.exists():
            try:
                if "Calibri" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("Calibri", str(norm)))
                    pdfmetrics.registerFont(TTFont("Calibri-Bold", str(bold)))
                    if ital.exists():
                        pdfmetrics.registerFont(TTFont("Calibri-Italic", str(ital)))
                    if bi.exists():
                        pdfmetrics.registerFont(TTFont("Calibri-BoldItalic", str(bi)))
                    pdfmetrics.registerFontFamily(
                        "Calibri",
                        normal="Calibri",
                        bold="Calibri-Bold",
                        italic="Calibri-Italic" if ital.exists() else "Calibri",
                        boldItalic="Calibri-BoldItalic" if bi.exists() else "Calibri-Bold",
                    )
                return "Calibri", "Calibri-Bold"
            except Exception:
                pass

    try:
        import reportlab
        font_dir = Path(reportlab.__file__).resolve().parent / "fonts"
        regular_path = font_dir / "Vera.ttf"
        bold_path = font_dir / "VeraBd.ttf"
        if regular_path.exists() and bold_path.exists():
            if "PkwtVera" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("PkwtVera", str(regular_path)))
                pdfmetrics.registerFont(TTFont("PkwtVera-Bold", str(bold_path)))
                pdfmetrics.registerFontFamily("PkwtVera", normal="PkwtVera", bold="PkwtVera-Bold")
                addMapping("PkwtVera", 0, 0, "PkwtVera")
                addMapping("PkwtVera", 1, 0, "PkwtVera-Bold")
                addMapping("PkwtVera-Bold", 0, 0, "PkwtVera-Bold")
                addMapping("PkwtVera-Bold", 1, 0, "PkwtVera-Bold")
            return "PkwtVera", "PkwtVera-Bold"
    except Exception:
        pass

    return "Helvetica", "Helvetica-Bold"


def _build_styles(font_regular: str, font_bold: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()["Normal"]
    is_fallback = font_regular in ("Helvetica", "PkwtVera")
    f_size = 10.2 if is_fallback else 11.0
    f_lead = 12.4 if is_fallback else 13.4

    return {
        "title": ParagraphStyle("PKTitle", parent=base, fontName=font_bold, fontSize=f_size, leading=f_lead, alignment=TA_CENTER, spaceAfter=0),
        "contract_no": ParagraphStyle("PKContractNo", parent=base, fontName=font_bold, fontSize=f_size, leading=f_lead, alignment=TA_CENTER, spaceAfter=0),
        "heading": ParagraphStyle("PKHeading", parent=base, fontName=font_bold, fontSize=f_size, leading=f_lead, alignment=TA_CENTER, spaceBefore=0, spaceAfter=0, keepWithNext=True),
        "subheading": ParagraphStyle("PKSubHeading", parent=base, fontName=font_bold, fontSize=f_size, leading=f_lead, alignment=TA_CENTER, spaceBefore=0, spaceAfter=0, keepWithNext=True),
        "body": ParagraphStyle("PKBody", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_JUSTIFY, spaceAfter=0),
        "body_left": ParagraphStyle("PKBodyLeft", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_LEFT, spaceAfter=0),
        "body_lvl2": ParagraphStyle("PKBodyLvl2", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_JUSTIFY, leftIndent=36, spaceAfter=0),
        "lvl1": ParagraphStyle("PKLvl1", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_JUSTIFY, leftIndent=18, bulletIndent=0, spaceAfter=0),
        "lvl2": ParagraphStyle("PKLvl2", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_JUSTIFY, leftIndent=36, bulletIndent=18, spaceAfter=0),
        "lvl3": ParagraphStyle("PKLvl3", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_JUSTIFY, leftIndent=54, bulletIndent=36, spaceAfter=0),
        "cell": ParagraphStyle("PKCell", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_LEFT),
        "cell_bold": ParagraphStyle("PKCellBold", parent=base, fontName=font_bold, fontSize=f_size, leading=f_lead, alignment=TA_LEFT),
        "sign_head": ParagraphStyle("PKSignHead", parent=base, fontName=font_bold, fontSize=f_size, leading=f_lead, alignment=TA_LEFT),
        "sign_text": ParagraphStyle("PKSignText", parent=base, fontName=font_regular, fontSize=f_size, leading=f_lead, alignment=TA_LEFT),
    }


def _substitute_template(context: dict, wage_amount: int) -> list[dict]:
    employee, assignment, contract = _require_context(context)
    wage_words = _number_words(wage_amount)
    values = {
        "[[CONTRACT_NUMBER]]": saxutils.escape(str(contract["contract_number"])),
        "[[AGREEMENT_DATE]]": saxutils.escape(str(_date_label(contract["agreement_date"]))),
        "[[EMPLOYEE_NAME]]": saxutils.escape(str(employee["name"])),
        "[[EMPLOYEE_ID_CARD]]": saxutils.escape(str(employee["id_card_number"])),
        "[[EMPLOYEE_ADDRESS]]": saxutils.escape(str(employee["address"])),
        "[[EMPLOYEE_POSITION]]": saxutils.escape(str(assignment["position"])),
        "[[SITE_NAME]]": saxutils.escape(str(assignment["site"])),
        "[[START_DATE]]": saxutils.escape(str(_date_label(contract["start_date"]))),
        "[[START_DATE_WORDS]]": saxutils.escape(str(date_in_indonesian_words(contract["start_date"]))),
        "[[END_DATE]]": saxutils.escape(str(_date_label(contract["end_date"]))),
        "[[END_DATE_WORDS]]": saxutils.escape(str(date_in_indonesian_words(contract["end_date"]))),
        "[[WAGE_AMOUNT]]": f"{wage_amount:,}".replace(",", "."),
        "[[WAGE_WORDS]]": wage_words,
    }
    source = json.loads(_TEMPLATE_PATH.read_text(encoding="utf-8"))
    paragraphs = []
    for item in source["paragraphs"]:
        processed = dict(item)
        text = str(processed.get("text", ""))
        for marker, value in values.items():
            text = text.replace(marker, str(value))
        if "[[" in text:
            raise PKWTPDFError("PKWT_TEMPLATE_PLACEHOLDER_UNRESOLVED")
        text = text.translate(str.maketrans({codepoint: "-" for codepoint in (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2212)}))
        processed["text"] = text
        paragraphs.append(processed)
    return paragraphs


def _draw_footer(canvas, doc, font_name: str) -> None:
    canvas.saveState()
    canvas.setFont(font_name, 9)
    canvas.setFillColor(colors.HexColor("#333333"))
    page_w, _ = A4
    canvas.drawString(20 * mm, 51.5, "Perjanjian Kerja Waktu Tertentu")
    canvas.drawRightString(page_w - (20 * mm), 51.5, "PT . Group Mitra Indonesia")
    canvas.restoreState()


def build_pkwt_pdf(context: dict, raw_wage_amount: object) -> tuple[bytes, dict]:
    wage_amount = parse_wage_amount(raw_wage_amount)
    wage_words = _number_words(wage_amount)
    employee, assignment, contract = _require_context(context)
    items = _substitute_template(context, wage_amount)
    font_regular, font_bold = _font_names()
    styles = _build_styles(font_regular, font_bold)

    table_borderless = TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ])

    page_w, _ = A4
    print_w = page_w - (40 * mm)

    story = []
    just_broke = False
    prev_was_lvl2 = False

    for idx, item in enumerate(items):
        itype = item.get("type", "body")
        text = item.get("text", "")
        align = item.get("align", "left")
        if itype != "blank":
            just_broke = False

        if itype == "blank":
            if not just_broke:
                story.append(Spacer(1, 13.4))
            prev_was_lvl2 = False
        elif itype == "title":
            story.append(Paragraph(text, styles["title"]))
            prev_was_lvl2 = False
        elif itype == "contract_no":
            story.append(Paragraph(text, styles["contract_no"]))
            prev_was_lvl2 = False
        elif itype == "party1_table":
            p1_data = [
                [Paragraph("i.", styles["cell"]), Paragraph("Nama", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph("Alkahfi Leonardi", styles["cell"])],
                [Paragraph("", styles["cell"]), Paragraph("Jabatan", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph("HR Manager", styles["cell"])],
            ]
            story.append(Table(p1_data, colWidths=[15.0, 57.0, 6.0, print_w - 78.0], style=table_borderless))
            prev_was_lvl2 = False
        elif itype == "party2_table":
            p2_data = [
                [Paragraph("ii.", styles["cell"]), Paragraph("Nama", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(employee["name"], styles["cell"])],
                [Paragraph("", styles["cell"]), Paragraph("No.KTP", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(employee["id_card_number"], styles["cell"])],
                [Paragraph("", styles["cell"]), Paragraph("Jabatan", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(assignment["position"], styles["cell"])],
                [Paragraph("", styles["cell"]), Paragraph("Alamat", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(employee["address"], styles["cell"])],
            ]
            story.append(Table(p2_data, colWidths=[15.0, 57.0, 6.0, print_w - 78.0], style=table_borderless))
            prev_was_lvl2 = False
        elif itype == "dates_table":
            t_data = [
                [Paragraph("", styles["cell"]), Paragraph("Mulai", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(_date_label(contract["start_date"]), styles["cell"]), Paragraph(date_in_indonesian_words(contract["start_date"]), styles["cell"])],
                [Paragraph("", styles["cell"]), Paragraph("Berakhir", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(_date_label(contract["end_date"]), styles["cell"]), Paragraph(date_in_indonesian_words(contract["end_date"]), styles["cell"])],
            ]
            story.append(Table(t_data, colWidths=[18.0, 43.0, 6.0, 96.0, print_w - 163.0], style=table_borderless))
            prev_was_lvl2 = False
        elif itype == "placement_table":
            t_data = [
                [Paragraph("", styles["cell"]), Paragraph("Lokasi Penempatan", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(assignment["site"], styles["cell"])],
                [Paragraph("", styles["cell"]), Paragraph("Jabatan / Pekerjaan", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(assignment["position"], styles["cell"])],
            ]
            story.append(Table(t_data, colWidths=[21.3, 106.3, 6.0, print_w - 133.6], style=table_borderless))
            prev_was_lvl2 = False
        elif itype == "heading":
            story.append(Paragraph(text, styles["heading"]))
            prev_was_lvl2 = False
        elif itype == "subheading":
            story.append(Paragraph(text, styles["subheading"]))
            prev_was_lvl2 = False
        elif itype == "numbered":
            num = item.get("num", "")
            if re.match(r"^\d+\.", num):
                story.append(Paragraph(text, styles["lvl1"], bulletText=num))
                prev_was_lvl2 = False
            elif re.match(r"^[a-z]\.", num):
                story.append(Paragraph(text, styles["lvl2"], bulletText=num))
                prev_was_lvl2 = True
            else:
                story.append(Paragraph(text, styles["lvl3"], bulletText=num))
                prev_was_lvl2 = False
        elif itype == "sign_block":
            sign_block = []
            sign_meta = [
                [Paragraph("Ditanda tangani di", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph("Tangerang", styles["cell"])],
                [Paragraph("Tanggal", styles["cell"]), Paragraph(":", styles["cell"]), Paragraph(_date_label(contract["agreement_date"]), styles["cell"])],
            ]
            sign_block.append(Table(sign_meta, colWidths=[108.0, 6.0, print_w - 114.0], style=table_borderless))
            sign_block.append(Spacer(1, 13.4))

            sign_table_data = [
                [Paragraph("PIHAK PERTAMA", styles["sign_head"]), Paragraph("PIHAK KEDUA", styles["sign_head"])],
                [Paragraph("GRUP MITRA INDONESIA", styles["sign_text"]), Paragraph("", styles["sign_text"])],
                [Spacer(1, 50), Spacer(1, 50)],
                [Paragraph("Alkahfi Leonardi", styles["sign_text"]), Paragraph(employee["name"], styles["sign_text"])],
                [Paragraph("HR Manager", styles["sign_text"]), Paragraph("", styles["sign_text"])],
            ]
            sign_table = Table(sign_table_data, colWidths=[360.0, print_w - 360.0], style=table_borderless)
            sign_block.append(sign_table)
            story.append(KeepTogether(sign_block))
            prev_was_lvl2 = False
        else:
            if prev_was_lvl2 or itype == "body_lvl2":
                story.append(Paragraph(text, styles["body_lvl2"]))
            else:
                p_style = styles["body"] if align == "justify" else styles["body_left"]
                story.append(Paragraph(text, p_style))
            prev_was_lvl2 = False

        if idx in _PAGE_SPLIT_INDICES:
            story.append(PageBreak())
            just_broke = True

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=8 * mm,
        bottomMargin=16 * mm,
        title=f"PKWT {contract['contract_number']}",
        author="PT. Grup Mitra Indonesia",
    )
    doc.build(story, onFirstPage=lambda c, d: _draw_footer(c, d, font_regular), onLaterPages=lambda c, d: _draw_footer(c, d, font_regular))
    snapshot = {
        **context,
        "wage_amount": wage_amount,
        "wage_amount_idr": f"Rp {wage_amount:,}".replace(",", "."),
        "wage_amount_words": wage_words,
        "template_version": "PKWT_2026",
    }
    return buffer.getvalue(), snapshot
