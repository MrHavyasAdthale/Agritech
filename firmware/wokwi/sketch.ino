#include <Arduino.h>
#include <WiFi.h>
#include <Wire.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <TinyGPSPlus.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <DHT.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>

// Wokwi free Wi-Fi & MQTT
const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";
const char* MQTT_HOST = "broker.hivemq.com";
const char* DEVICE_ID = "ROV-AGRI-001";
const char* PLOT_ID   = "PLOT-001";

// B. L298N Motor Drivers (4WD: Left pair + Right pair)
constexpr int PIN_IN1 = 12;
constexpr int PIN_IN2 = 13;
constexpr int PIN_IN3 = 14;
constexpr int PIN_IN4 = 27;

// C. Navigation & Obstacle Detection
constexpr int PIN_TRIG_L   = 5;
constexpr int PIN_ECHO_L   = 19;
constexpr int PIN_TRIG_R   = 18;
constexpr int PIN_ECHO_R   = 23;
constexpr int PIN_IR_L     = 35; // IR Obstacle Sensor Left (LOW = obstacle)
constexpr int PIN_IR_R     = 39; // IR Obstacle Sensor Right (LOW = obstacle)
constexpr float OBSTACLE_STOP_CM = 15.0f;

// D. Soil Monitoring
constexpr int PIN_MOISTURE = 34; // Capacitive Soil Moisture (ADC)
constexpr int PIN_DS18B20  = 4;  // Soil Temperature (OneWire)
constexpr int PIN_PH       = 32; // Soil pH Module (ADC)

// E. Environment Monitoring
constexpr int PIN_DHT22    = 26; // DHT22 Temp & Humidity
constexpr int PIN_LDR      = 33; // LDR Light Sensor (ADC)

// F. Crop Monitoring
constexpr int PIN_CROP_LED = 2;  // LED Light for crop illumination

// G. Power & Safety
constexpr int PIN_POWER_SW = 15; // Power / E-Stop Switch (LOW = halt)
constexpr int PIN_BATTERY  = 36; // 12V Battery Voltage Divider (ADC)

TinyGPSPlus gps;
OneWire oneWire(PIN_DS18B20);
DallasTemperature soilTempSensor(&oneWire);
DHT dht(PIN_DHT22, DHT22);
Adafruit_MPU6050 mpu;
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

bool hasMpu = false;
String missionState = "running";
unsigned long lastTelemetryMs = 0;

void stopMotors() {
  digitalWrite(PIN_IN1, LOW);
  digitalWrite(PIN_IN2, LOW);
  digitalWrite(PIN_IN3, LOW);
  digitalWrite(PIN_IN4, LOW);
}

void driveForward() {
  digitalWrite(PIN_IN1, HIGH);
  digitalWrite(PIN_IN2, LOW);
  digitalWrite(PIN_IN3, HIGH);
  digitalWrite(PIN_IN4, LOW);
}

void turnLeft() {
  digitalWrite(PIN_IN1, LOW);
  digitalWrite(PIN_IN2, HIGH);
  digitalWrite(PIN_IN3, HIGH);
  digitalWrite(PIN_IN4, LOW);
}

void turnRight() {
  digitalWrite(PIN_IN1, HIGH);
  digitalWrite(PIN_IN2, LOW);
  digitalWrite(PIN_IN3, LOW);
  digitalWrite(PIN_IN4, HIGH);
}

float readUltrasonicCm(int trigPin, int echoPin) {
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  long duration = pulseIn(echoPin, HIGH, 20000);
  if (duration == 0) return 999.0f;
  return (duration * 0.0343f) / 2.0f;
}

void onMqttCommand(char* topic, byte* payload, unsigned int length) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, length)) return;
  String cmd = doc["command"] | "";
  if (cmd == "emergency_stop") {
    stopMotors();
    missionState = "aborted";
  } else if (cmd == "pause") {
    stopMotors();
    missionState = "paused";
  } else if (cmd == "start" || cmd == "resume") {
    missionState = "running";
  } else if (cmd == "return_to_dock") {
    missionState = "returning";
  }
}

void setup() {
  Serial.begin(115200);
  Serial2.begin(9600, SERIAL_8N1, 16, 17); // NEO-6M GPS on UART2
  Wire.begin(21, 22);                      // MPU6050 on I2C

  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
  pinMode(PIN_IN3, OUTPUT);
  pinMode(PIN_IN4, OUTPUT);
  pinMode(PIN_CROP_LED, OUTPUT);
  pinMode(PIN_TRIG_L, OUTPUT);
  pinMode(PIN_ECHO_L, INPUT);
  pinMode(PIN_TRIG_R, OUTPUT);
  pinMode(PIN_ECHO_R, INPUT);
  pinMode(PIN_IR_L, INPUT_PULLUP);
  pinMode(PIN_IR_R, INPUT_PULLUP);
  pinMode(PIN_POWER_SW, INPUT_PULLUP);
  stopMotors();

  soilTempSensor.begin();
  dht.begin();
  hasMpu = mpu.begin();

  Serial.print("Connecting to Wokwi-GUEST WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(250);
    Serial.print(".");
  }
  Serial.println(" Connected!");

  mqtt.setServer(MQTT_HOST, 1883);
  mqtt.setCallback(onMqttCommand);
  if (mqtt.connect(DEVICE_ID)) {
    mqtt.subscribe((String("agrisense/") + DEVICE_ID + "/command").c_str());
  }
}

