import unittest
import ui_style as ui
class StyleTests(unittest.TestCase):
    def test_signed_chart(self):
        markup=ui.shap_html(["Gas","PPE"],[-.12,.22],"High")
        self.assertIn("-12.00 pp",markup)
        self.assertIn("+22.00 pp",markup)
        self.assertIn('class="is-bar neg"',markup)
        self.assertIn('class="is-axis"',markup)
        self.assertLess(markup.index("PPE"),markup.index("Gas"))
    def test_zero_contributions(self):
        markup=ui.shap_html(["A","B"],[0,0],"Low")
        self.assertIn("width:0.0000%",markup)
    def test_escape_dynamic_content(self):
        value='<img src=x onerror=alert(1)>'
        markup=ui.kpis_html([(value,value,value)])
        self.assertNotIn(value,markup)
        self.assertIn("&lt;img",markup)
        markup=ui.event_table_html([("Test",1,value,"Info",value,"Test","2026-12-23 06:00:00")])
        self.assertNotIn(value,markup)
    def test_event_summaries(self):
        event,summary=ui.event_summary("Presentation demo event","Low",'DEMO ONLY: {"source":"synthetic_demo","run_id":7}')
        self.assertEqual(event,"Scenario completed")
        self.assertIn("Run #7",summary)
        self.assertNotIn("DEMO ONLY",summary)
        event,summary=ui.event_summary("Demo indicator request","Info","DEMO ONLY: event #39; Green; Broker acknowledged command; verify the physical indicator")
        self.assertIn("device unverified",summary)
        event,summary=ui.event_summary("Simulated Risk","High",'SIMULATION ONLY: {"classification":"High","class_score":0.998}')
        self.assertIn("99.8%",summary)
    def test_malaysia_time(self):
        self.assertEqual(ui.myt("2026-12-23 06:45:04"),"23 Dec 2026, 14:45:04")
    def test_bad_timestamp(self):
        self.assertEqual(ui.myt("not a timestamp"),"Unknown")
if __name__=="__main__":unittest.main()
