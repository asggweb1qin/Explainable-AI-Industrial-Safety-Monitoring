"""Read-only, in-memory exports for the Industrial Safety Streamlit console.

CSV is dependency-free apart from the application's existing Python stack.
Optional Office/PDF libraries are imported only when the relevant format is
prepared. Each report identifies the dataset, record count, time zone and scope.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html import escape
from io import BytesIO, StringIO
from numbers import Integral, Real
from pathlib import Path
import csv
import math
import re

PROJECT_TITLE = "Explainable AI-Driven Industrial Safety Monitoring Framework"
NAVY = "14263E"
TEAL = "146D80"
MUTED = "485C70"
MYT = timezone(timedelta(hours=8))
FORMATS = {
    "Excel (.xlsx)": ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    "Word (.docx)": ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    "PDF (.pdf)": ("pdf", "application/pdf"),
    "CSV (.csv)": ("csv", "text/csv"),
}
EVENT_COLUMNS = ("Source", "Reference", "Event", "Level", "Original status",
                 "Review status", "Review note", "Reviewed at (MYT)",
                 "Recorded at (MYT)", "Original message")
GENERAL_NOTE = ("Live records are prototype observations, not validated workplace risk. "
                "Test records are simulated or validation data, not actual workplace incidents. "
                "Operator reviews do not establish safety or change original evidence.")

@dataclass(frozen=True)
class Report:
    title: str
    slug: str
    columns: tuple
    rows: tuple
    source: str
    scope: str
    note: str
    detailed: bool = False


def _value(value):
    """Normalise scalar pandas/numpy values while preserving numbers and text."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, Integral):
        return int(value)
    if isinstance(value, Real):
        return float(value) if math.isfinite(float(value)) else ""
    # pandas.NA and NaT can arrive in nullable columns.
    if type(value).__name__ in ("NAType", "NaTType"):
        return ""
    return str(value)


