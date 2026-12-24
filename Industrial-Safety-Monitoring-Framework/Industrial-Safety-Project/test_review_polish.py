"""Regression coverage for four local review actions, draft UI and legacy storage."""
import csv
from contextlib import nullcontext
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import event_review as er
import review_ui as ru
import ui_style
import export_reports
from test_export_reports import FakeUI

class ReviewPolishTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.live=Path(self.tmp.name)/"live.db"
        self.test=Path(self.tmp.name)/"test.db"
        patches=patch.multiple(database,LIVE_DB=self.live,TEST_DB=self.test,DB_NAME=self.live)
        patches.start()
        self.addCleanup(patches.stop)
        database.initialize_database(self.live)
        database.initialize_database(self.test)

    def insert(self,severity="High"):
        return database.insert_alert("Vibration Event",severity,"Original evidence",db_path=self.live)

    def legacy(self):
        ident=self.insert()
        with sqlite3.connect(self.live) as conn:
            conn.execute(er.DDL)
            conn.execute("INSERT INTO console_event_reviews(alert_id,action,note,reviewed_at) VALUES (?,'Acknowledged','old note','2026-12-20 01:02:03')",(ident,))
        return ident

    def test_legacy_data_preserved_and_duplicate_rejected(self):
        legacy=self.legacy()
        new=self.insert()
        before=database.get_alerts(db_path=self.live)
        with sqlite3.connect(self.live) as conn:
            old_rows=conn.execute("SELECT * FROM console_event_reviews").fetchall()
        er.review_event(new,"Escalated","Inspect motor mounting")
        self.assertEqual(er.reviews()[legacy],("Acknowledged","old note","2026-12-20 01:02:03"))
        self.assertEqual(er.reviews()[new][:2],("Escalated","Inspect motor mounting"))
        self.assertEqual(before,database.get_alerts(db_path=self.live))
        with sqlite3.connect(self.live) as conn:
            self.assertEqual(old_rows,conn.execute("SELECT * FROM console_event_reviews").fetchall())
        with self.assertRaises(ValueError):
            er.review_event(legacy,"No action required","Reason")

    def test_four_actions_and_pending_escalation_counts(self):
        ids=[self.insert() for _ in range(5)]
        for ident,action in zip(ids,er.REVIEW_ACTIONS):
            er.review_event(ident,action,"Inspection note" if action in er.REASON_REQUIRED else "")
        self.assertEqual(er.review_counts(),(1,1,1))
        self.assertEqual([er.reviews()[ident][0] for ident in ids[:4]],list(er.REVIEW_ACTIONS))
        self.assertIn("1 escalated",ui_style.summary_html([],[]))
        with self.assertRaises(ValueError):
            er.review_event(ids[1],"Acknowledged")

    def test_notes_required_and_input_bounds(self):
        ident=self.insert()
        for action in er.REASON_REQUIRED:
            with self.assertRaises(ValueError):
                er.review_event(ident,action,"   ")
        with self.assertRaises(ValueError):
            er.review_event(ident,"Acknowledged","x"*1001)
        self.assertEqual(er.reviews(),{})

    def test_review_cannot_write_test_database(self):
        ident=database.insert_alert("Simulated Risk","High","Test",status="Test",db_path=self.test)
        with self.assertRaises(ValueError):
            er.review_event(ident,"Escalated","Inspect",path=self.test)
        with sqlite3.connect(self.test) as conn:
            self.assertFalse(er._has_table(conn,er.DECISION_TABLE))

    def test_new_actions_in_date_filtered_exports(self):
        one=self.insert();two=self.insert()
        er.review_event(one,"Escalated","Local follow-up")
        er.review_event(two,"No action required","Routine test checked")
        rows=[["Live",*r] for r in database.get_alerts(db_path=self.live)]
        report=export_reports.event_report(rows,er.reviews(),"Live records","Today (MYT)")
        self.assertIn("not dispatched notifications",report.note)
        actual=list(csv.DictReader(io.StringIO(export_reports.build_export(report,"CSV (.csv)")[0].decode("utf-8-sig"))))
        self.assertEqual({r["Review status"] for r in actual},{"Escalated","No action required"})
        self.assertEqual({r["Original status"] for r in actual},{"Pending"})
        for status in ("Escalated","No action required"):
            ui=FakeUI()
            ui.options={"Review status":status}
            ui.prepare=True
            ui_style.show_events(ui,rows,"history",review_workflow=True)
            raw=ui.downloads[-1][1]["data"].decode("utf-8-sig")
            parsed=list(csv.DictReader(io.StringIO(raw)))
            self.assertEqual(len(parsed),1)
            self.assertEqual(parsed[0]["Review status"],status)
        self.assertIn('class="is-badge escalated"',ui_style.event_table_html(er.effective_records(rows,er.reviews())))

