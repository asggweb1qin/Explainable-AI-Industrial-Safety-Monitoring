"""Deterministic fictional MQTT test stream; never publishes to the live topic."""
import argparse
import json
import time

BROKER = "127.0.0.1"
PORT = 1883
TOPIC = "industrial/test/sensors"
SAMPLES = (
    {"temperature": 28.0, "humidity": 65.0, "gas_raw": 250, "vibration": 0},
    {"temperature": 29.0, "humidity": 66.0, "gas_raw": 300, "vibration": 1},
    {"temperature": 30.0, "humidity": 70.0, "gas_raw": 300, "vibration": 1},
    {"temperature": 28.0, "humidity": 65.0, "gas_raw": 250, "vibration": 0},
)


def main():
    import paho.mqtt.client as mqtt
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Publish a single four-reading cycle")
    args = parser.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="CP2_Test_Simulator")
    client.connect(BROKER, PORT, 60)
    client.loop_start()
    print("SIMULATION ONLY |", TOPIC)
    print("Start python mqtt_receiver.py --test in another terminal first.")
    print("Fictional ADC values are not gas concentrations. Ctrl+C stops publishing.")
    try:
        while True:
            for data in SAMPLES:
                result = client.publish(TOPIC, json.dumps(data), qos=1, retain=False)
                result.wait_for_publish(timeout=5)
                if result.is_published():
                    print("Published fictional reading:", data)
                else:
                    print("Message not confirmed.")
                time.sleep(5)
            if args.once:
                break
    except KeyboardInterrupt:
        print("Simulation stopped.")
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
