"""Run with python -m unittest test_export_reports -v after installing formats."""
import csv
import io
import unittest
from datetime import datetime
from dataclasses import replace
from contextlib import nullcontext
from unittest.mock import patch
import pandas as pd

import export_reports as er
import ui_style

STAMP = datetime(2026, 12, 23, 18, 0, tzinfo=er.MYT)
RAW = [
    ("Live", 7, "PPE Violation", "High", "Original message: <tag> & evidence 30 °C.", "Pending", "2026-12-23T08:20:00Z"),
    ("Test", 7, "Simulated Risk", "High", "Synthetic inputs", "Test", "2026-12-23T08:21:00Z"),
]
REVIEW = {7: ("Acknowledged", "=1+1", "2026-12-23T08:30:00Z")}
REPORT = er.event_report(RAW, REVIEW, "Live and test records", "Latest 100 loaded, matching records")


class ExportTests(unittest.TestCase):
    def test_csv_and_review_isolation(self):
        data, name, mime = er.build_export(REPORT, "CSV (.csv)", STAMP)
        records = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["Review status"], "Acknowledged")
        self.assertEqual(records[0]["Original status"], "Pending")
        self.assertEqual(records[0]["Review note"], "'=1+1")
        self.assertEqual(records[0]["Reviewed at (MYT)"], "23 Dec 2026, 16:30:00")
        self.assertEqual(records[0]["Original message"], RAW[0][4])
        self.assertEqual(records[1]["Review status"], "Test")
        self.assertEqual(records[1]["Review note"], "")
        self.assertEqual(name, "event_history_live_and_test_records_20261223_180000.csv")
        self.assertEqual(mime, "text/csv")

    def test_unavailable_review_is_labelled(self):
        r = er.event_report(RAW, {}, "Live and test records", "Matching", False)
        self.assertEqual(r.rows[0][5], "Unavailable")
        self.assertEqual(r.rows[1][5], "Test")
        self.assertIn("Review metadata could not be retrieved", r.note)

    def test_excel_format_and_literal_values(self):
        from openpyxl import load_workbook
        data, name, mime = er.build_export(REPORT, "Excel (.xlsx)", STAMP)
        wb = load_workbook(io.BytesIO(data))
        ws = wb["Records"]
        self.assertEqual(ws.max_row, 3)
        self.assertEqual(ws["B2"].value, 7)
        self.assertEqual(ws["G2"].value, "=1+1")
        self.assertEqual(ws["G2"].data_type, "s")
        self.assertEqual(ws["J2"].value, RAW[0][4])
        self.assertEqual(ws["F3"].value, "Test")
        self.assertEqual(ws.freeze_panes, "A2")
        self.assertEqual(ws.auto_filter.ref, "A1:J3")
        self.assertEqual(wb["Report Information"]["B2"].value, er.PROJECT_TITLE)
        self.assertTrue(name.endswith(".xlsx"))
        self.assertEqual(mime, er.FORMATS["Excel (.xlsx)"][1])

    def test_word_contains_full_evidence(self):
        from docx import Document
        data, name, mime = er.build_export(REPORT,"Word (.docx)",STAMP)
        doc=Document(io.BytesIO(data))
        text="\n".join(p.text for p in doc.paragraphs)
        self.assertIn(er.PROJECT_TITLE,text)
        self.assertIn(RAW[0][4],text)
        self.assertIn("Review note: =1+1",text)
        self.assertIn("Review status: Test",text)
        self.assertIn("Records: 2",text)
        self.assertTrue(name.endswith(".docx"))

    def test_pdf_formats_and_full_evidence(self):
        data, name, mime=er.build_export(REPORT,"PDF (.pdf)",STAMP)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertEqual(mime,"application/pdf")
        self.assertTrue(name.endswith(".pdf"))
        try:
            from pypdf import PdfReader
        except ImportError:
            return
        text="\n".join(p.extract_text() for p in PdfReader(io.BytesIO(data)).pages)
        self.assertIn("Event History Report",text)
        self.assertIn("Original message: <tag> & evidence 30 °C.",text)
        self.assertIn("Review note: =1+1",text)
        self.assertIn("Review status: Test",text)

    def test_sensor_values_and_missing(self):
        frame=pd.DataFrame({"ID":[3,4],"Temperature (°C)":[30.2,30.3],"Raw ADC":[None,0]})
        report=er.table_report(frame,"Sensor Reading History","sensor_history","Live records","Latest 100","Raw ADC")
        from openpyxl import load_workbook
        x=load_workbook(io.BytesIO(er.build_export(report,"Excel (.xlsx)",STAMP)[0]))
        self.assertEqual(x["Records"]["A2"].value,"Live records")
        self.assertEqual(x["Records"]["C2"].value,30.2)
        self.assertIsNone(x["Records"]["D2"].value)
        self.assertEqual(x["Records"]["D3"].value,0)
        self.assertEqual(frame.columns.tolist(),["ID","Temperature (°C)","Raw ADC"])
        from docx import Document
        d=Document(io.BytesIO(er.build_export(report,"Word (.docx)",STAMP)[0]))
        self.assertEqual(d.tables[0].cell(2,3).text,"0.0")

    def test_large_pdf_paginates(self):
        large=replace(REPORT,rows=tuple(("Live",i,"Event","Info","Original","Pending","", "", "23 Dec 2026", "Full message " + "x"*1000) for i in range(1,101)))
        data=er.build_export(large,"PDF (.pdf)",STAMP)[0]
        try:
            from pypdf import PdfReader
        except ImportError:
            return
        pdf=PdfReader(io.BytesIO(data))
        self.assertGreater(len(pdf.pages),1)
        self.assertIn("Record 100", "\n".join(p.extract_text() for p in pdf.pages))

    def test_sensor_pdf_starts_table_on_first_page(self):
        frame=pd.DataFrame({"ID":list(range(20)), "Temperature (°C)":[30.4]*20,
                            "Humidity (%)":[79.2]*20, "Raw ADC":[0]*20,
                            "Vibration":[0]*20, "Recorded (MYT)":["23 Dec 2026, 16:58:40"]*20})
        report=er.table_report(frame,"Sensor Reading History","sensor_history","Live records","Latest 100","Raw ADC")
        data=er.build_export(report,"PDF (.pdf)",STAMP)[0]
        try:
            from pypdf import PdfReader
        except ImportError:
            return
        pdf=PdfReader(io.BytesIO(data))
        self.assertIn("Raw ADC",pdf.pages[0].extract_text())
        self.assertIn("30.4",pdf.pages[0].extract_text())
        self.assertIn("19",pdf.pages[-1].extract_text())

    def test_empty_and_invalid_format(self):
        with self.assertRaises(ValueError):er.build_export(replace(REPORT,rows=()),"CSV (.csv)")
        with self.assertRaises(ValueError):er.build_export(REPORT,"unknown")


