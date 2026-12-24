// Offline prototype demonstration only; not a certified safety system.
#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <DHT.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <string.h>

// ====================================
// 1. WiFi and MQTT configuration
// ====================================

// HOME Wi-Fi: ESP32 and laptop join the same router.
// Enter your own private Wi-Fi credentials locally before uploading.
const char* ssid = "YeokPeng";
const char* password = "KSC4247CYP015";
const char* mqtt_server = "192.168.0.3";  // Confirm laptop IPv4 with ipconfig.

const int mqtt_port = 1883;

const char* topic = "industrial/sensors";
const char* controlTopic = "industrial/control/test";
const char* ppeTopic = "industrial/control/ppe";

WiFiClient espClient;
PubSubClient client(espClient);

// ====================================
// 2. Hardware pin configuration
// ====================================

// Sensors
#define DHTPIN 4
#define DHTTYPE DHT22
#define MQ2_PIN 35
#define VIBRATION_PIN 32

// Warning indicators
#define GREEN_LED 25
#define YELLOW_LED 26
#define RED_LED 27
#define BUZZER_PIN 23

// OLED display
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64

#define OLED_SDA 21
#define OLED_SCL 22
#define OLED_ADDRESS 0x3C

DHT dht(DHTPIN, DHTTYPE);

Adafruit_SSD1306 display(
  SCREEN_WIDTH,
  SCREEN_HEIGHT,
  &Wire,
  -1
);

// ====================================
// 3. System variables
// ====================================

bool oledReady = false;

unsigned long lastReading = 0;
unsigned long lastMQTTAttempt = 0;
unsigned long lastWiFiAttempt = 0;

bool webTestActive = false;
unsigned long webTestStarted = 0;

volatile unsigned long vibrationChanges = 0;

portMUX_TYPE vibrationMux =
  portMUX_INITIALIZER_UNLOCKED;

const char* testStatus = "OFF";
char currentIndicator = '\0'; // Force all outputs off during setup.
const char* testContext = "MANUAL"; // Set only by a validated command.
const unsigned long TEST_TIMEOUT_MS = 10000UL;
// PPE is a separately armed, short-lived prototype output channel.
bool ppeArmed = false;
bool ppeActive = false;
bool serialManualActive = false;
unsigned long ppeLast = 0;
const char* ppeMessage = "PPE: UNKNOWN";

void setTestStatus(char command);

void releasePPE() {
  ppeArmed = false;
  if (ppeActive) {
    ppeActive = false;
    setTestStatus('o');
  }
}

// ====================================
// 4. Vibration interrupt
// ====================================

void IRAM_ATTR vibrationISR() {

  portENTER_CRITICAL_ISR(&vibrationMux);

  vibrationChanges++;

  portEXIT_CRITICAL_ISR(&vibrationMux);
}

// ====================================
// 5. Traffic light and buzzer control
// ====================================

void setTestStatus(char command) {

  // Identical requests renew the lease but must not flash the LEDs
  // or sound the buzzer again. Red beeps only on entry into red.
  if (command == currentIndicator) return;
  currentIndicator = command;

  if (command == 'o') testContext = "MONITORING";

  // Turn off previous indicators
  digitalWrite(GREEN_LED, LOW);
  digitalWrite(YELLOW_LED, LOW);
  digitalWrite(RED_LED, LOW);
  digitalWrite(BUZZER_PIN, HIGH);

  if (command == 'g') {

    digitalWrite(GREEN_LED, HIGH);
    testStatus = "GREEN";

  } else if (command == 'y') {

    digitalWrite(YELLOW_LED, HIGH);
    testStatus = "YELLOW";

  } else if (command == 'r') {

    digitalWrite(RED_LED, HIGH);
    testStatus = "RED";

    // Active-low buzzer
    digitalWrite(BUZZER_PIN, LOW);

    delay(500);

    digitalWrite(BUZZER_PIN, HIGH);

  } else {

    testStatus = "OFF";
  }

  Serial.print("Test indicator: ");
  Serial.println(testStatus);
}

