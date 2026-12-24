import serial

esp32 = serial.Serial("COM3", 115200, timeout=1)

print("Connected to ESP32")

while True:
    line = esp32.readline().decode(errors="ignore").strip()

    if line:
        print(line)