class ReviewDraftTests(unittest.TestCase):
    def test_draft_cancel_duplicate_tags_and_action_reset(self):
        state={}
        ru.clear_draft(state,"a")
        state["a_confirm"]=True
        ru.append_note(state,"a","Routine test")
        self.assertEqual(state["a_note"],"Routine test")
        self.assertFalse(state["a_confirm"])
        ru.append_note(state,"a","Routine test")
        self.assertEqual(state["a_note"],"Routine test")
        ru.append_note(state,"a","Confirmed reading")
        self.assertEqual(state["a_note"],"Routine test; Confirmed reading")
        state["a_confirm"]=True
        ru.set_action(state,"a","Escalated")
        self.assertFalse(state["a_confirm"])
        self.assertEqual(state["a_action"],"Escalated")
        ru.clear_draft(state,"a")
        self.assertEqual(state["a_note"],"")
        self.assertEqual(state["a_action"],"Acknowledged")
        self.assertFalse(state["a_confirm"])

    def test_quick_tag_limit(self):
        state={"a_note":"x"*995,"a_confirm":True}
        ru.append_note(state,"a","Under inspection")
        self.assertEqual(len(state["a_note"]),995)
        self.assertIn("limit",state["a_draft_notice"])

class ReviewUIStub:
    """Model native widget outcomes and callbacks, without a Streamlit server."""
    def __init__(self):
        self.session_state={}
        self.buttons={}
        self.clicked=None
        self.errors=[]
        self.reruns=0
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def columns(self,n,**kw):return [self]*(n if isinstance(n,int) else len(n))
    def container(self,**kw):return nullcontext(self)
    def markdown(self,*a,**kw):pass
    def caption(self,*a,**kw):pass
    def warning(self,*a,**kw):pass
    def error(self,msg):self.errors.append(msg)
    def button(self,label,**kw):
        self.buttons[label]=kw
        return self.clicked==label and not kw.get("disabled",False)
    def text_area(self,*a,**kw):return self.session_state[kw["key"]]
    def checkbox(self,*a,**kw):return self.session_state[kw["key"]]
    def rerun(self):self.reruns+=1
    def callback(self,label):
        kw=self.buttons[label]
        kw["on_click"](*kw["args"])

class ControlTests(unittest.TestCase):
    def test_native_review_controls_confirm_and_save(self):
        ui=ReviewUIStub()
        rec=["Live",42,"Vibration Event","Info","Evidence","Pending","2026-12-23 01:00:00"]
        with patch.object(er,"review_event") as review:
            ru.render_review(ui,rec,"history")
            self.assertTrue(ui.buttons["Save review"]["disabled"])
            ui.callback("Escalate Issue")
            ru.render_review(ui,rec,"history")
            self.assertTrue(ui.buttons["Save review"]["disabled"])
            ui.callback("+ Under inspection")
            ru.render_review(ui,rec,"history")
            self.assertTrue(ui.buttons["Save review"]["disabled"])
            ui.session_state["history_review_42_confirm"]=True
            ui.session_state["history_export_prepared_export"]={"old":"snapshot"}
            ui.clicked="Save review"
            ru.render_review(ui,rec,"history")
            review.assert_called_once_with(42,"Escalated","Under inspection")
            self.assertEqual(ui.reruns,1)
            self.assertNotIn("history_export_prepared_export",ui.session_state)
            self.assertIn("Escalated",ui.session_state["history_review_success"])

    def test_cancel_does_not_save(self):
        ui=ReviewUIStub()
        rec=["Live",42,"Vibration Event","Info","Evidence","Pending","2026-12-23 01:00:00"]
        with patch.object(er,"review_event") as review:
            ru.render_review(ui,rec,"history")
            ui.callback("False Positive")
            ru.render_review(ui,rec,"history")
            ui.callback("+ False alarm")
            ui.callback("Cancel")
            ru.render_review(ui,rec,"history")
            self.assertEqual(ui.session_state["history_review_42_note"],"")
            self.assertEqual(ui.session_state["history_review_42_action"],"Acknowledged")
            review.assert_not_called()

if __name__=="__main__":
    unittest.main()
