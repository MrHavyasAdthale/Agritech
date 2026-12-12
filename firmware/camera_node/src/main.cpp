#include <Arduino.h>
#include <WiFi.h>
#include "esp_camera.h"

#ifndef WIFI_SSID
#define WIFI_SSID "AGRISENSE_FIELD"
#endif
#ifndef WIFI_PASS
#define WIFI_PASS ""
#endif
#ifndef SERVER_HOST
#define SERVER_HOST "192.168.1.100"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT 8000
#endif
#ifndef DEVICE_ID
#define DEVICE_ID "CAM-REAL-001"
#endif
#ifndef PLOT_ID
#define PLOT_ID "PLOT-001"
#endif

// AI-Thinker ESP32-CAM pinout
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

constexpr uint64_t CAPTURE_SLEEP_US = 30ULL * 60ULL * 1000000ULL;

bool initCamera() {
    camera_config_t config = {};
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.pixel_format = PIXFORMAT_JPEG;
    config.frame_size = FRAMESIZE_VGA;
    config.jpeg_quality = 12;
    config.fb_count = 1;
    return esp_camera_init(&config) == ESP_OK;
}

void uploadFrame(camera_fb_t* fb) {
    WiFiClient client;
    if (!client.connect(SERVER_HOST, SERVER_PORT)) return;

    String boundary = "----AgriSenseCamBoundary";
    String head = "--" + boundary + "\r\n"
                  "Content-Disposition: form-data; name=\"plot_id\"\r\n\r\n" + String(PLOT_ID) + "\r\n" +
                  "--" + boundary + "\r\n"
                  "Content-Disposition: form-data; name=\"mode\"\r\n\r\nreal\r\n" +
                  "--" + boundary + "\r\n"
                  "Content-Disposition: form-data; name=\"image\"; filename=\"leaf.jpg\"\r\n"
                  "Content-Type: image/jpeg\r\n\r\n";
    String tail = "\r\n--" + boundary + "--\r\n";

    size_t totalLen = head.length() + fb->len + tail.length();
    client.printf("POST /api/devices/%s/images HTTP/1.1\r\n", DEVICE_ID);
    client.printf("Host: %s:%d\r\n", SERVER_HOST, SERVER_PORT);
    client.printf("Content-Type: multipart/form-data; boundary=%s\r\n", boundary.c_str());
    client.printf("Content-Length: %u\r\n\r\n", (unsigned int)totalLen);

    client.print(head);
    client.write(fb->buf, fb->len);
    client.print(tail);
    client.stop();
}

void setup() {
    Serial.begin(115200);
    if (!initCamera()) {
        esp_deep_sleep(CAPTURE_SLEEP_US);
        return;
    }

    WiFi.begin(WIFI_SSID, WIFI_PASS);
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
        delay(250);
    }

    if (WiFi.status() == WL_CONNECTED) {
        camera_fb_t* fb = esp_camera_fb_get();
        if (fb) {
            uploadFrame(fb);
            esp_camera_fb_return(fb);
        }
    }
    esp_deep_sleep(CAPTURE_SLEEP_US);
}

void loop() {}