class FakeUI:
    """Small widget stub for exercising snapshot and filter wiring."""
    def __init__(self):
        self.session_state={}
        self.selected="CSV (.csv)"
        self.prepare=False
        self.downloads=[]
        self.options={}
        self.messages=[]
    def markdown(self,*a,**kw):pass
    def caption(self,*a,**kw):self.messages.append(a[0])
    def warning(self,*a,**kw):self.messages.append(a[0])
    def error(self,*a,**kw):self.messages.append(a[0])
    def columns(self,*a,**kw):return self,self
    def selectbox(self,label,options,**kw):
        if label=="Export format":return self.selected
        return self.options.get(label,options[0])
    def button(self,*a,**kw):return self.prepare
    def download_button(self, label, **kw):self.downloads.append((label,kw))
    def radio(self,label,options,**kw):return self.options.get(label,options[0])
    def checkbox(self,label,**kw):return self.options.get(label,False)
    def expander(self,*a,**kw):return nullcontext()
    def container(self,*a,**kw):return nullcontext()
    def text(self,*a,**kw):pass

class ControlTests(unittest.TestCase):
    def test_snapshot_stays_fixed_and_invalidates_on_filter(self):
        ui=FakeUI()
        er.export_controls(ui,REPORT,"demo")
        self.assertFalse(ui.downloads)
        ui.prepare=True
        er.export_controls(ui,REPORT,"demo")
        payload=ui.downloads[-1][1]["data"]
        ui.prepare=False
        er.export_controls(ui,replace(REPORT,rows=REPORT.rows[:1]),"demo")
        self.assertEqual(ui.downloads[-1][1]["data"],payload)
        count=len(ui.downloads)
        er.export_controls(ui,replace(REPORT,scope="High and pending"),"demo")
        self.assertEqual(len(ui.downloads),count)
        ui.prepare=True
        er.export_controls(ui,REPORT,"demo")
        ui.prepare=False
        ui.selected="Excel (.xlsx)"
        count=len(ui.downloads)
        er.export_controls(ui,REPORT,"demo")
        self.assertEqual(len(ui.downloads),count)

    def test_event_history_passes_only_matching_rows(self):
        import event_review
        ui=FakeUI()
        ui.options={"Event source":"Live","Severity":"High","Review status":"Acknowledged"}
        ui.prepare=True
        with patch.object(event_review,"reviews",return_value=REVIEW):
            ui_style.show_events(ui,RAW,"history",review_workflow=True,limit=1)
        data=ui.downloads[-1][1]["data"]
        rows=list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["Source"],"Live")
        self.assertEqual(rows[0]["Review status"],"Acknowledged")


if __name__=="__main__":
    unittest.main()
