"""Run from the project root: python -m unittest test_history_filters -v"""
import csv
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch

import database
import history_filters as hf
from test_export_reports import FakeUI, RAW, REVIEW
import ui_style

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.live=Path(self.tmp.name)/"live.db"
        self.test=Path(self.tmp.name)/"test.db"
        self.patch=patch.multiple(database,LIVE_DB=self.live,TEST_DB=self.test,DB_NAME=self.live)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        database.initialize_database(self.live)
        database.initialize_database(self.test)

    def insert_event(self,stamp,path=None):
        with sqlite3.connect(path or self.live) as conn:
            return conn.execute("INSERT INTO alerts(alert_type,severity,message,status,recorded_at) VALUES ('Vibration Event','Info','Evidence','Pending',?)",(stamp,)).lastrowid

    def test_myt_day_boundaries(self):
        before=self.insert_event("2026-12-22 15:59:59")
        first=self.insert_event("2026-12-22 16:00:00")
        midday=self.insert_event("2026-12-23T12:00:00+08:00")
        last=self.insert_event("2026-12-23 15:59:59")
        after=self.insert_event("2026-12-23 16:00:00")
        unknown=self.insert_event("not a date")
        p=hf.Period("Daily",date(2026,12,23),date(2026,12,23))
        result=hf.load_history(self.live,"events",p)
        self.assertEqual([r[0] for r in result.rows],[last,midday,first])
        self.assertEqual(result.total,3)
        self.assertIn("23 Dec 2026",result.scope)

    def test_old_history_beyond_latest_100(self):
        old=self.insert_event("2026-11-05 00:00:00")
        with sqlite3.connect(self.live) as conn:
            conn.executemany("INSERT INTO alerts(alert_type,severity,message,recorded_at) VALUES ('Vibration Event','Info','New',?)",[("2026-12-23 00:00:00",)]*120)
        recent=hf.load_history(self.live,"events",hf.Period("Latest 100"))
        self.assertEqual(len(recent.rows),100)
        self.assertNotIn(old,[r[0] for r in recent.rows])
        month=hf.load_history(self.live,"events",hf.month_period(2026,11))
        self.assertEqual([r[0] for r in month.rows],[old])
        self.assertEqual(month.total,1)

    def test_month_leap_and_year_end(self):
        leap=hf.month_period(2024,2)
        self.assertEqual(leap.end,date(2024,2,29))
        self.assertEqual(leap.bounds_utc[1],"2024-02-29T16:00:00+00:00")
        year=hf.month_period(2026,12)
        self.assertEqual(year.bounds_utc[1],"2026-12-31T16:00:00+00:00")

    def test_custom_range_and_reversed(self):
        stamp=self.insert_event("2026-12-24 15:59:59")
        after=self.insert_event("2026-12-24 16:00:00")
        period=hf.Period("Custom range",date(2026,12,23),date(2026,12,24))
        result=hf.load_history(self.live,"events",period)
        self.assertEqual([r[0] for r in result.rows],[stamp])
        with self.assertRaises(ValueError):
            hf.Period("Custom range",date(2026,12,24),date(2026,12,23))
        with self.assertRaises(ValueError):
            hf.Period("Monthly")

    def test_limit_and_count_disclosed(self):
        for i in range(3):
            self.insert_event(f"2026-12-23 01:00:0{i}")
        with patch.dict(hf.LIMITS,events=2):
            result=hf.load_history(self.live,"events",hf.month_period(2026,12))
        self.assertEqual(result.total,3)
        self.assertEqual(len(result.rows),2)
        self.assertTrue(result.capped)
        ui=FakeUI()
        result.show_count(ui)
        self.assertIn("3 records",ui.messages[0])
        self.assertIn("newest 2",ui.messages[0])
        self.assertIn("Up to 2",result.scope)

    def test_source_isolation_and_readonly(self):
        self.insert_event("2026-12-23 01:00:00",self.test)
        period=hf.month_period(2026,12)
        self.assertEqual(hf.load_history(self.live,"events",period).rows,[])
        self.assertEqual(len(hf.load_history(self.test,"events",period).rows),1)
        missing=Path(self.tmp.name)/"missing.db"
        with self.assertRaises(sqlite3.OperationalError):
            hf.load_history(missing,"events",period)
        self.assertFalse(missing.exists())

    def test_scenario_linked_history(self):
        with sqlite3.connect(self.test) as conn:
            reading=conn.execute("INSERT INTO sensor_readings(temperature,humidity,gas_raw,vibration,recorded_at) VALUES (30,80,NULL,1,'2026-12-23 01:00:00')").lastrowid
            ppe=conn.execute("INSERT INTO ppe_detections(compliant_count,violation_count,recorded_at) VALUES (1,0,'2026-12-23 01:00:00')").lastrowid
            run=conn.execute("INSERT INTO simulation_runs(reading_id,detection_id,classification,class_score,inputs_json,explanation_json,recorded_at) VALUES (?,?,'Low',.9,'{}','{}','2026-12-23 01:00:00')",(reading,ppe)).lastrowid
        period=hf.month_period(2026,12)
        self.assertEqual(hf.load_history(self.test,"sensor",period,test_source=True).rows[0][-1],f"Scenario #{run}")
        self.assertEqual(hf.load_history(self.test,"ppe",period,test_source=True).rows[0][-1],f"Scenario #{run}")
        self.assertEqual(hf.load_history(self.test,"runs",period).rows[0][0],run)

class ExportDateTests(unittest.TestCase):
    def test_date_scope_invalidates_snapshot(self):
        import event_review
        ui=FakeUI()
        ui.prepare=True
        with patch.object(event_review,"reviews",return_value=REVIEW):
            ui_style.show_events(ui,RAW,"history",review_workflow=True,history_scope="Daily: 23 Dec 2026")
            self.assertEqual(len(ui.downloads),1)
            self.assertIn("Daily: 23 Dec 2026",ui.session_state["history_export_prepared_export"]["signature"][2])
            ui.prepare=False
            ui_style.show_events(ui,RAW,"history",review_workflow=True,history_scope="Monthly: Dec 2026")
            self.assertEqual(len(ui.downloads),1)
            self.assertNotIn("history_export_prepared_export",ui.session_state)

    def test_paginated_event_exports_all_matching_rows(self):
        ui=FakeUI()
        raw=[("Test",n,"Simulated Risk","High","Evidence","Test","2026-12-23 01:00:00") for n in range(1,61)]
        ui.prepare=True
        ui_style.show_events(ui,raw,"history",limit=30,review_workflow=True,history_scope="Selected date range")
        rows=list(csv.DictReader(io.StringIO(ui.downloads[-1][1]["data"].decode("utf-8-sig"))))
        self.assertEqual(len(rows),60)
        self.assertTrue(any("1–30 of 60" in m for m in ui.messages))

if __name__=="__main__":
    unittest.main()