void loop() {
  while (Serial2.available()) gps.encode(Serial2.read());
  if (!mqtt.connected()) mqtt.connect(DEVICE_ID);
  mqtt.loop();

  // Power / E-Stop Switch check (G10)
  if (digitalRead(PIN_POWER_SW) == LOW) {
    stopMotors();
    if (missionState != "aborted") {
      missionState = "aborted";
      Serial.println("[SAFETY G10] Power/E-Stop switch OFF -> Rover HALTED");
    }
    delay(200);
    return;
  }

  // Low battery check (12V battery divider)
  int battery = constrain(map(analogRead(PIN_BATTERY), 0, 4095, 10, 100), 0, 100);
  if (battery < 20 && missionState == "running") {
    stopMotors();
    missionState = "returning";
    Serial.println("[SAFETY G10] Battery < 20% -> Returning to dock");
  }

  // Obstacle Detection: 2x HC-SR04 + 2x IR sensors (stop within 15 cm and turn toward open space)
  float distL = readUltrasonicCm(PIN_TRIG_L, PIN_ECHO_L);
  float distR = readUltrasonicCm(PIN_TRIG_R, PIN_ECHO_R);
  bool irL = (digitalRead(PIN_IR_L) == LOW);
  bool irR = (digitalRead(PIN_IR_R) == LOW);
  bool obstacle = (distL < OBSTACLE_STOP_CM || distR < OBSTACLE_STOP_CM || irL || irR);

  if (missionState == "running") {
    if (!obstacle) {
      driveForward();
    } else {
      stopMotors();
      delay(150);
      if (!irL && (irR || distL >= distR)) {
        Serial.printf("[AVOID <=15cm] Turning LEFT (L=%.1fcm, R=%.1fcm)\n", distL, distR);
        turnLeft();
      } else {
        Serial.printf("[AVOID <=15cm] Turning RIGHT (L=%.1fcm, R=%.1fcm)\n", distL, distR);
        turnRight();
      }
      delay(350);
    }
  } else {
    stopMotors();
  }

  // Crop illumination LED turns ON automatically in low light (LDR)
  int lightPct = constrain(map(analogRead(PIN_LDR), 0, 4095, 100, 0), 0, 100);
  digitalWrite(PIN_CROP_LED, lightPct < 35 ? HIGH : LOW);

  // Publish full telemetry every 2.5 seconds
  if (millis() - lastTelemetryMs >= 2500) {
    lastTelemetryMs = millis();

    soilTempSensor.requestTemperatures();
    float soilTemp = soilTempSensor.getTempCByIndex(0);
    if (soilTemp == DEVICE_DISCONNECTED_C) soilTemp = 24.5f;

    float airTemp = dht.readTemperature();
    float humidity = dht.readHumidity();
    if (isnan(airTemp)) airTemp = 28.5f;
    if (isnan(humidity)) humidity = 62.0f;

    float moisture = constrain(map(analogRead(PIN_MOISTURE), 0, 4095, 0, 1000) / 10.0f, 0.0f, 100.0f);
    float ph = constrain(3.0f + (analogRead(PIN_PH) / 4095.0f) * 7.0f, 3.0f, 10.0f);

    float tiltX = 0.0f;
    if (hasMpu) {
      sensors_event_t a, g, temp;
      mpu.getEvent(&a, &g, &temp);
      tiltX = a.acceleration.x;
    }

    JsonDocument doc;
    doc["device_id"] = DEVICE_ID;
    doc["plot_id"] = PLOT_ID;
    doc["soil_moisture"] = roundf(moisture * 10) / 10.0f;
    doc["soil_temp"] = roundf(soilTemp * 10) / 10.0f;
    doc["ph"] = roundf(ph * 100) / 100.0f;
    doc["air_temp"] = roundf(airTemp * 10) / 10.0f;
    doc["humidity"] = roundf(humidity * 10) / 10.0f;
    doc["light_pct"] = lightPct;
    doc["imu_ax"] = roundf(tiltX * 100) / 100.0f;
    doc["battery"] = battery;
    doc["status"] = missionState;
    doc["lat"] = gps.location.isValid() ? gps.location.lat() : 16.5062;
    doc["lon"] = gps.location.isValid() ? gps.location.lng() : 80.6480;

    String body;
    serializeJson(doc, body);
    String topic = String("agrisense/") + PLOT_ID + "/" + DEVICE_ID + "/soil";
    mqtt.publish(topic.c_str(), body.c_str());
    Serial.println("MQTT -> " + topic + " : " + body);
  }
  delay(100);
}
