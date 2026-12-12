#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Adafruit_BME280.h>

// Provision via build flags or NVS; never hardcode production secrets (N7)
#ifndef WIFI_SSID
#define WIFI_SSID "AGRISENSE_FIELD"
#endif
#ifndef WIFI_PASS
#define WIFI_PASS ""
#endif
#ifndef MQTT_HOST
#define MQTT_HOST "192.168.1.100"
#endif
#ifndef API_BASE_URL
#define API_BASE_URL "http://192.168.1.100:8000"
#endif
#ifndef DEVICE_ID
#define DEVICE_ID "DEV-REAL-001"
#endif
#ifndef PLOT_ID
#define PLOT_ID "PLOT-001"
#endif

constexpr int PIN_MOISTURE = 34;
constexpr int PIN_PH       = 35;
constexpr int PIN_EC       = 32;
constexpr int PIN_BATTERY  = 33;
constexpr int PIN_ONEWIRE  = 4;
constexpr uint64_t SLEEP_US = 15ULL * 60ULL * 1000000ULL; // 15 minutes

OneWire oneWire(PIN_ONEWIRE);
DallasTemperature soilTempSensor(&oneWire);
Adafruit_BME280 bme;
WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

float readMoisturePct() {
    int raw = analogRead(PIN_MOISTURE);
    // Dry ~3200, Wet ~1200 (calibrate per probe)
    float pct = map(raw, 3200, 1200, 0, 1000) / 10.0f;
    return constrain(pct, 0.0f, 100.0f);
}

float readPh() {
    float voltage = analogRead(PIN_PH) * (3.3f / 4095.0f);
    return constrain(7.0f + ((1.65f - voltage) / 0.18f), 3.0f, 10.0f);
}

float readEc() {
    float voltage = analogRead(PIN_EC) * (3.3f / 4095.0f);
    return constrain(voltage * 2.5f, 0.0f, 10.0f);
}

int readBatteryPct() {
    float v = analogRead(PIN_BATTERY) * (3.3f / 4095.0f) * 2.0f;
    return constrain((int)((v - 3.2f) / (4.2f - 3.2f) * 100.0f), 0, 100);
}

void publishPayload(const String& jsonBody) {
    mqtt.setServer(MQTT_HOST, 1883);
    if (mqtt.connect(DEVICE_ID)) {
        String topic = String("agrisense/") + PLOT_ID + "/" + DEVICE_ID + "/soil";
        mqtt.publish(topic.c_str(), jsonBody.c_str(), true);
        mqtt.loop();
        mqtt.disconnect();
        return;
    }
    // HTTP POST fallback (Section 3.7)
    HTTPClient http;
    String url = String(API_BASE_URL) + "/api/devices/" + DEVICE_ID + "/readings";
    http.begin(url);
    http.addHeader("Content-Type", "application/json");
    http.POST(jsonBody);
    http.end();
}

void setup() {
    Serial.begin(115200);
    soilTempSensor.begin();
    bool hasBme = bme.begin(0x76);

    WiFi.begin(WIFI_SSID, WIFI_PASS);
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
        delay(250);
    }

    if (WiFi.status() == WL_CONNECTED) {
        soilTempSensor.requestTemperatures();
        float soilTemp = soilTempSensor.getTempCByIndex(0);
        if (soilTemp == DEVICE_DISCONNECTED_C) soilTemp = 25.0f;

        JsonDocument doc;
        doc["device_id"] = DEVICE_ID;
        doc["plot_id"] = PLOT_ID;
        doc["timestamp"] = "2026-12-11T12:00:00Z"; // Sync via NTP in production
        doc["soil_moisture"] = roundf(readMoisturePct() * 10) / 10.0f;
        doc["soil_temp"] = roundf(soilTemp * 10) / 10.0f;
        doc["ph"] = roundf(readPh() * 100) / 100.0f;
        doc["ec"] = roundf(readEc() * 100) / 100.0f;
        doc["air_temp"] = hasBme ? roundf(bme.readTemperature() * 10) / 10.0f : 28.0f;
        doc["humidity"] = hasBme ? roundf(bme.readHumidity() * 10) / 10.0f : 60.0f;
        doc["battery"] = readBatteryPct();
        doc["signal"] = WiFi.RSSI();

        String body;
        serializeJson(doc, body);
        publishPayload(body);
    }

    esp_deep_sleep(SLEEP_US);
}

void loop() {}