def _xml_text(value):
    """Remove XML-invalid control characters, retain text, tabs and newlines."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", str(_value(value)))


def _spreadsheet_safe(value):
    value = _value(value)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def event_report(raw_records, review_map, source, scope, review_available=True):
    from ui_style import myt
    rows = []
    for src, ident, event, level, message, status, stamp in raw_records:
        # An ID can exist in both databases; review metadata belongs to Live only.
        info = review_map.get(ident) if src == "Live" and status == "Pending" else None
        review_status = info[0] if info else status
        if src == "Live" and status == "Pending" and not review_available:
            review_status = "Unavailable"
        rows.append((src, ident, event, level, status, review_status,
                     info[1] if info else "", myt(info[2]) if info else "",
                     myt(stamp), message))
    note = GENERAL_NOTE + " Escalated reviews are local follow-up flags, not dispatched notifications or closed issues."
    if not review_available:
        note += " Review metadata could not be retrieved; affected statuses are marked Unavailable."
    return Report("Event History Report", "event_history", EVENT_COLUMNS,
                  tuple(rows), source, scope, note, True)


def table_report(frame, title, slug, source, scope, note, detailed=False):
    """Take the displayed dataset as a snapshot; exports are never DB writes."""
    out = frame.copy()
    if "Dataset" not in out.columns:
        out.insert(0, "Dataset", source)
    rows = tuple(tuple(_value(v) for v in row) for row in out.itertuples(index=False, name=None))
    return Report(title, slug, tuple(str(c) for c in out.columns), rows, source, scope,
                  GENERAL_NOTE + " " + note, detailed)


def _info(report, created):
    return (
        ("Project", PROJECT_TITLE),
        ("Report", report.title),
        ("Dataset", report.source),
        ("Exported (MYT)", created.astimezone(MYT).strftime("%d %b %Y, %H:%M:%S")),
        ("Records", str(len(report.rows))),
        ("Scope", report.scope),
        ("Interpretation", report.note),
    )


def _csv(report):
    out = StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow([_spreadsheet_safe(c) for c in report.columns])
    writer.writerows([_spreadsheet_safe(v) for v in row] for row in report.rows)
    # UTF-8 BOM allows Excel on Windows to recognise international characters.
    return out.getvalue().encode("utf-8-sig")


def _excel(report, created):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    book.properties.title = report.title
    book.properties.subject = PROJECT_TITLE
    ws = book.active
    ws.title = "Records"

    def literal_cell(cell, value):
        value = _value(value)
        if isinstance(value, str):
            value = _xml_text(value)
            if len(value) > 32767:
                raise ValueError("An export field exceeds Excel's cell limit. Choose CSV, Word or PDF.")
            cell.value = value
            # Explicitly store user text as a string, even when it begins with '='.
            cell.data_type = "s"
        else:
            cell.value = value

    def header(sheet):
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor=NAVY)
            cell.font = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.row_dimensions[1].height = 29

    for i, col in enumerate(report.columns, 1):
        literal_cell(ws.cell(1, i), col)
    for i, row in enumerate(report.rows, 2):
        line_count = 1
        for j, value in enumerate(row, 1):
            cell = ws.cell(i, j)
            literal_cell(cell, value)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.font = Font(name="Calibri", color=NAVY, size=11)
            if i % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F2F6F8")
            if isinstance(cell.value, str):
                cap = 72 if report.detailed and report.columns[j-1] in ("Original message", "Review note", "Inputs JSON", "Explanation JSON") else 28
                line_count = max(line_count, sum(max(1, math.ceil(len(line)/cap)) for line in cell.value.splitlines() or [""]))
        ws.row_dimensions[i].height = min(230, max(19, line_count * 16 + 4))
    for i, col in enumerate(report.columns, 1):
        widest = max([len(col), *[len(str(row[i-1])) for row in report.rows]])
        width = max(14, min(35, widest+3))
        if col in ("Original message", "Review note", "Inputs JSON", "Explanation JSON"):
            width = 72
        ws.column_dimensions[get_column_letter(i)].width = width
    header(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ws.sheet_view.showGridLines = False

    info = book.create_sheet("Report Information")
    info.append(["Field", "Value"])
    for i, row in enumerate(_info(report, created), 2):
        for j, value in enumerate(row, 1):
            literal_cell(info.cell(i, j), value)
            info.cell(i, j).alignment = Alignment(vertical="top", wrap_text=True)
        info.row_dimensions[i].height = max(20, math.ceil(len(row[1])/95)*17+5)
    header(info)
    info.column_dimensions["A"].width = 24
    info.column_dimensions["B"].width = 100
    info.sheet_view.showGridLines = False
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def _word(report, created):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    doc = Document()
    doc.core_properties.title = report.title
    doc.core_properties.subject = PROJECT_TITLE
    page = doc.sections[0]
    page.page_width = Inches(8.27)
    page.page_height = Inches(11.69)
    page.left_margin = page.right_margin = Inches(0.65)
    page.top_margin = page.bottom_margin = Inches(0.70)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    normal.font.color.rgb = RGBColor.from_string(NAVY)
    normal.paragraph_format.space_after = Pt(5)
    for name, colour in (("Title", NAVY), ("Heading 1", TEAL), ("Heading 2", TEAL)):
        doc.styles[name].font.color.rgb = RGBColor.from_string(colour)
        doc.styles[name].font.name = "Calibri"
    page.header.paragraphs[0].text = "INDUSTRIAL SAFETY  |  EXPLAINABLE AI MONITORING"
    footer = page.footer.paragraphs[0]
    footer.add_run("Industrial Safety  ·  " + report.source + "  ·  Page ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    doc.add_heading(report.title, 0)
    doc.add_paragraph(PROJECT_TITLE)
    for label, value in _info(report, created)[2:]:
        p = doc.add_paragraph()
        p.add_run(label + ": ").bold = True
        p.add_run(_xml_text(value))
    doc.add_heading("Records", 1)
    if report.detailed:
        # Full-width paragraphs keep long evidence and notes readable and allow
        # them to flow across pages without shrinking or truncating.
        for i, row in enumerate(report.rows, 1):
            doc.add_heading(f"Record {i} · {_xml_text(row[0])} #{_xml_text(row[1])}", 2)
            for col, value in zip(report.columns, row):
                p = doc.add_paragraph()
                p.add_run(col + ": ").bold = True
                p.add_run(_xml_text(value) if _value(value) != "" else "—")
    else:
        table = doc.add_table(rows=1, cols=len(report.columns))
        table.style = "Table Grid"
        trpr = table.rows[0]._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:tblHeader"))
        for cell, value in zip(table.rows[0].cells, report.columns):
            cell.text = _xml_text(value)
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), NAVY)
            cell._tc.get_or_add_tcPr().append(shade)
            run = cell.paragraphs[0].runs[0]
            run.bold = True
            run.font.color.rgb = RGBColor.from_string("FFFFFF")
            run.font.size = Pt(9)
        for row in report.rows:
            for cell, value in zip(table.add_row().cells, row):
                cell.text = _xml_text(value)
                for run in cell.paragraphs[0].runs:
                    run.font.size = Pt(9)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def _pdf(report, created):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import matplotlib

    # Matplotlib is already used by the dashboard and ships these fonts, so
    # PDF output remains offline and supports the common Unicode characters.
    font_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    regular, bold = "ConsoleSans", "ConsoleSansBold"
    if regular not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(regular, str(font_dir/"DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont(bold, str(font_dir/"DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(regular, normal=regular, bold=bold, italic=regular, boldItalic=bold)
    ink = colors.HexColor("#"+NAVY)
    teal = colors.HexColor("#"+TEAL)
    body = ParagraphStyle("Body", fontName=regular, fontSize=9, leading=13,
                          textColor=ink, spaceAfter=5, splitLongWords=True)
    heading = ParagraphStyle("Title", parent=body, fontName=bold, fontSize=20, leading=25, spaceAfter=10)
    sub = ParagraphStyle("Subheading", parent=body, fontName=bold, textColor=teal,
                         fontSize=11, leading=15, spaceBefore=10, spaceAfter=6, keepWithNext=True)
    small = ParagraphStyle("Cell", parent=body, fontSize=8, leading=11, spaceAfter=0)
    th = ParagraphStyle("TableHeader", parent=small, fontName=bold, textColor=colors.white)

    def text(value):
        return escape(_xml_text(value)).replace("\n", "<br/>")

    out = BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, rightMargin=38, leftMargin=38, topMargin=46, bottomMargin=42,
                            title=report.title, author="Industrial Safety",
                            subject=PROJECT_TITLE)
    story = [Paragraph(text(report.title), heading), Paragraph(text(PROJECT_TITLE), body)]
    for label, value in _info(report, created)[2:]:
        story.append(Paragraph("<b>"+text(label)+":</b> "+text(value), body))
    story.append(Paragraph("Records", sub if report.detailed else ParagraphStyle("Table Section", parent=sub, keepWithNext=False)))
    if report.detailed:
        for i, row in enumerate(report.rows, 1):
            story.append(Paragraph(f"Record {i} · {text(row[0])} #{text(row[1])}", sub))
            for col, value in zip(report.columns, row):
                story.append(Paragraph("<b>"+text(col)+":</b> "+(text(value) if _value(value)!="" else "—"), body))
            story.append(Spacer(1, 5))
    else:
        data = [[Paragraph(text(c), th) for c in report.columns]]
        data.extend([Paragraph(text(v), small) for v in row] for row in report.rows)
        table = LongTable(data, colWidths=[doc.width/len(report.columns)]*len(report.columns),
                          repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), ink),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F2F6F8")]),
            ("VALIGN", (0,0), (-1,-1), "TOP"),
            ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#DBE3EC")),
            ("TOPPADDING", (0,0), (-1,-1), 5),
            ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ]))
        story.append(table)

    def page_footer(canvas, d):
        canvas.saveState()
        canvas.setFont(regular, 8)
        canvas.setFillColor(ink)
        canvas.drawString(d.leftMargin, A4[1]-25, "INDUSTRIAL SAFETY  |  EXPLAINABLE AI MONITORING")
        canvas.drawString(d.leftMargin, 21, "Dataset: " + report.source)
        canvas.drawRightString(A4[0]-d.rightMargin, 21, f"Page {d.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    return out.getvalue()


def build_export(report, selected_format, created=None):
    """Return real file bytes, file name and MIME type; no disk or DB changes."""
    if selected_format not in FORMATS:
        raise ValueError("Choose an available export format.")
    if not report.rows:
        raise ValueError("There are no matching records to export.")
    if any(len(row) != len(report.columns) for row in report.rows):
        raise ValueError("Export columns do not match the records.")
    created = created or datetime.now(MYT)
    extension, mime = FORMATS[selected_format]
    writer = {"xlsx":_excel, "docx":_word, "pdf":_pdf}.get(extension)
    content = _csv(report) if writer is None else writer(report, created)
    source = re.sub(r"[^a-z0-9]+", "_", report.source.lower()).strip("_")
    stamp = created.astimezone(MYT).strftime("%Y%m%d_%H%M%S")
    return content, f"{report.slug}_{source}_{stamp}.{extension}", mime


def export_controls(st, report, key):
    """Native format selector and explicit snapshot preparation.

    A prepared file remains stable while new telemetry arrives. Changing dataset,
    filters or format invalidates it. No optional package is imported until needed.
    """
    state_key = key + "_prepared_export"
    if not report.rows:
        st.session_state.pop(state_key, None)
        st.caption("No matching records to export.")
        return
    st.markdown("**Export records**")
    st.caption(f"{len(report.rows)} matching loaded records · {report.source} · MYT. "
               "Prepare a snapshot, then download it.")
    format_col, prepare_col = st.columns([2, 1], vertical_alignment="bottom")
    selected = format_col.selectbox("Export format", list(FORMATS), key=key+"_format")
    signature = (report.slug, report.source, report.scope, report.note, selected)
    stored = st.session_state.get(state_key)
    if stored and stored["signature"] != signature:
        st.session_state.pop(state_key, None)
        stored = None
    if prepare_col.button("Prepare Export", type="primary", use_container_width=True, key=key+"_prepare"):
        st.session_state.pop(state_key, None)
        stored = None
        try:
            created = datetime.now(MYT)
            data, name, mime = build_export(report, selected, created)
            stored = {"signature":signature, "data":data, "name":name, "mime":mime,
                      "count":len(report.rows), "time":created.strftime("%d %b %Y, %H:%M:%S")}
            st.session_state[state_key] = stored
        except ImportError:
            st.error("This format needs an optional package. Run: python -m pip install openpyxl python-docx reportlab. CSV remains available.")
        except Exception as exc:
            st.error(f"Could not prepare the export: {exc}")
    if stored:
        st.caption(f"Prepared snapshot: {stored['count']} records · {stored['time']} MYT. Prepare again for newer records.")
        st.download_button("Download "+selected, data=stored["data"], file_name=stored["name"],
                           mime=stored["mime"], key=key+"_download", use_container_width=True)
