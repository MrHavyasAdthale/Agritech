# AgriSense — Basic Autonomous Agricultural Rover Build Guide

Matches the 30-item hardware parts list (`A`–`H`) and shares the exact MQTT/HTTP interface of the simulators (`M4`).

## 1. Complete 30-Item Hardware List
- **A. Controller:** `1.` ESP32 DevKit V1, `2.` Arduino IDE / PlatformIO
- **B. Chassis & Movement:** `3.` 4WD robot chassis, `4.` 4× DC geared motors, `5.` 4× wheels, `6.` 2× L298N motor drivers, `7.` Motor mounting brackets, `8.` Jumper wires
- **C. Navigation & Obstacles:** `9.` 2× HC-SR04 ultrasonic sensors, `10.` 2× IR obstacle sensors, `11.` NEO-6M GPS (optional), `12.` MPU6050 IMU (optional)
- **D. Soil Monitoring:** `13.` Capacitive soil moisture sensor, `14.` DS18B20 soil temperature sensor, `15.` Soil pH module (optional), `16.` Soil NPK sensor (optional, experimental — Guardrail `N10`)
- **E. Environment Monitoring:** `17.` DHT22 temp & humidity sensor, `18.` LDR light sensor
- **F. Crop Monitoring:** `19.` ESP32-CAM (optional, `firmware/camera_node`), `20.` LED light
- **G. Power Supply:** `21.` 12V rechargeable battery, `22.` Battery charger, `23.` 5V buck converter, `24.` Power switch, `25.` Fuse & fuse holder
- **H. Assembly:** `26.` Breadboard/PCB, `27.` Jumper wires, `28.` Screws & nuts, `29.` Sensor mounting brackets, `30.` Plastic enclosure

## 2. Power & Wiring Architecture

```mermaid
flowchart LR
    Bat["21. 12V Battery"] --> Fuse["25. Inline Fuse"]
    Fuse --> Sw["24. Power Switch"]
    Sw -- "12V" --> L298N["6. 2x L298N Motor Drivers"]
    Sw -- "12V" --> Buck["23. 5V Buck Converter"]
    Buck -- "5V" --> ESP["1. ESP32 DevKit V1 (VIN)"]
    Buck -- "5V" --> US["9. 2x HC-SR04 & 19. ESP32-CAM"]
    L298N --> Motors["4. 4x DC Geared Motors"]
    ESP -- "IN1-4: D12,D13,D14,D27" --> L298N
    ESP -- "D5/D19, D18/D23" --> US
    IR["10. 2x IR Obstacle"] -- "D35, VN(39)" --> ESP
    GPS["11. NEO-6M GPS"] -- "UART2 (D16,D17)" --> ESP
    IMU["12. MPU6050 IMU"] -- "I2C (D21,D22)" --> ESP
    Soil["13. Moisture / 14. DS18B20 / 15. pH"] -- "D34, D4, D32" --> ESP
    Env["17. DHT22 / 18. LDR / 20. Crop LED"] -- "D26, D33, D2" --> ESP
```

## 3. Step-by-Step Assembly
1. **Chassis & Motors (`B`):** Mount the 4 DC geared motors onto the 4WD chassis with brackets and attach the 4 wheels. Wire left-side motors in parallel to L298N #1 and right-side motors in parallel to L298N #2.
2. **Power & Protection (`G`):** Connect `12V Battery+` -> `Fuse Holder` -> `Power Switch`, then split to both L298N `12V` inputs and the `5V Buck Converter` input. Connect `5V Buck` output to ESP32 `VIN` and HC-SR04 `VCC`. **Always tie all `GND` rails together.**
3. **Sensors & Enclosure (`C`–`F`, `H`):** Place the ESP32 + breadboard/PCB inside the plastic enclosure. Mount HC-SR04 and IR sensors on the front bumper, LDR + Crop LED + DHT22 on top, and route DS18B20 + Capacitive Moisture + pH probes to the rear/underside bracket.
4. **Flash Firmware:**
   - Rover firmware: [firmware/rover_controller/src/main.cpp](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/firmware/rover_controller/src/main.cpp)
   - Optional camera node: [firmware/camera_node/src/main.cpp](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/firmware/camera_node/src/main.cpp)
   - Wokwi virtual test: [firmware/wokwi/](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/firmware/wokwi/sketch.ino)
