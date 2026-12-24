"""Optional local prototype PPE warning. Broker ACK is not hardware feedback."""
import time

TOPIC = 'industrial/control/ppe'


def classify_warning(compliant, violation, uncertain):
    if violation > 0:
        return 'v', 'Possible helmet violation — red + brief buzzer'
    if uncertain > 0:
        return 'u', 'Verify helmet — red + brief buzzer'
    if compliant > 0:
        return 'c', 'Helmet predicted — green (not a safety clearance)'
    return 'n', 'PPE unknown — yellow'


def send_warning(command):
    """Publish a non-retained local QoS 1 command with bounded ACK wait."""
    if command not in ('a', 'c', 'v', 'u', 'n', 'o'):
        raise ValueError('Invalid PPE command')
    import paho.mqtt.client as mqtt
    client = (mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
              if hasattr(mqtt, 'CallbackAPIVersion') else mqtt.Client())
    if hasattr(client, 'connect_timeout'):
        client.connect_timeout = 1.0
    client.connect('127.0.0.1', 1883, keepalive=10)
    try:
        result = client.publish(TOPIC, command, qos=1, retain=False)
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError('MQTT publish failed: ' + str(result.rc))
        deadline = time.monotonic() + 1.5
        while not result.is_published() and time.monotonic() < deadline:
            if client.loop(timeout=0.1) != mqtt.MQTT_ERR_SUCCESS:
                raise RuntimeError('MQTT connection lost')
        if not result.is_published():
            raise TimeoutError('Broker acknowledgement timeout')
    finally:
        client.disconnect()
