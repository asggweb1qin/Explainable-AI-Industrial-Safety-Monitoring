"""Backward-compatible SQLite storage for the single-station academic prototype."""
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LIVE_DB = BASE_DIR / "industrial_safety.db"
TEST_DB = BASE_DIR / "mqtt_test.db"
DB_NAME = LIVE_DB  # Kept for compatibility with existing camera modules.
FEATURES = ("temperature", "humidity", "simulated_gas_event",
            "vibration_event", "helmet_violations")


def get_connection(db_path=None):
    conn = sqlite3.connect(DB_NAME if db_path is None else db_path, timeout=10)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database(db_path=None):
    with closing(get_connection(db_path)) as conn, conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sensor_readings (
                reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
                temperature REAL,
                humidity REAL,
                gas_raw INTEGER,
                vibration INTEGER,
                recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS ppe_detections (
                detection_id INTEGER PRIMARY KEY AUTOINCREMENT,
                compliant_count INTEGER NOT NULL,
                violation_count INTEGER NOT NULL,
                recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT DEFAULT 'Pending',
                recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)
        # Additive, test-database-only table. Original three schemas unchanged.
        if Path(db_path if db_path is not None else DB_NAME).resolve() == TEST_DB.resolve():
            conn.execute("""
                CREATE TABLE IF NOT EXISTS simulation_runs (
                    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reading_id INTEGER NOT NULL REFERENCES sensor_readings(reading_id),
                    detection_id INTEGER NOT NULL REFERENCES ppe_detections(detection_id),
                    alert_id INTEGER REFERENCES alerts(alert_id),
                    classification TEXT NOT NULL,
                    class_score REAL NOT NULL,
                    inputs_json TEXT NOT NULL,
                    explanation_json TEXT NOT NULL,
                    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
    print("Database initialized:", Path(db_path if db_path is not None else DB_NAME).name)


def _insert_sensor(conn, temperature, humidity, gas_raw, vibration):
    return conn.execute("""
        INSERT INTO sensor_readings (temperature, humidity, gas_raw, vibration)
        VALUES (?, ?, ?, ?)
    """, (temperature, humidity, gas_raw, vibration)).lastrowid


def _insert_ppe(conn, compliant_count, violation_count):
    return conn.execute("""
        INSERT INTO ppe_detections (compliant_count, violation_count)
        VALUES (?, ?)
    """, (compliant_count, violation_count)).lastrowid


def _insert_alert(conn, alert_type, severity, message, status):
    return conn.execute("""
        INSERT INTO alerts (alert_type, severity, message, status)
        VALUES (?, ?, ?, ?)
    """, (alert_type, severity, message, status)).lastrowid


def insert_sensor_reading(temperature, humidity, gas_raw=None, vibration=None, *, db_path=None):
    with closing(get_connection(db_path)) as conn, conn:
        return _insert_sensor(conn, temperature, humidity, gas_raw, vibration)


def insert_ppe_detection(compliant_count, violation_count, *, db_path=None):
    with closing(get_connection(db_path)) as conn, conn:
        return _insert_ppe(conn, compliant_count, violation_count)


def insert_alert(alert_type, severity, message, *, status="Pending", db_path=None):
    with closing(get_connection(db_path)) as conn, conn:
        return _insert_alert(conn, alert_type, severity, message, status)


def get_sensor_readings(limit=100, *, db_path=None):
    with closing(get_connection(db_path)) as conn:
        return conn.execute("""
            SELECT * FROM sensor_readings ORDER BY reading_id DESC LIMIT ?
        """, (limit,)).fetchall()


def get_ppe_detections(limit=100, *, db_path=None):
    with closing(get_connection(db_path)) as conn:
        return conn.execute("""
            SELECT * FROM ppe_detections ORDER BY detection_id DESC LIMIT ?
        """, (limit,)).fetchall()


def get_alerts(limit=100, *, db_path=None):
    with closing(get_connection(db_path)) as conn:
        return conn.execute("""
            SELECT * FROM alerts ORDER BY alert_id DESC LIMIT ?
        """, (limit,)).fetchall()


def get_simulation_runs(limit=100):
    with closing(get_connection(TEST_DB)) as conn:
        return conn.execute("""
            SELECT run_id, reading_id, detection_id, alert_id, classification,
                   class_score, inputs_json, explanation_json, recorded_at
            FROM simulation_runs ORDER BY run_id DESC LIMIT ?
        """, (limit,)).fetchall()


def record_sensor_packet(temperature, humidity, gas_raw, vibration, *,
                         test_mode=False, gas_change_counts=20, cooldown_seconds=30):
    """Atomically log a packet and informational observations, not safety decisions.

    gas_change_counts is an adjustable prototype UI/logging sensitivity in ADC
    counts, not a calibrated gas alarm limit. Only compare recent adjacent
    readings. No action is sent to physical hardware or the AI risk model.
    """
    if not isinstance(gas_change_counts, int) or gas_change_counts < 1:
        raise ValueError("gas_change_counts must be a positive integer")
    if not isinstance(cooldown_seconds, int) or cooldown_seconds < 0:
        raise ValueError("cooldown_seconds must be a nonnegative integer")
    db_path = TEST_DB if test_mode else LIVE_DB
    prefix = "Simulated " if test_mode else ""
    status = "Test" if test_mode else "Pending"
    alerts = []
    with closing(get_connection(db_path)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        # Risk scenario rows are distinct from the simulated MQTT stream.
        exclude = ("WHERE reading_id NOT IN (SELECT reading_id FROM simulation_runs)"
                   if test_mode else "")
        previous = conn.execute(f"""
            SELECT gas_raw, vibration,
                   (julianday('now') - julianday(recorded_at)) * 86400.0 AS age
            FROM sensor_readings {exclude} ORDER BY reading_id DESC LIMIT 1
        """).fetchone()
        reading_id = _insert_sensor(conn, temperature, humidity, gas_raw, vibration)

        def observe(kind, message):
            alert_type = prefix + kind
            recent = conn.execute("""
                SELECT 1 FROM alerts WHERE alert_type = ?
                AND recorded_at >= datetime('now', ?) LIMIT 1
            """, (alert_type, f"-{cooldown_seconds} seconds")).fetchone()
            if not recent:
                note = "SIMULATION ONLY: " if test_mode else "PROTOTYPE OBSERVATION: "
                _insert_alert(conn, alert_type, "Info",
                              f"{note}Reading #{reading_id}. {message}", status)
                alerts.append(alert_type)

        # No gas delta after a missing/stale record or after a clock anomaly.
        fresh_previous = previous and previous[2] is not None and -1 <= previous[2] <= 30
        if fresh_previous and previous[0] is not None and gas_raw is not None:
            delta = gas_raw - previous[0]
            if abs(delta) >= gas_change_counts:
                observe("MQ-2 Signal Change",
                        f"Raw ADC {previous[0]} to {gas_raw} ({delta:+g} counts). "
                        f"Prototype logging sensitivity: {gas_change_counts} ADC counts. "
                        "Not ppm, not a confirmed gas hazard or a safety threshold.")
        if vibration == 1 and (not fresh_previous or previous[1] != 1):
            observe("Vibration Event",
                    "Vibration switch reported a transition in the sampling window. "
                    "Amplitude and hazard severity are not measured.")
    return reading_id, alerts


def save_simulation_run(values, compliant_count, prediction, scores, explanation):
    """Store one explicit test scenario, its result and explanation, and conditional alert.

    The binary fictional gas event is NOT mapped onto a made-up ADC value.
    A NULL gas_raw distinguishes a scenario from the separate simulated ADC stream.
    """
    if len(values) != len(FEATURES) or prediction not in ("Low", "Medium", "High"):
        raise ValueError("Invalid simulation result")
    temperature, humidity, gas_event, vibration, violations = values
    if gas_event not in (0, 1) or vibration not in (0, 1):
        raise ValueError("Expected binary event flags")
    if not isinstance(compliant_count, int) or not isinstance(violations, int):
        raise ValueError("Expected integer PPE counts")
    if compliant_count < 0 or violations < 0:
        raise ValueError("Negative PPE counts")
    if not all(math.isfinite(float(x)) for x in (temperature, humidity)):
        raise ValueError("Expected finite environmental inputs")
    score = float(scores[prediction])
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Invalid class score")
    inputs = dict(zip(FEATURES, values))
    inputs["helmet_compliant"] = compliant_count
    inputs_json = json.dumps(inputs, allow_nan=False)
    explanation_json = json.dumps(explanation, allow_nan=False)
    with closing(get_connection(TEST_DB)) as conn, conn:
        reading_id = _insert_sensor(conn, temperature, humidity, None, vibration)
        detection_id = _insert_ppe(conn, compliant_count, violations)
        alert_id = None
        if prediction in ("Medium", "High"):
            message = "SIMULATION ONLY: " + json.dumps({
                "source": "synthetic_demo",
                "classification": prediction,
                "class_score": round(score, 6),
                "reading_id": reading_id,
                "detection_id": detection_id,
                "inputs": inputs
            }, allow_nan=False)
            alert_id = _insert_alert(conn, "Simulated Risk", prediction, message, "Test")
        run_id = conn.execute("""
            INSERT INTO simulation_runs (
                reading_id, detection_id, alert_id, classification,
                class_score, inputs_json, explanation_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (reading_id, detection_id, alert_id, prediction,
              score, inputs_json, explanation_json)).lastrowid
    return run_id, alert_id, reading_id, detection_id


if __name__ == "__main__":
    initialize_database(LIVE_DB)
    initialize_database(TEST_DB)
