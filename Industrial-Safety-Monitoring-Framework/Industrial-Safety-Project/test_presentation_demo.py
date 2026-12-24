import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone, timedelta
import database
import presentation_demo as d

NOW = datetime(2026, 12, 23, 4, 0, 0, tzinfo=timezone.utc)
def row(idx=10, seconds=0, t=30, h=78, gas=30, vib=0):
    stamp = (NOW-timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S")
    return (idx, t, h, gas, vib, stamp)

class DemoTests(unittest.TestCase):
    def test_vibration_levels(self):
        self.assertEqual(d.bench_result([row()], d.SIGNALS[0], 1, 2, NOW), ("Low", 0))
        self.assertEqual(d.bench_result([row(vib=1), row(idx=9,seconds=3)], d.SIGNALS[0], 1, 2, NOW), ("Medium", 1))
        self.assertEqual(d.bench_result([row(vib=1), row(idx=9,seconds=3,vib=1)], d.SIGNALS[0], 1, 2, NOW), ("High", 2))

    def test_missing_gap(self):
        self.assertEqual(d.vibration_windows([row(vib=1), row(seconds=12,vib=1)]),1)
        self.assertEqual(d.vibration_windows([row(vib=1), row(seconds=3,vib=0), row(seconds=6,vib=1)]),1)

    def test_no_stale_or_future(self):
        for seconds in [11, -1]:
            self.assertEqual(d.bench_result([row(seconds=seconds)], d.SIGNALS[1], 29, 31, NOW),(None,None))

    def test_temperature_and_humidity(self):
        self.assertEqual(d.bench_result([row(t=33)], d.SIGNALS[1],30,32,NOW),("High",33))
        self.assertEqual(d.bench_result([row(h=80)], d.SIGNALS[2],79,81,NOW),("Medium",80))

    def test_missing_gas_not_green(self):
        for gas in [0,None]:
            self.assertIsNone(d.bench_result([row(gas=gas)], d.SIGNALS[3],20,40,NOW)[0])
        self.assertEqual(d.bench_result([row(gas=45)], d.SIGNALS[3],20,40,NOW),("High",45))

    def test_bad_threshold_order(self):
        self.assertEqual(d.bench_result([row()], d.SIGNALS[1],32,30,NOW),(None,None))

    def test_logging_isolation_and_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(database,"TEST_DB",Path(tmp)/"test.db"), patch.object(database,"LIVE_DB",Path(tmp)/"live.db"):
                database.initialize_database(database.TEST_DB)
                database.initialize_database(database.LIVE_DB)
                with patch.object(d,"publish_command",return_value="Mock broker acknowledged") as send:
                    d.record_demo("live_bench","High",{"reading_id":1},True,False)
                    send.assert_not_called()
                    d.record_demo("synthetic_demo","Medium",{"run_id":2},False,True)
                    send.assert_not_called()
                    result=d.record_demo("synthetic_demo","High",{"run_id":3},True,True)
                    send.assert_called_once_with("High","synthetic_demo",None)
                    self.assertEqual(result,"Mock broker acknowledged")
                    d.record_demo("manual_demo_stop","Off",{},True,False)
                    send.assert_called_with("Off","manual_demo_stop",None)
                self.assertEqual(len(database.get_alerts(db_path=database.LIVE_DB)),0)
                results=database.get_alerts(db_path=database.TEST_DB)
                self.assertTrue(all(x[4]=="Test" for x in results))
                self.assertEqual(len(results),7)

    def test_publish_error_logged(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(database,"TEST_DB",Path(tmp)/"test.db"):
            database.initialize_database(database.TEST_DB)
            with patch.object(d,"publish_command",side_effect=RuntimeError("broker refused")):
                result=d.record_demo("live_bench","High",{},True,True)
            self.assertIn("not confirmed", result)
            self.assertIn("broker refused", database.get_alerts(db_path=database.TEST_DB)[0][3])

if __name__ == "__main__":
    unittest.main()
