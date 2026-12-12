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

#ifndef WIFI_SSID
#define WIFI_SSID "AGRISENSE_FIELD"
#endif
#ifndef WIFI_PASS
#define WIFI_PASS ""
#endif
#ifndef MQTT_HOST
#define MQTT_HOST "192.168.1.100"
#endif
#ifndef DEVICE_ID
#define DEVICE_ID "ROV-AGRI-001"
#endif
#ifndef PLOT_ID
#define PLOT_ID "PLOT-001"
#endif

// B. 2x L298N Motor Drivers (4WD: Left motors + Right motors)
constexpr int PIN_IN1   = 12;
constexpr int PIN_IN2   = 13;
constexpr int PIN_IN3   = 14;
constexpr int PIN_IN4   = 27;
constexpr int PIN_PWM_L = 25;
constexpr int PIN_PWM_R = 26;

// C. Navigation & Obstacle Detection
constexpr int PIN_TRIG_L = 5;
constexpr int PIN_ECHO_L = 19;
constexpr int PIN_TRIG_R = 18;
constexpr int PIN_ECHO_R = 23;
constexpr int PIN_IR_L   = 35; // IR Obstacle Sensor Left (LOW = obstacle)
constexpr int PIN_IR_R   = 39; // IR Obstacle Sensor Right (LOW = obstacle)
constexpr float OBSTACLE_STOP_CM = 15.0f;

// D. Soil Monitoring
constexpr int PIN_MOISTURE = 34; // Capacitive soil moisture (ADC)
constexpr int PIN_DS18B20  = 4;  // DS18B20 soil temperature (OneWire)
constexpr int PIN_PH       = 32; // Soil pH module (ADC)

// E. Environment Monitoring
constexpr int PIN_DHT22 = 16; // Note: moved to GPIO26 or GPIO16 if GPS unused; using GPIO21/22 for I2C
constexpr int PIN_LDR   = 33; // LDR light sensor (ADC)

// F. Crop Monitoring
constexpr int PIN_CROP_LED = 2; // Crop illumination LED

// G. Power & Safety
constexpr int PIN_POWER_SW = 15; // Power / E-Stop switch (LOW = halt)
constexpr int PIN_BATTERY  = 36; // 12V Battery voltage divider (ADC)

TinyGPSPlus gps;
OneWire oneWire(PIN_DS18B20);
DallasTemperature soilTempSensor(&oneWire);
DHT dht(26, DHT22); // DHT22 data pin on GPIO26 (use GPIO25/26 if PWM shared via ENA jumper)
Adafruit_MPU6050 mpu;
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

bool hasMpu = false;
String missionState = "idle";
unsigned long lastPosMs = 0;

void stopMotors() {
    digitalWrite(PIN_IN1, LOW);
    digitalWrite(PIN_IN2, LOW);
    digitalWrite(PIN_IN3, LOW);
    digitalWrite(PIN_IN4, LOW);
    analogWrite(PIN_PWM_L, 0);
    analogWrite(PIN_PWM_R, 0);
}

void driveForward(uint8_t speedPwm = 185) {
    digitalWrite(PIN_IN1, HIGH);
    digitalWrite(PIN_IN2, LOW);
    digitalWrite(PIN_IN3, HIGH);
    digitalWrite(PIN_IN4, LOW);
    analogWrite(PIN_PWM_L, speedPwm);
    analogWrite(PIN_PWM_R, speedPwm);
}

void turnLeft(uint8_t speedPwm = 160) {
    digitalWrite(PIN_IN1, LOW);
    digitalWrite(PIN_IN2, HIGH);
    digitalWrite(PIN_IN3, HIGH);
    digitalWrite(PIN_IN4, LOW);
    analogWrite(PIN_PWM_L, speedPwm);
    analogWrite(PIN_PWM_R, speedPwm);
}

void turnRight(uint8_t speedPwm = 160) {
    digitalWrite(PIN_IN1, HIGH);
    digitalWrite(PIN_IN2, LOW);
    digitalWrite(PIN_IN3, LOW);
    digitalWrite(PIN_IN4, HIGH);
    analogWrite(PIN_PWM_L, speedPwm);
    analogWrite(PIN_PWM_R, speedPwm);
}