// ====================================
// 6. Receive website MQTT commands
// ====================================

// Strict atomic command format, shared with presentation_demo.py:
// g/y/r/o (legacy manual), Sg/Sy/Sr (synthetic scenario),
// Vvg/Vvy/Vvr (vibration validation), Vt* temperature,
// Vh* humidity, Vg* gas ADC. Off remains the single character 'o'.
bool decodeIndicatorCommand(const byte* payload, unsigned int length,
                            char& command, const char*& context) {
  if (length == 1) {
    command = (char)payload[0];
    context = "MANUAL";
    return command == 'g' || command == 'y' || command == 'r' || command == 'o';
  }
  if (length == 2 && payload[0] == 'S') {
    command = (char)payload[1];
    context = "SIMULATED";
  } else if (length == 3 && payload[0] == 'V') {
    command = (char)payload[2];
    switch (payload[1]) {
      case 'v': context = "VAL VIB"; break;
      case 't': context = "VAL TEMP"; break;
      case 'h': context = "VAL HUM"; break;
      case 'g': context = "VAL GAS"; break;
      default: return false;
    }
  } else {
    return false;
  }
  return command == 'g' || command == 'y' || command == 'r';
}

void onControlMessage(char* incomingTopic,
                      byte* payload,
                      unsigned int length) {
  if (strcmp(incomingTopic, ppeTopic) == 0) {
    // Manual and sensor/scenario validation always take priority.
    if (length != 1) return;
    char p = (char)payload[0];
    if (p == 'o') { releasePPE(); return; }
    if (webTestActive || serialManualActive) return;
    if (p == 'a') {
      ppeArmed = true;
      ppeLast = millis();
      return;
    }
    if (!ppeArmed || millis() - ppeLast >= TEST_TIMEOUT_MS) return;
    char output;
    switch (p) {
      case 'c': output = 'g'; ppeMessage = "PPE: HELMET DETECTED"; break;
      case 'v': output = 'r'; ppeMessage = "PPE: NO HELMET"; break;
      case 'u': output = 'r'; ppeMessage = "PPE: VERIFY HELMET"; break;
      case 'n': output = 'y'; ppeMessage = "PPE: UNKNOWN"; break;
      default: return;
    }
    ppeActive = true;
    ppeLast = millis();
    testContext = "PPE";
    setTestStatus(output);
    Serial.println(ppeMessage);
    return;
  }
  if (strcmp(incomingTopic, controlTopic) != 0) return;

  char command;
  const char* context;
  if (!decodeIndicatorCommand(payload, length, command, context)) return;

  // Any explicit existing control command disarms the PPE channel.
  releasePPE();
  serialManualActive = false;
  // Start/renew the local watchdog even when the classification is unchanged.
  // The watchdog also covers a closed browser, failed broker or stopped app.
  webTestActive = command != 'o';
  webTestStarted = millis();
  testContext = webTestActive ? context : "MONITORING";
  setTestStatus(command);

  Serial.print("WEB TEST: ");
  Serial.print(testContext);
  Serial.print(" / ");
  Serial.println(testStatus);
}

// ====================================
// 7. WiFi and MQTT connection
// ====================================

void maintainConnection() {

  unsigned long now = millis();

  // Station mode: keep sampling even while Wi-Fi is unavailable.
  if (WiFi.status() != WL_CONNECTED) {
    if (client.connected()) {
      client.disconnect();
    }
    if (now - lastWiFiAttempt >= 10000) {
      lastWiFiAttempt = now;
      Serial.println("Retrying home Wi-Fi connection...");
      WiFi.reconnect();
    }
    return;
  }

  // Reconnect MQTT if disconnected
  if (!client.connected()) {

    if (now - lastMQTTAttempt >= 5000) {

      lastMQTTAttempt = now;

      Serial.print("ESP32 Wi-Fi IP: ");
      Serial.println(WiFi.localIP());

      Serial.print("Connecting to MQTT at ");
      Serial.println(mqtt_server);

      if (client.connect("ESP32_Industrial_01")) {

        Serial.println("Connected!");

        // Subscribe to website commands
        if (client.subscribe(controlTopic) && client.subscribe(ppeTopic)) {

          Serial.println(
            "Website control subscribed!"
          );

        } else {

          Serial.println(
            "Website subscription failed!"
          );

          client.disconnect();
        }

      } else {

        Serial.print("Failed, rc=");

        Serial.println(client.state());
      }
    }
  }

  if (client.connected()) {

    client.loop();
  }
}

