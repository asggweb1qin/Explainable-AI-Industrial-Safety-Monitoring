"""Regression tests for the display-only relative ADC scale."""
import csv
import io
import unittest
import pandas as pd
from gas_signal import ADC_MAX, INTERPRETATION, PERCENT_COLUMN, gas_kpi, gas_percent, add_gas_percent
from ui_style import kpis_html
from export_reports import table_report, build_export, FORMATS


class GasSignalTests(unittest.TestCase):
    def test_conversion(self):
        self.assertEqual(gas_percent(0), 0)
        self.assertAlmostEqual(gas_percent(304), 7.4236874, places=6)
        self.assertEqual(gas_percent(ADC_MAX), 100)

    def test_invalid_and_scenario(self):
        for bad in (None, float("nan"), float("inf"), -1, 4096, 5.5, "bad", True, pd.NA):
            with self.subTest(raw=bad):
                self.assertIsNone(gas_percent(bad))
                self.assertEqual(gas_kpi(bad)[1], "—")
        self.assertIsNone(gas_percent(304, scenario=True))
        self.assertEqual(gas_kpi(304, scenario=True)[1], "—")

    def test_zero_and_saturation_labelled(self):
        self.assertIn("Measurement limited", gas_kpi(0)[2])
        self.assertIn("ADC scale limit", gas_kpi(4095)[2])
        self.assertIn("Test ADC", gas_kpi(304,test=True)[2])
        self.assertNotIn("Safe", gas_kpi(0)[2])

    def test_card_markup(self):
        html=kpis_html([gas_kpi(304), ("Temperature","30 °C","DHT22")])
        self.assertIn('7.4%',html)
        self.assertIn('ADC 304 / 4,095',html)
        self.assertIn('width:7.4237%',html)
        self.assertEqual(html.count('class="is-gas-meter"'),1)
        self.assertNotIn('is-gas-meter',kpis_html([gas_kpi(None)]))

    def test_history_preserves_raw_and_excludes_scenario(self):
        frame=pd.DataFrame({"reading_id":[4,3,2,1],"gas_raw":[304,0,99,None],
                            "source":["Test telemetry","Test telemetry","Scenario #7","Test telemetry"]},
                           index=[8,6,4,2])
        original=frame.copy(deep=True)
        out=add_gas_percent(frame)
        pd.testing.assert_frame_equal(original,frame)
        self.assertEqual(out[PERCENT_COLUMN].iloc[0],7.42)
        self.assertEqual(out[PERCENT_COLUMN].iloc[1],0)
        self.assertTrue(out[PERCENT_COLUMN].iloc[2:].isna().all())
        self.assertTrue(add_gas_percent(frame.iloc[:0]).empty)

    def test_export_numeric_and_blank_values(self):
        readings=pd.DataFrame({"reading_id":[2,1],"gas_raw":[304,None]})
        out=add_gas_percent(readings).rename(columns={"reading_id":"ID","gas_raw":"Raw ADC",PERCENT_COLUMN:"ADC scale (%)"})
        report=table_report(out,"Sensor Reading History","sensor_history","Live records","Latest 100",INTERPRETATION)
        self.assertEqual(report.rows[0][2:],(304.0,7.42))
        self.assertEqual(report.rows[1][2:],("",""))
        self.assertIn("not gas concentration",report.note)
        for name in FORMATS:
            with self.subTest(format=name):
                data,filename,mime=build_export(report,name)
                self.assertGreater(len(data),0)
                if name.startswith("CSV"):
                    rows=list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
                    self.assertEqual(rows[0]["ADC scale (%)"],"7.42")
                    self.assertEqual(rows[1]["ADC scale (%)"],"")
                elif name.startswith("Excel"):
                    from openpyxl import load_workbook
                    ws=load_workbook(io.BytesIO(data))["Records"]
                    self.assertEqual(ws["D2"].value,7.42)
                    self.assertIsNone(ws["D3"].value)


if __name__=="__main__":
    unittest.main()
