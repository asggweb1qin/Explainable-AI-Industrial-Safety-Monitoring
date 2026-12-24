"""Run in project root. Uses temporary DBs only; no broker/hardware required."""
import json
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import mqtt_receiver
import mqtt_simulator


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        path = Path(self.tmp.name)
        self.live = path / "industrial_safety.db"
        self.test = path / "mqtt_test.db"
        paths = patch.multiple(database, LIVE_DB=self.live, TEST_DB=self.test, DB_NAME=self.live)
        paths.start()
        self.addCleanup(paths.stop)
        database.initialize_database(self.live)
        database.initialize_database(self.test)

    def send(self, gas, vibration, *, test_mode=False):
        topic = "industrial/test/sensors" if test_mode else "industrial/sensors"
        payload = json.dumps({"temperature": 28.5, "humidity": 65,
                              "gas_raw": gas, "vibration": vibration}).encode()
        return mqtt_receiver.process_packet(topic, payload, test_mode=test_mode)

    def count(self, db, table):
        with closing(sqlite3.connect(db)) as conn:
            return conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]

    def test_live_informational_observations_and_cooldown(self):
        self.assertEqual(self.send(0, 0)[2], [])
        self.assertEqual(self.send(5, 0)[2], [])
        events = self.send(27, 1)[2]
        self.assertEqual(set(events), {"MQ-2 Signal Change", "Vibration Event"})
        self.assertEqual(self.send(27, 1)[2], [])
        self.send(0, 0)   # immediate second delta suppressed by cooldown
        self.assertEqual(self.send(27, 1)[2], [])
        rows = database.get_alerts(db_path=self.live)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row[2] == "Info" and row[4] == "Pending" for row in rows))
        self.assertEqual(self.count(self.test, "alerts"), 0)

    def test_simulated_mqtt_isolation(self):
        for data in mqtt_simulator.SAMPLES:
            mqtt_receiver.process_packet(mqtt_simulator.TOPIC, json.dumps(data).encode(), test_mode=True)
        self.assertEqual(self.count(self.test, "sensor_readings"), len(mqtt_simulator.SAMPLES))
        rows = database.get_alerts(db_path=self.test)
        self.assertEqual({r[1] for r in rows},
                         {"Simulated MQ-2 Signal Change", "Simulated Vibration Event"})
        self.assertTrue(all(r[4] == "Test" for r in rows))
        self.assertEqual(self.count(self.live, "sensor_readings"), 0)
        with self.assertRaises(ValueError):
            mqtt_receiver.process_packet(mqtt_simulator.TOPIC, b"{}", test_mode=False)

    def test_invalid_and_missing(self):
        with self.assertRaises(ValueError):
            self.send(5000, 1)
        with self.assertRaises(ValueError):
            self.send(0, 2)
        self.assertEqual(self.count(self.live, "sensor_readings"), 0)
        self.send(None, None)
        self.assertEqual(self.send(50, 0)[2], [])

    def test_stale_previous_reading(self):
        self.send(0, 0)
        with closing(sqlite3.connect(self.live)) as conn, conn:
            conn.execute("UPDATE sensor_readings SET recorded_at='2000-01-01 00:00:00'")
        self.assertEqual(self.send(100, 0)[2], [])

    def test_legacy_storage_preserved(self):
        database.insert_ppe_detection(1, 2)
        database.insert_alert("PPE Violation", "High", "Existing PPE record")
        database.initialize_database(self.live)
        database.initialize_database(self.test)
        self.assertEqual(len(database.get_ppe_detections()), 1)
        self.assertEqual(database.get_alerts()[0][1], "PPE Violation")
        self.assertEqual(len(database.get_sensor_readings(db_path=self.test)), 0)
        with closing(database.get_connection()) as conn:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_atomic_simulation_runs(self):
        # Fixture explanations for storage testing, NOT computed SHAP results.
        expected = [
            ([25., 50., 0, 0, 0], "Low"),
            ([30., 60., 0, 0, 1], "Medium"),
            ([40., 90., 1, 1, 2], "High"),
        ]
        for values, label in expected:
            ids = database.save_simulation_run(values, 1, label, {label: 0.9},
                                                {"test_fixture": True})
            self.assertEqual(ids[1] is None, label == "Low")
        self.assertEqual(self.count(self.test, "simulation_runs"), 3)
        self.assertEqual(self.count(self.test, "sensor_readings"), 3)
        self.assertEqual(self.count(self.test, "ppe_detections"), 3)
        self.assertEqual(self.count(self.test, "alerts"), 2)
        self.assertEqual(self.count(self.live, "alerts"), 0)
        self.assertTrue(all(r[3] is None for r in database.get_sensor_readings(db_path=self.test)))
        self.assertTrue(all(json.loads(r[7])["test_fixture"] for r in database.get_simulation_runs()))
        with patch.object(database, "_insert_alert", side_effect=sqlite3.OperationalError("forced")):
            with self.assertRaises(sqlite3.OperationalError):
                database.save_simulation_run([40., 90., 1, 1, 2], 1, "High",
                                             {"High": 1.0}, {"test_fixture": True})
        self.assertEqual(self.count(self.test, "sensor_readings"), 3)
        self.assertEqual(self.count(self.test, "ppe_detections"), 3)
        self.assertEqual(self.count(self.test, "simulation_runs"), 3)

    def test_scenario_not_used_as_mqtt_baseline(self):
        self.send(250, 0, test_mode=True)
        database.save_simulation_run([40., 90., 1, 1, 2], 1, "High",
                                     {"High": 1.0}, {"test_fixture": True})
        events = self.send(300, 1, test_mode=True)[2]
        self.assertEqual(set(events),
                         {"Simulated MQ-2 Signal Change", "Simulated Vibration Event"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