// ====================================
// 8. OLED display
// ====================================
void updateOLED(float temperature,
                float humidity,
                int gasRaw,
                int vibration) {
  if (!oledReady) return;

  display.clearDisplay();
  display.setTextWrap(false);
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);

  // Header: connection status
  display.setCursor(0, 0);
  display.print("LIVE DATA");
  display.setCursor(80, 0);
  display.print(client.connected() ? "MQTT OK" : "MQTT --");
  display.drawFastHLine(0, 9, 128, SSD1306_WHITE);

  // Large temperature and humidity readings
  display.setCursor(0, 12);
  display.print("TEMP C");
  display.setCursor(66, 12);
  display.print("HUM %");
  display.setTextSize(2);

  display.setCursor(0, 22);
  if (isnan(temperature)) display.print("--.-");
  else display.print(temperature, 1);

  display.setCursor(66, 22);
  if (isnan(humidity)) display.print("--.-");
  else display.print(humidity, 1);

  display.drawFastVLine(63, 12, 26, SSD1306_WHITE);
  display.drawFastHLine(0, 39, 128, SSD1306_WHITE);

  // Sensor signals (not calibrated hazard measurements)
  display.setTextSize(1);
  display.setCursor(0, 43);
  // 12-bit relative ADC scale, not ppm or gas concentration.
  if (gasRaw <= 0) {
    display.print("ADC 0 LIM");
  } else if (gasRaw >= 4095) {
    display.print("ADC MAX");
  } else {
    display.print("ADC ");
    display.print(gasRaw * 100.0f / 4095.0f, 1);
    display.print("%");
  }

  display.setCursor(66, 43);
  display.print(vibration == 1 ? "VIB YES" : "VIB NO");

  // Inverted indicator status banner
  display.fillRect(0, 54, 128, 10, SSD1306_WHITE);
  display.setTextColor(SSD1306_BLACK);
  display.setCursor(2, 55);

  if (ppeActive) {
    display.print(ppeMessage);
  } else if (currentIndicator == 'o' || currentIndicator == '\0') {
    display.print("MONITORING / STANDBY");
  } else {
    display.print(testContext);
    display.print(": ");
    if (currentIndicator == 'r') display.print("HIGH");
    else if (currentIndicator == 'y') display.print("MEDIUM");
    else if (currentIndicator == 'g') display.print("LOW");
  }

  display.setTextColor(SSD1306_WHITE);
  display.setTextWrap(true);
  display.display();
}


// ====================================
// 9. Setup
// ====================================

