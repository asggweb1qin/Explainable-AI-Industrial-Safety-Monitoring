
import database
from pathlib import Path
from tempfile import TemporaryDirectory

# Create a separate temporary test database
with TemporaryDirectory() as temp_dir:

    database.DB_NAME = Path(temp_dir) / "test_safety.db"
    database.initialize_database()

    # Test sensor data insertion
    database.insert_sensor_reading(
        temperature=28.5,
        humidity=65.2,
        gas_raw=350,
        vibration=0
    )

    # Test PPE detection insertion
    database.insert_ppe_detection(
        compliant_count=2,
        violation_count=1
    )

    # Test safety alert insertion
    database.insert_alert(
        alert_type="PPE Violation",
        severity="High",
        message="Safety helmet not detected"
    )

    # Retrieve and verify records
    sensors = database.get_sensor_readings()
    ppe = database.get_ppe_detections()
    alerts = database.get_alerts()

    assert sensors[0][1:5] == (28.5, 65.2, 350, 0)
    assert ppe[0][1:3] == (2, 1)
    assert alerts[0][1:4] == (
        "PPE Violation",
        "High",
        "Safety helmet not detected"
    )

    print("\nSensor readings:")
    print(sensors)

    print("\nPPE detections:")
    print(ppe)

    print("\nSafety alerts:")
    print(alerts)

    print("\nAll database tests passed!")