float readUltrasonicCm(int trigPin, int echoPin) {
    digitalWrite(trigPin, LOW);
    delayMicroseconds(2);
    digitalWrite(trigPin, HIGH);
    delayMicroseconds(10);
    digitalWrite(trigPin, LOW);
    long duration = pulseIn(echoPin, HIGH, 20000);
    return duration == 0 ? 999.0f : (duration * 0.0343f) / 2.0f;
}

int readBatteryPct() {
    float v = analogRead(PIN_BATTERY) * (3.3f / 4095.0f) * 4.5f;
    return constrain((int)((v - 10.5f) / (12.8f - 10.5f) * 100.0f), 0, 100);
}

void publishMissionStatus(const char* statusStr) {
    JsonDocument doc;
    doc["device_id"] = DEVICE_ID;
    doc["plot_id"] = PLOT_ID;
    doc["status"] = statusStr;
    String body;
    serializeJson(doc, body);
    mqtt.publish((String("agrisense/") + PLOT_ID + "/" + DEVICE_ID + "/mission").c_str(), body.c_str());
}

void onMqttCommand(char* topic, byte* payload, unsigned int length) {
    JsonDocument doc;
    if (deserializeJson(doc, payload, length)) return;
    String cmd = doc["command"] | "";
    if (cmd == "emergency_stop") {
        stopMotors();
        missionState = "aborted";
        publishMissionStatus("aborted");
    } else if (cmd == "pause") {
        stopMotors();
        missionState = "paused";
        publishMissionStatus("paused");
    } else if (cmd == "start" || cmd == "resume") {
        missionState = "running";
        publishMissionStatus("running");
    } else if (cmd == "return_to_dock") {
        missionState = "returning";
        publishMissionStatus("returning");
    }
}

void setup() {
    Serial.begin(115200);
    Serial2.begin(9600, SERIAL_8N1, 16, 17); // NEO-6M GPS
    Wire.begin(21, 22);                      // MPU6050 IMU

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

    WiFi.begin(WIFI_SSID, WIFI_PASS);
    while (WiFi.status() != WL_CONNECTED) delay(300);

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

    if (digitalRead(PIN_POWER_SW) == LOW) {
        stopMotors();
        if (missionState != "aborted") {
            missionState = "aborted";
            publishMissionStatus("aborted");
        }
        return;
    }

    int battery = readBatteryPct();
    if (battery < 20 && missionState == "running") {
        stopMotors();
        missionState = "returning";
        publishMissionStatus("returning");
    }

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
                turnLeft();
            } else {
                turnRight();
            }
            delay(350);
        }
    } else {
        stopMotors();
    }

    int lightPct = constrain(map(analogRead(PIN_LDR), 0, 4095, 100, 0), 0, 100);
    digitalWrite(PIN_CROP_LED, lightPct < 35 ? HIGH : LOW);

    if (millis() - lastPosMs >= 2000) {
        lastPosMs = millis();
        soilTempSensor.requestTemperatures();
        float soilTemp = soilTempSensor.getTempCByIndex(0);
        if (soilTemp == DEVICE_DISCONNECTED_C) soilTemp = 24.5f;

        float airTemp = dht.readTemperature();
        float humidity = dht.readHumidity();
        float moisture = constrain(map(analogRead(PIN_MOISTURE), 3200, 1200, 0, 1000) / 10.0f, 0.0f, 100.0f);
        float ph = constrain(3.0f + (analogRead(PIN_PH) / 4095.0f) * 7.0f, 3.0f, 10.0f);

        JsonDocument doc;
        doc["device_id"] = DEVICE_ID;
        doc["plot_id"] = PLOT_ID;
        doc["soil_moisture"] = roundf(moisture * 10) / 10.0f;
        doc["soil_temp"] = roundf(soilTemp * 10) / 10.0f;
        doc["ph"] = roundf(ph * 100) / 100.0f;
        doc["air_temp"] = isnan(airTemp) ? 28.5f : roundf(airTemp * 10) / 10.0f;
        doc["humidity"] = isnan(humidity) ? 62.0f : roundf(humidity * 10) / 10.0f;
        doc["light_pct"] = lightPct;
        doc["battery"] = battery;
        doc["signal"] = WiFi.RSSI();
        doc["lat"] = gps.location.isValid() ? gps.location.lat() : 16.5062;
        doc["lon"] = gps.location.isValid() ? gps.location.lng() : 80.6480;

        String body;
        serializeJson(doc, body);
        mqtt.publish((String("agrisense/") + PLOT_ID + "/" + DEVICE_ID + "/soil").c_str(), body.c_str());
    }
}
