"""PDF rendering for the approved PKWT 2026 contract template."""

from __future__ import annotations

import json
import re
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from services.pkwt import date_in_indonesian_words


_TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "templates" / "documents" / "pkwt_2026_template.json"
_MONTHS = (
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
)
_SMALL = ("Nol", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh", "Delapan", "Sembilan", "Sepuluh", "Sebelas")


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
    regular = "Helvetica"
    bold = "Helvetica-Bold"
    try:
        import reportlab

        font_dir = Path(reportlab.__file__).resolve().parent / "fonts"
        regular_path = font_dir / "Vera.ttf"
        bold_path = font_dir / "VeraBd.ttf"
        if regular_path.exists() and bold_path.exists():
            if "PkwtVera" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("PkwtVera", str(regular_path)))
                pdfmetrics.registerFont(TTFont("PkwtVera-Bold", str(bold_path)))
            regular, bold = "PkwtVera", "PkwtVera-Bold"
    except Exception:
        pass
    return regular, bold


def _build_styles(font_regular: str, font_bold: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()["BodyText"]
    return {
        "title": ParagraphStyle("PKWTTitle", parent=base, fontName=font_bold, fontSize=14, leading=18, alignment=TA_CENTER, spaceAfter=5),
        "number": ParagraphStyle("PKWTNumber", parent=base, fontName=font_regular, fontSize=9, leading=12, alignment=TA_CENTER, spaceAfter=16),
        "body": ParagraphStyle("PKWTBody", parent=base, fontName=font_regular, fontSize=9.5, leading=13, alignment=TA_JUSTIFY, spaceAfter=5, splitLongWords=True),
        "left": ParagraphStyle("PKWTLeft", parent=base, fontName=font_regular, fontSize=9.5, leading=13, alignment=TA_LEFT, spaceAfter=2, splitLongWords=True),
        "heading": ParagraphStyle("PKWTHeading", parent=base, fontName=font_bold, fontSize=10, leading=13, alignment=TA_CENTER, spaceBefore=7, spaceAfter=3, keepWithNext=True),
        "signature": ParagraphStyle("PKWTSignature", parent=base, fontName=font_regular, fontSize=9.5, leading=13, alignment=TA_CENTER),
        "signature_bold": ParagraphStyle("PKWTSignatureBold", parent=base, fontName=font_bold, fontSize=9.5, leading=13, alignment=TA_CENTER),
    }


def _substitute_template(context: dict, wage_amount: int) -> list[dict]:
    employee, assignment, contract = _require_context(context)
    wage_words = _number_words(wage_amount)
    values = {
        "[[CONTRACT_NUMBER]]": contract["contract_number"],
        "[[AGREEMENT_DATE]]": _date_label(contract["agreement_date"]),
        "[[EMPLOYEE_NAME]]": employee["name"],
        "[[EMPLOYEE_ID_CARD]]": employee["id_card_number"],
        "[[EMPLOYEE_ADDRESS]]": employee["address"],
        "[[EMPLOYEE_POSITION]]": assignment["position"],
        "[[SITE_NAME]]": assignment["site"],
        "[[START_DATE]]": _date_label(contract["start_date"]),
        "[[START_DATE_WORDS]]": date_in_indonesian_words(contract["start_date"]),
        "[[END_DATE]]": _date_label(contract["end_date"]),
        "[[END_DATE_WORDS]]": date_in_indonesian_words(contract["end_date"]),
        "[[WAGE_AMOUNT]]": f"{wage_amount:,}".replace(",", "."),
        "[[WAGE_WORDS]]": wage_words,
    }
    source = json.loads(_TEMPLATE_PATH.read_text(encoding="utf-8"))
    paragraphs = []
    for item in source["paragraphs"]:
        text = item["text"]
        for marker, value in values.items():
            text = text.replace(marker, str(value))
        if "[[" in text:
            raise PKWTPDFError("PKWT_TEMPLATE_PLACEHOLDER_UNRESOLVED")
        text = text.translate(str.maketrans({codepoint: "-" for codepoint in (0x2010, 0x2011, 0x2012, 0x2013, 0x2014, 0x2212)}))
        paragraphs.append({"text": text, "align": item.get("align", "left")})
    return paragraphs


def _is_heading(text: str, index: int) -> bool:
    if index == 0:
        return True
    clean = re.sub(r"\s+", " ", text).strip()
    if re.fullmatch(r"(?:PASAL|Pasal)\s+\d+", clean, flags=re.IGNORECASE):
        return True
    letters = [char for char in clean if char.isalpha()]
    return bool(letters) and len(clean) <= 76 and all(char == char.upper() for char in letters)


def _footer(canvas, doc) -> None:
    canvas.saveState()
    width, _ = A4
    canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
    canvas.setLineWidth(0.45)
    canvas.line(20 * mm, 16 * mm, width - 20 * mm, 16 * mm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawString(20 * mm, 11 * mm, "Perjanjian Kerja Waktu Tertentu PT. Group Mitra Indonesia")
    canvas.drawRightString(width - 20 * mm, 11 * mm, f"Halaman {doc.page}")
    canvas.restoreState()


def _signature_table(employee_name: str, styles: dict[str, ParagraphStyle]) -> Table:
    data = [
        [Paragraph("PIHAK PERTAMA", styles["signature_bold"]), Paragraph("PIHAK KEDUA", styles["signature_bold"])],
        [Paragraph("GRUP MITRA INDONESIA", styles["signature_bold"]), Paragraph("&nbsp;", styles["signature"])],
        [Paragraph("&nbsp;", styles["signature"]), Paragraph("&nbsp;", styles["signature"])],
        [Paragraph("&nbsp;", styles["signature"]), Paragraph("&nbsp;", styles["signature"])],
        [Paragraph("Alkahfi Leonardi", styles["signature_bold"]), Paragraph(escape(str(employee_name)), styles["signature_bold"])],
        [Paragraph("HR Manager", styles["signature"]), Paragraph("&nbsp;", styles["signature"])],
    ]
    table = Table(data, colWidths=[83 * mm, 83 * mm], rowHeights=[16, 17, 18, 18, 15, 14], hAlign="CENTER")
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def build_pkwt_pdf(context: dict, raw_wage_amount: object) -> tuple[bytes, dict]:
    wage_amount = parse_wage_amount(raw_wage_amount)
    wage_words = _number_words(wage_amount)
    employee, _, _ = _require_context(context)
    paragraphs = _substitute_template(context, wage_amount)
    font_regular, font_bold = _font_names()
    styles = _build_styles(font_regular, font_bold)
    story = []
    for index, item in enumerate(paragraphs):
        text = escape(item["text"]).replace("\n", "<br/>")
        if index == 0:
            style = styles["title"]
        elif index == 1:
            style = styles["number"]
        elif _is_heading(item["text"], index):
            style = styles["heading"]
        else:
            style = styles["body"] if item.get("align") == "justify" else styles["left"]
        story.append(Paragraph(text, style))

    story.extend([Spacer(1, 9 * mm), _signature_table(employee["name"], styles)])
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=22 * mm,
        rightMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=22 * mm,
        title=f"PKWT {context['contract']['contract_number']}",
        author="PT. Grup Mitra Indonesia",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    snapshot = {
        **context,
        "wage_amount": wage_amount,
        "wage_amount_idr": f"Rp {wage_amount:,}".replace(",", "."),
        "wage_amount_words": wage_words,
        "template_version": "PKWT_2026",
    }
    return buffer.getvalue(), snapshot