void setup() {

  Serial.begin(115200);

  // Configure hardware
  pinMode(VIBRATION_PIN, INPUT_PULLUP);

  pinMode(GREEN_LED, OUTPUT);
  pinMode(YELLOW_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  // Start with warning indicators off
  setTestStatus('o');

  analogReadResolution(12);

  // Allow hardware to stabilize
  delay(2000);

  // Start DHT22
  dht.begin();

  // Initialize OLED
  Wire.begin(OLED_SDA, OLED_SCL);

  for (int attempt = 0; attempt < 3; attempt++) {

    Wire.beginTransmission(OLED_ADDRESS);

    if (Wire.endTransmission() == 0) {

      oledReady = display.begin(
        SSD1306_SWITCHCAPVCC,
        OLED_ADDRESS
      );
    }

    if (oledReady) {
      break;
    }

    delay(500);
  }

  if (oledReady) {

    Serial.println("OLED initialized!");

    display.clearDisplay();
    display.setTextSize(1);
    display.setTextColor(SSD1306_WHITE);
    display.setCursor(0, 0);

    display.println("INDUSTRIAL SAFETY");
    display.println("Starting system...");

    display.display();

  } else {

    Serial.println("OLED initialization failed!");
  }

  // Start vibration monitoring
  attachInterrupt(
    digitalPinToInterrupt(VIBRATION_PIN),
    vibrationISR,
    CHANGE
  );

  // Join the home router instead of creating an access point.
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(ssid, password);
  lastWiFiAttempt = millis();
  Serial.println("Connecting to home Wi-Fi...");

  // The MQTT broker is hosted by the laptop, not the router.
  client.setServer(mqtt_server, mqtt_port);

  client.setCallback(onControlMessage);

  client.setSocketTimeout(2);

  // Allow DHT22 to stabilize
  delay(2200);

  Serial.println("System initialized!");

  Serial.println(
    "g=Green y=Yellow r=Red o=Off"
  );
}

// ====================================
// 10. Main loop
// ====================================

void loop() {

  // PPE never survives a missing refresh, lost connection or browser closure.
  if (ppeArmed && (millis() - ppeLast >= TEST_TIMEOUT_MS ||
      WiFi.status() != WL_CONNECTED || !client.connected())) {
    releasePPE();
    Serial.println("PPE lease ended");
  }

  // Automatically stop website tests
  // after approximately 10 seconds.
  // Also turn off if MQTT disconnects.

  if (webTestActive &&
      (millis() - webTestStarted >= TEST_TIMEOUT_MS ||
       WiFi.status() != WL_CONNECTED ||
       !client.connected())) {

    webTestActive = false;

    setTestStatus('o');

    Serial.println("Website test ended");
  }

  // Manual Arduino Serial Monitor control
  while (Serial.available()) {

    char command = Serial.read();

    if (command == 'g' ||
        command == 'y' ||
        command == 'r' ||
        command == 'o') {

      releasePPE();
      webTestActive = false;
      serialManualActive = command != 'o';
      testContext = command == 'o' ? "MONITORING" : "MANUAL";

      setTestStatus(command);
    }
  }

  // Maintain WiFi and MQTT
  maintainConnection();

  // Read sensors every 3 seconds
  if (millis() - lastReading >= 3000) {

    lastReading = millis();

    float temperature = dht.readTemperature();

    float humidity = dht.readHumidity();

    int gasRaw = analogRead(MQ2_PIN);

    // Retrieve vibration changes
    unsigned long changes;

    portENTER_CRITICAL(&vibrationMux);

    changes = vibrationChanges;

    vibrationChanges = 0;

    portEXIT_CRITICAL(&vibrationMux);

    int vibration = changes > 0 ? 1 : 0;

    // Update physical OLED
    updateOLED(
      temperature,
      humidity,
      gasRaw,
      vibration
    );

    // Validate DHT22 readings
    if (isnan(temperature) ||
        isnan(humidity)) {

      Serial.println("DHT_ERROR");

      return;
    }

    // Prepare JSON data
    char payload[160];

    snprintf(
      payload,
      sizeof(payload),
      "{\"temperature\":%.1f,"
      "\"humidity\":%.1f,"
      "\"gas_raw\":%d,"
      "\"vibration\":%d}",
      temperature,
      humidity,
      gasRaw,
      vibration
    );

    Serial.println("--------------------");

    Serial.print("Sensor data: ");

    Serial.println(payload);

    // Publish to MQTT
    if (client.connected()) {

      if (client.publish(topic, payload)) {

        Serial.println("MQTT SENT");

      } else {

        Serial.println("MQTT PUBLISH FAILED");
      }

    } else {

      Serial.println("MQTT OFFLINE");
    }
  }

  delay(1);
}
