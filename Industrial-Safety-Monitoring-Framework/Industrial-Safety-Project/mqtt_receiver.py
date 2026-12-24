"""MQTT receiver with explicit live/test routing and informational observations."""
import argparse
import json
import math
import database

BROKER = "127.0.0.1"
PORT = 1883


def numeric(value, name, minimum, maximum, *, optional=False, integer=False):
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be numeric")
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{name} is outside input range")
    if integer:
        if int(value) != value:
            raise ValueError(f"{name} must be a whole number")
        return int(value)
    return float(value)


def parse_packet(payload):
    data = json.loads(payload.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    # Input-format checks, not occupational safety limits.
    return (
        numeric(data["temperature"], "temperature", -40, 80),
        numeric(data["humidity"], "humidity", 0, 100),
        numeric(data.get("gas_raw"), "gas_raw", 0, 4095, optional=True, integer=True),
        numeric(data.get("vibration"), "vibration", 0, 1, optional=True, integer=True),
    )


def process_packet(topic, payload, *, test_mode=False, gas_change_counts=20):
    expected = "industrial/test/sensors" if test_mode else "industrial/sensors"
    if topic != expected:
        raise ValueError(f"Unexpected topic for receiver: {topic}")
    values = parse_packet(payload)
    reading_id, alerts = database.record_sensor_packet(
        *values, test_mode=test_mode, gas_change_counts=gas_change_counts
    )
    return values, reading_id, alerts


def main():
    import paho.mqtt.client as mqtt

    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true",
                        help="Only subscribe to industrial/test/sensors and write mqtt_test.db")
    parser.add_argument("--gas-change-counts", type=int, default=20,
                        help="Prototype ADC change logging sensitivity only, not a gas hazard limit")
    args = parser.parse_args()
    if args.gas_change_counts < 1:
        parser.error("--gas-change-counts must be a positive integer")
    topic = "industrial/test/sensors" if args.test else "industrial/sensors"
    db_path = database.TEST_DB if args.test else database.LIVE_DB
    database.initialize_database(db_path)
    print(f"Mode: {'SIMULATION' if args.test else 'LIVE'} | DB: {db_path.name} | Topic: {topic}")
    print(f"ADC-change observation sensitivity: {args.gas_change_counts} counts (not a safety limit)")

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print("Connected to MQTT broker!")
            client.subscribe(topic, qos=1)
        else:
            print("Connection failed:", reason_code)

    def on_subscribe(client, userdata, mid, reason_codes, properties):
        if reason_codes and not any(code.is_failure for code in reason_codes):
            print("Subscribed to:", topic)
            print("Waiting for sensor readings...")
        else:
            print("Subscription failed.")

    def on_message(client, userdata, message):
        # Do not treat retained history as a new reading/observation.
        if message.retain:
            print("Skipped retained sensor message.")
            return
        try:
            values, reading_id, alerts = process_packet(
                message.topic, message.payload, test_mode=args.test,
                gas_change_counts=args.gas_change_counts
            )
            print(f"\nReceived sensor data: Temperature={values[0]}, Humidity={values[1]}, "
                  f"Gas={values[2]}, Vibration={values[3]}")
            print(f"Saved to SQLite successfully! (reading #{reading_id})")
            for alert in alerts:
                print("Observation recorded:", alert)
        except Exception as error:
            print("Error processing message:", error)

    # Fixed distinct client IDs allow one receiver for each mode together.
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                         client_id="CP2_Test_Receiver" if args.test else "CP2_Live_Receiver")
    client.on_connect = on_connect
    client.on_subscribe = on_subscribe
    client.on_message = on_message
    client.connect(BROKER, PORT, 60)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("MQTT receiver stopped.")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
