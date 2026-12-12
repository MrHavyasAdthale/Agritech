# AgriSense: From Soil to Market, Smarter Farming Decisions

**Problem Statement and Product Specification (Hackathon Edition)**

> Source: [AgriSense_Problem_Statement .txt](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/docs/AgriSense_Problem_Statement%20.txt)

---

## Contents
1. [Overview](#1-overview)
2. [Users](#2-users)
3. [Data](#3-data)
4. [Must Do](#4-must-do)
5. [Must Not Do](#5-must-not-do)
6. [Guardrails](#6-guardrails)
7. [UI (Mobile App)](#7-ui-mobile-app)
8. [Tech Constraints (Free Tools Only)](#8-tech-constraints-free-tools-only)
9. [Phases](#9-phases)
10. [Feature Specifications (F1 to F21)](#10-feature-specifications-f1-to-f21)
11. [Feature-to-Screen-to-Phase Map](#11-feature-to-screen-to-phase-map)

---

## 1. Overview

### Problem
Most small and medium farmers decide what to plant, when to irrigate, how much fertilizer to apply, and how to handle pests based on experience, guesswork, or advice from input sellers, not on data from their own fields. Soil is tested rarely. Plot-wise crop history is not recorded, which leads to poor crop rotation and recurring pest cycles. Pests and diseases are usually noticed only after damage has spread. Weather is increasingly unpredictable, and farmers have little visibility into market prices when choosing crops.

Existing tools solve these problems separately (weather apps, one-time soil tests, standalone disease identification apps), so farmers never get one clear answer to the question:
> *"What should I do on my field today?"*

### Solution
AgriSense is an integrated hardware and software platform. Field sensors continuously monitor soil conditions for each plot. The app combines this sensor data with crop history, weather forecasts, camera-based pest and disease detection, and market prices to give farmers simple, explainable recommendations on crop choice, rotation, irrigation, fertilization, and pest control.

### Hackathon Scope: The Field Robot Is Simulated
The AgriSense field robot (the in-field hardware unit that tests the soil and watches for pests) is **not** built for the hackathon. It is fully **simulated** in software:
- **Soil sensing** is simulated by a sensor simulator script.
- **The robot's pest camera** is simulated by a camera simulator that sends sample leaf/pest images.
- **The robot's movement through the field** is simulated by a rover simulator: a virtual rover drives a route inside the plot, stops at sampling points, and tests the soil at each one.

Both simulators send data through **exactly the same interface** the real robot will use, so the physical robot can be connected later with no change to the app. All simulated data is labeled `"Simulated"` in the app (see Section 3.7).

### One-Line Pitch
Farmers make critical decisions without timely, plot-level data; AgriSense combines field sensors, crop history, weather, AI pest detection, and market prices into one system that gives explainable, actionable farming advice.

---

## 2. Users

- **Primary User — Farmer:**
  - Small or medium landholder managing one or more plots.
  - May have limited literacy, limited English, and a low-end Android phone.
  - Often has weak or no internet connectivity in the field.
  - **Needs:** simple daily advice, alerts, pest identification, price information.
- **Secondary User — Agronomist / Extension Officer:**
  - Advises multiple farmers.
  - **Needs:** view of multiple farms, outbreak map, ability to review recommendations and edit crop and rotation rules.
- **Tertiary User — Admin / Developer:**
  - Manages devices, sensor simulator, rule configurations, and data exports.
  - **Needs:** device status, raw data access, scenario controls for testing and demos.
- **Demo Audience — Hackathon Judges:**
  - Must be able to understand the full flow within 3 to 5 minutes.
  - Scenario Control Panel (`F8`) exists specifically to show live system reactions.

---

## 3. Data

### 3.1 Data Entities

| Entity | Fields |
| :--- | :--- |
| `User` | `id`, `name`, `phone`, `preferred language`, `role` |
| `Farm` | `id`, `user id`, `name`, `village/district` |
| `Plot` | `id`, `farm id`, `name`, `boundary polygon`, `area` (acres and hectares, auto-computed), `soil type`, `irrigation source`, `current crop`, `color on map` |
| `Device` | `id`, `plot id`, `mode` (simulated/real), `unit type` (soil sensor / pest camera), `status`, `battery`, `signal`, `last seen time` |
| `SensorReading` | `device id`, `plot id`, `timestamp`, `soil moisture` (%), `soil temperature` (°C), `pH`, `EC` (dS/m), `air temperature` (°C), `humidity` (%), optional `N/P/K`, `quality flag`; for rover readings also: `latitude`, `longitude`, `probe depth` (cm), `mission id`, `sample point id` |
| `RoverMission` | `id`, `plot id`, `device id`, `status` (planned / running / paused / returning / completed / aborted), `sampling pattern`, `point spacing` (m), `planned route`, `start and end time`, `distance covered`, `battery at start and end` |
| `SamplePoint` | `mission id`, `point number`, `latitude`, `longitude`, `status` (pending / sampled / skipped), `skip reason` |
| `RoverPosition` | `device id`, `mission id`, `timestamp`, `latitude`, `longitude`, `heading`, `speed`, `battery` (live track) |
| `LabSoilTest` | `plot id`, `date`, `N`, `P`, `K`, `organic carbon`, `pH`, `EC`, `micronutrients`, `source` (manual / soil health card) |
| `Season` | `plot id`, `crop`, `variety`, `sowing date`, `harvest date`, `yield`, `total cost`, `sale price` |
| `Observation` | `plot id`, `image`, `predicted disease/pest`, `confidence`, `GPS location`, `timestamp`, `verified` (yes/no) |
| `Alert` | `plot id`, `type`, `severity`, `message`, `reason`, `created time`, `acknowledged` (yes/no) |
| `Recommendation` | `plot id`, `type`, `output`, `inputs used`, `explanation text`, `created time` |
| `WeatherCache` | `location`, `current conditions`, `7-day forecast`, `fetched time` |
| `MarketPrice` | `commodity`, `market`, `date`, `min/max/modal price` |
| `ExpenseEntry` | `plot id`, `season id`, `category`, `amount`, `date`, `note` |

### 3.2 Data Sources
- **Soil and field sensors:** Sensor simulator (hackathon), ESP32 devices (roadmap)
- **Weather:** Open-Meteo API (free, no key required)
- **Market prices:** `data.gov.in` Agmarknet API (free key), with mock data fallback
- **Maps:** OpenStreetMap tiles
- **Disease images:** PlantVillage public dataset for model training
- **Satellite imagery:** Copernicus Sentinel-2 (roadmap)
- **Lab soil tests:** Manual entry or Soil Health Card details
- **Agronomy knowledge base:** Public crop guides, disease/pest fact sheets, and package-of-practices documents from agricultural universities and government sources, stored in ChromaDB

### 3.3 Sensor Payload Format (Same for Simulator and Real Hardware)
```json
{
  "device_id": "DEV-001",
  "plot_id": "PLOT-001",
  "timestamp": "2026-12-11T09:30:00Z",
  "soil_moisture": 32.4,
  "soil_temp": 24.1,
  "ph": 6.8,
  "ec": 0.45,
  "air_temp": 29.3,
  "humidity": 64.0,
  "battery": 87,
  "signal": -71
}
```
Rover readings use the same payload plus:
```json
"lat": 16.5062, "lon": 80.6480, "depth_cm": 15,
"mission_id": "MIS-001", "point_id": 7
```

### 3.4 Simulated Data Rules
- Soil moisture falls gradually over the day; rises after irrigation or rain events.
- Temperature follows a day-night cycle.
- pH and EC drift slowly over days.
- Small random noise on every reading.
- Occasional dropouts and faulty values to test validation.

### 3.5 Valid Ranges
*(Readings outside valid ranges are flagged and not used for advice.)*
- **Soil moisture:** `0` to `100` %
- **Soil temperature:** `-5` to `60` °C
- **pH:** `3` to `10`
- **EC:** `0` to `10` dS/m
- **Humidity:** `0` to `100` %

### 3.6 Storage Layout (Where Each Kind of Data Lives)
- **PostgreSQL + PostGIS (structured and time-series data):**
  Users, farms, plots (polygons), devices, sensor readings, lab soil tests, seasons, observations, alerts, recommendations, weather cache, market prices, expenses.
- **ChromaDB (vector database, semantic search):**
  - Collection `agri_knowledge`:
    - Text chunks from crop guides, disease and pest fact sheets, treatment and safety guidance, rotation and fertilizer notes.
    - Metadata per chunk: `crop`, `disease/pest name`, `topic` (`symptoms` / `treatment` / `prevention` / `nutrition` / `rotation`), `language`, `source document`, `source URL`, `date added`.
    - Embeddings: free local model via `sentence-transformers` (e.g., `all-MiniLM-L6-v2`; a multilingual model such as `paraphrase-multilingual-MiniLM-L12-v2` for Telugu/Hindi).
  - Collection `scan_embeddings` *(optional)*:
    - Image embeddings of past leaf scans with metadata (`plot id`, `predicted label`, `confidence`, `date`, `verified yes/no`).
    - Used to find visually similar past cases.
- **Local device storage (SQLite via Drift):**
  Offline cache of the farmer's own plots, latest readings, advice, alerts, diary entries, and queued uploads.
- **Bundled offline disease info file (shipped inside the app):**
  A small JSON file with one entry per label the disease model can output: crop, disease/pest name (in each supported language), short symptoms, organic and chemical management options, safety notes, and source. Generated from the same documents loaded into ChromaDB, and regenerated whenever the model or knowledge base changes, so both stay consistent.

> **Rule:** ChromaDB is used only for knowledge retrieval and similarity search. Sensor readings, prices, and all other records stay in PostgreSQL, which handles time ranges, aggregation, and relationships.

### 3.7 Field Robot Simulation (Hackathon)
- **What is simulated:** The entire field robot. No physical hardware is required for the hackathon demo. Each simulated robot is registered as a `Device` with `mode = "simulated"` and assigned to a plot.
- **Part 1 — Soil Sensor Unit:**
  - A Python simulator script acts as one robot per plot.
  - Publishes readings in the payload format of 3.3 every 1 to 5 minutes (demo speed; real robot every 15 to 30 minutes).
  - Follows the realistic data rules in 3.4 and reports simulated battery and signal values.
- **Part 2 — Pest Camera Unit:**
  - A camera simulator script picks images from a local folder of sample leaf/pest photos (e.g., PlantVillage test images) and uploads them for a plot at set intervals or on demand.
  - The server runs the same disease model (`F6`) on each image and saves the result as an `Observation` marked `"Robot camera (simulated)"`.
  - Detections above the confidence threshold create a pest alert (`F7`).
- **Same Interface as the Real Robot:**
  - **Soil data:** MQTT topic `agrisense/{plot_id}/{device_id}/soil` (HTTP POST fallback), payload as in 3.3.
  - **Images:** `HTTP POST /api/devices/{device_id}/images` with plot id, timestamp, and image file.
  - Same device token authentication for simulated and real units.
  - Switching from simulated to real = registering the real device and stopping the simulator. No app or backend code changes.
- **Part 3 — Field Rover (Moving Robot):**
  - A rover simulator script acts as a moving robot that drives through a plot and tests the soil at many points (`F20`).
  - **Mission planning:** generates sampling points inside the plot polygon using a grid or zigzag pattern with configurable spacing (e.g., 10 to 20 m); points outside the polygon are rejected.
  - **Movement:** drives point to point at a set speed with a demo speed multiplier; publishes its live position every 1 to 2 seconds.
  - **Sampling:** pauses at each point to simulate pushing the soil probe in, then publishes one reading with GPS location.
  - **Realistic field variation:** soil values come from a hidden variation map per plot (e.g., a wetter low corner, a patch of low pH) plus noise, so the soil map (`F21`) shows real-looking zones.
  - **Camera:** optionally captures a leaf image at some points via the camera unit interface (Part 2).
  - **Battery:** drains with distance; below 20% the rover stops sampling and returns to its dock; mission marked accordingly.
  - **Events:** can simulate a stuck rover or lost signal (skips the point with a reason, or pauses the mission).
- **Rover Interface (same for simulated and real rover):**
  - **Position:** MQTT `agrisense/{plot_id}/{device_id}/position`
  - **Readings:** MQTT `agrisense/{plot_id}/{device_id}/soil` (payload 3.3 with location fields)
  - **Status:** MQTT `agrisense/{plot_id}/{device_id}/mission`
  - **Commands:** MQTT `agrisense/{device_id}/command` (start mission, pause, resume, return to dock, emergency stop)
- **Control and Labeling:**
  - Simulators are started/stopped and steered from the Demo Control Panel (`F8`).
  - Every reading, image, observation, and alert from a simulated robot carries `mode = "simulated"` and shows a `"Simulated"` badge in the app (`M12`, `N1`).

---

## 4. Must Do

- **M1.** Link every reading, recommendation, alert, and record to a specific plot.
- **M2.** Store all sensor readings as time-series history; never overwrite old readings.
- **M3.** Show the reason behind every recommendation in plain language.
- **M4.** Use the same data interface for simulated and real sensors.
- **M5.** Validate all incoming sensor data and flag invalid readings.
- **M6.** Show a confidence level for every AI pest/disease prediction.
- **M7.** Show market price forecasts as ranges, never as single guaranteed numbers.
- **M8.** Work on low-end Android phones.
- **M9.** Cache key data so core screens open without internet.
- **M10.** Handle failures of external APIs (weather, prices) gracefully using cached or mock data, with a visible `"last updated"` time.
- **M11.** Include a seed script that creates a demo farmer with 3 plots, crop history, and simulated devices so the app is demo-ready.
- **M12.** Clearly label simulated data as simulated inside the app.
- **M13.** Keep all agronomic rules (crop coefficients, rotation rules, thresholds) in editable config files, not hardcoded.

---

## 5. Must Not Do

- **N1.** Must not present simulated sensor data as real field data.
- **N2.** Must not give a confident pest/disease diagnosis when model confidence is low.
- **N3.** Must not recommend specific pesticide doses beyond what is on the product label or official guidance.
- **N4.** Must not show price or yield predictions as guaranteed.
- **N5.** Must not rely on live phone GPS alone to decide which plot a reading belongs to (use plot polygons and device assignment).
- **N6.** Must not use paid APIs, paid services, or paid libraries.
- **N7.** Must not store secrets or API keys in source code.
- **N8.** Must not share a farmer's exact location or personal data with other users (community features use anonymized, area-level data only).
- **N9.** Must not block the user when the internet is unavailable.
- **N10.** Must not use advice from low-cost NPK sensors alone for fertilizer decisions without a stale-data or accuracy warning.
- **N11.** Must not store sensor readings, market prices, or other transactional records in ChromaDB; must not show knowledge base text to the farmer without naming its source.
- **N12.** Must not claim that a physical rover or real autonomous navigation exists; the rover is a simulation for the hackathon and must be presented as one.

---

## 6. Guardrails

- **G1. Low-Confidence AI:** If disease detection confidence is below 60%, show: `"Uncertain result. Please consult an agriculture expert."` Show top 3 possibilities instead of one answer.
- **G2. Advisory Disclaimer:** All fertilizer, pesticide, and crop recommendations are labeled `"Advisory. Confirm with your local agriculture officer."`
- **G3. Stale Data Warning:** If the latest sensor reading is older than 6 hours, or the latest lab soil test is older than 1 year, show a warning on the related recommendation.
- **G4. Sensor Fault Handling:** Readings outside valid ranges are flagged and excluded from recommendations; the device is marked `"Check sensor"`.
- **G5. Chemical Safety:** Pesticide suggestions always include organic or non-chemical options first, plus safety notes (protective gear, waiting period before harvest).
- **G6. Forecast Uncertainty:** Price and yield forecasts are displayed with low, likely, and high values and the label `"Estimate"`.
- **G7. Privacy:** Outbreak map shows detections at area level (for example, within a few km), never exact farm locations or farmer names.
- **G8. Alert Fatigue:** Do not send the same alert type for the same plot more than once in 12 hours unless severity increases.
- **G9. Explainability:** Every recommendation screen has a `"Why?"` section listing the inputs used (moisture, forecast, crop stage, etc.).
- **G10. Rover Safety:**
  - Geofence: the rover's route and position must stay inside the plot polygon; a position outside it pauses the mission.
  - Emergency stop button always visible on the rover screen.
  - Automatic return to dock on low battery or lost signal.
  - Real rover (roadmap): obstacle detection and stop near people or animals; never left to operate unsupervised in testing.
  - These rules are enforced in the simulator too, so the logic is ready for the real rover.
- **G11. Soil Map Accuracy:** The soil variability map (`F21`) is an estimate between sampled points; it shows sampled point markers and the label `"Estimated between sample points"`.

---

## 7. UI (Mobile App)

### 7.1 Design Principles
- Simple, large touch targets (minimum 48 dp).
- Icons alongside text on all main actions.
- Color-coded status: green (good), amber (attention), red (act now).
- Minimal typing; prefer taps, selections, and photos.
- Language selection on first launch; all text translatable.
- Light and dark mode.
- Bottom navigation with 5 tabs.

### 7.2 Navigation Structure
- **Bottom navigation:** `[Home]` `[Plots]` `[Scan]` `[Market]` `[Alerts]`
- **Side menu:** Profile, Language, Farm Diary, Settings, Demo Control Panel (admin/demo only), About

### 7.3 Screens
- **S1. Onboarding / Login:** Language choice, phone login (mock OTP for demo), farm name.
- **S2. Home (Today's Actions):** Weather card for the farm (`F4`); `"Today's actions"` list (irrigation advice, alerts, pending tasks, one card per plot: `F5`, `F7`); quick buttons: Scan Leaf, Add Plot, View Prices.
- **S3. Plots List:** List of plots with color, crop, area, and health status badge.
- **S4. Plot Map / Create Plot:** Map view with plot polygons; draw a boundary or walk it with GPS (`F1`).
- **S5. Plot Detail (tabbed):**
  - *Tab A — Live:* current sensor values, device status (`F2`)
  - *Tab B — History:* charts of soil parameters over time, lab test history (`F3`)
  - *Tab C — Advice:* irrigation (`F5`), fertilizer (`F12`), with `"Why?"` sections
  - *Tab D — Crops:* crop history, rotation suggestion (`F9`), crop recommendation (`F10`)
  - *Tab E — Satellite:* crop health map (`F18`, roadmap placeholder)
  - *Tab F — Soil Map:* soil variability heat map and zones from rover missions (`F21`)
- **S6. Scan (Pest/Disease):** Camera capture, result card with confidence, top-3 predictions, symptoms, treatments, save to plot (`F6`).
- **S7. Outbreak Map:** Area-level map of nearby pest/disease reports (`F14`, roadmap).
- **S8. Market:** Crop selector, current prices at nearby markets, trend chart, estimate range (`F11`, `F15`).
- **S9. Alerts:** List of alerts sorted by severity with reason and suggested action; acknowledge button (`F7`).
- **S10. Farm Diary:** Expense and activity entries per plot and season; profit summary (`F19`, roadmap).
- **S11. Demo Control Panel:** Scenario buttons and simulator controls (`F8`).
- **S12. Settings:** Language, voice readout toggle (`F16`), offline sync status (`F17`), units, notifications.
- **S13. Rover Mission:** Map of the plot with planned sampling points, rover's live position and route trail, progress (points sampled / total), battery, status; buttons: Plan mission, Start, Pause, Return to dock, Emergency stop; `"Simulated"` badge (`F20`). Opened from Plot Detail and from the Home quick buttons.

---

## 8. Tech Constraints (Free Tools Only)

All tools must be free and open source, or free-tier without any payment method required.

| Layer | Technology |
| :--- | :--- |
| Mobile app | Flutter (Dart) |
| State management | Riverpod |
| Local storage | Drift (SQLite) or Hive for offline cache |
| Maps | `flutter_map` with OpenStreetMap tiles |
| Charts | `fl_chart` |
| Backend API | Python FastAPI |
| Database | PostgreSQL + PostGIS (TimescaleDB OSS optional for time series) |
| Vector database | ChromaDB (open source, self-hosted, persistent mode) |
| Embeddings | `sentence-transformers` (free local models; no paid embedding APIs) |
| Device messaging | Eclipse Mosquitto (MQTT broker) + HTTP fallback |
| Scheduled jobs | APScheduler (simple) or Celery + Redis |
| Robot simulator | Python scripts (`paho-mqtt`, `requests`) for soil sensor, pest camera, and field rover |
| Geometry / maps | Shapely (sampling points inside polygons), NumPy/SciPy (interpolation for soil maps) |
| AI model | TensorFlow / Keras, exported to TensorFlow Lite for on-device inference |
| Training data | PlantVillage dataset (public) |
| Training compute | Google Colab free tier or Kaggle Notebooks |
| Weather | Open-Meteo API (no key) |
| Market prices | `data.gov.in` Agmarknet API (free registration) |
| Push alerts | Firebase Cloud Messaging (free) or local notifications |
| Voice readout | `flutter_tts` (uses device text-to-speech) |
| Translations | Flutter ARB localization files |
| Satellite | Copernicus Data Space Ecosystem (roadmap) |
| Containers | Docker + Docker Compose |
| Version control | Git + GitHub |
| Hosting (demo) | Local machine, or any free tier available at event time |
| Firmware | Arduino framework / PlatformIO for ESP32 (roadmap) |

*Not allowed:* paid APIs, paid map services, paid cloud ML services, proprietary datasets requiring payment.

---

## 9. Phases

- **Phase 0 — Setup:** Repository, Docker Compose, database, MQTT broker, Flutter app skeleton, seed script, environment config. Field robot simulator skeleton (soil unit and camera unit) using the Section 3.7 interface. ChromaDB container with persistent volume and ingestion script loading `"agri_knowledge"`.
- **Phase 1 — Foundation (Demo Core):** `F1` Plot mapping and management, `F2` Live soil monitoring (simulated sensors), `F3` Soil history and trends, `F4` Weather forecast per plot.
- **Phase 2 — Decision Support (Demo Core):** `F5` Smart irrigation advice, `F7` Smart alerts, `F8` Scenario control panel.
- **Phase 3 — AI (Demo Core):** `F6` AI pest and disease detection. *(Phases 0 to 3 complete = full, convincing hackathon demo.)*
- **Phase 4 — Additions (If Time Allows):** `F9` Crop history and rotation suggestions, `F10` Crop recommendation, `F11` Market prices, `F20` Field rover missions (simulated), `F21` Soil variability map.
- **Phase 5 — Roadmap (Present on Slides; Placeholders in App):** `F12` Fertilizer and fertigation planning, `F13` Real field hardware, `F14` Community pest outbreak alerts, `F15` Market price trends and yield estimates, `F16` Regional language and voice support, `F17` Offline mode, `F18` Satellite crop health monitoring, `F19` Farm diary and expense tracking.

---

## 10. Feature Specifications (F1 to F21)

### F1. Plot Mapping and Management *(Phase 1 | S3, S4)*
- **Purpose:** Separate a farm into plots so all data is plot-specific.
- **Inputs:** Boundary drawn on map or GPS points walked by farmer; plot name, soil type, irrigation source, current crop.
- **Logic:** Store boundary as a polygon; compute area in acres and hectares; assign a color; devices are linked to a plot at setup.
- **Output:** Plot list and map with colored polygons.
- **Acceptance:** User can create, edit, and delete a plot; area shows automatically; each plot shows on the map.

### F2. Live Soil Monitoring (Simulated Sensors) *(Phase 1 | S5-A)*
- **Purpose:** Show current soil conditions for each plot.
- **Inputs:** Sensor payloads from simulator via MQTT/HTTP.
- **Logic:** Validate values (Section 3.5); store; mark device online if a reading arrived in the last 30 minutes.
- **Output:** Current soil moisture, soil temperature, pH, EC, air temperature, humidity; device status, battery, signal; `"Simulated"` label.
- **Acceptance:** Values update automatically; invalid values flagged; offline devices shown clearly.

### F3. Soil History and Trends *(Phase 1 | S5-B)*
- **Purpose:** Track soil health over time instead of one-time tests.
- **Inputs:** Stored sensor readings; lab soil tests.
- **Logic:** Aggregate readings into hourly/daily averages; show lab test values as markers on the timeline.
- **Output:** Line charts per parameter for day, week, month, season.
- **Acceptance:** Charts switch between time ranges; lab tests visible; charts load from cache when offline.

### F4. Weather Forecast per Plot *(Phase 1 | S2, S5 header)*
- **Purpose:** Provide location-specific weather for planning.
- **Inputs:** Plot centroid coordinates; Open-Meteo API.
- **Logic:** Fetch current conditions and 7-day forecast; cache for 1 hour; show `"last updated"` time.
- **Output:** Temperature, rainfall, humidity, wind; 7-day forecast.
- **Acceptance:** Forecast displays per plot; cached data shown if API fails.

### F5. Smart Irrigation Advice *(Phase 2 | S2, S5-C)*
- **Purpose:** Tell the farmer when to irrigate and how much water.
- **Inputs:** Soil moisture; crop and growth stage; weather forecast; plot area.
- **Logic:** Calculate crop water need using reference evapotranspiration (FAO-56 method) multiplied by crop coefficient ($K_c$) for the growth stage; subtract forecast rainfall; compare with soil moisture thresholds.
- **Output:** `"Irrigate today / Irrigate in X days / Skip"` with amount in mm and litres for the plot, plus `"Why?"` explanation.
- **Acceptance:** Advice changes correctly when moisture drops or rain is forecast; reason is always shown.

### F6. AI Pest and Disease Detection *(Phase 3 | S6)*
- **Purpose:** Identify diseases and pests early from leaf photos.
- **Inputs:** Photo from phone camera; selected plot.
- **Logic:**
  1. *Detect (always offline):* On-device TensorFlow Lite model (e.g., MobileNet trained on PlantVillage); return top 3 predictions with confidence; apply Guardrail `G1` below 60%.
  2. *Basic Info (always offline):* Show symptoms, key treatments (organic first), and safety notes from the bundled offline disease info file (Section 3.6), matched by the model's label. Every label the model can output must have an entry in this file.
  3. *Detailed Info (only when online):* Query ChromaDB `"agri_knowledge"` collection (filtered by crop and disease) for richer, sourced guidance, shown in a `"More details"` section with sources.
  4. If offline, the scan is saved and queued; ChromaDB details and `"scan_embeddings"` similar-cases lookup run automatically after sync.
- **Output:** Disease/pest name, confidence, symptoms, organic and chemical management options, safety notes (offline); `"More details"` with sources (online); saved as a geotagged observation.
- **Acceptance:** Works offline with basic info; `"More details"` with sources appears online; low-confidence results show uncertainty message; queued offline scans sync later; test verifies every model label has an offline entry.

### F7. Smart Alerts *(Phase 2 | S9, S2)*
- **Purpose:** Warn farmers before problems cause damage.
- **Inputs:** Sensor readings; weather forecast; alert rules config.
- **Logic:** Rule checks (moisture below crop threshold -> irrigation; max temp above limit -> heat stress; heavy rain forecast -> pause irrigation/spraying; humidity > 85% for 48+ hours with mild temp -> disease risk; no reading for 6 hours -> sensor offline). Apply Guardrail `G8`.
- **Output:** Alert with severity, reason, and suggested action; push notification.
- **Acceptance:** Alerts trigger when conditions are met; duplicate alerts suppressed; each alert shows its reason.

### F8. Scenario Control Panel (Demo Tool) *(Phase 2 | S11)*
- **Purpose:** Show judges how the system reacts to real situations.
- **Inputs:** Button presses.
- **Logic:** Controls simulated field robots (Section 3.7) instantly: `"Start / stop robots"`, `"Dry spell"`, `"High humidity"`, `"Heavy rain coming"`, `"Heat wave"`, `"Sensor fault"`, `"Robot offline"`, `"Pest spotted"`, `"Start rover mission"` (`F20`), `"Rover stuck"`, `"Rover low battery"`, `"Reset"`.
- **Output:** Live changes in readings, advice, and alerts.
- **Acceptance:** Each scenario visibly changes the app within seconds.

### F9. Crop History and Rotation Suggestions *(Phase 4 | S5-D)*
- **Purpose:** Maintain soil health and break pest cycles.
- **Inputs:** Past seasons per plot; rotation rules config.
- **Logic:** Avoid same crop family in consecutive seasons; prefer a legume after a cereal; avoid crops sharing major pests with the previous crop.
- **Output:** Season timeline per plot; suggested next crops with reasons.
- **Acceptance:** Timeline shows past seasons; suggestions follow rules and explain them.

### F10. Crop Recommendation *(Phase 4 | S5-D)*
- **Purpose:** Suggest the best crops for each plot and season.
- **Inputs:** Soil data; season; temperature range; water availability; rotation history; market prices.
- **Logic:** Score each candidate crop on soil fit, season fit, water fit, rotation fit, and price outlook; weights stored in config; module designed to be replaceable by an ML model later.
- **Output:** Top 5 crops with total score, score breakdown, and reasons.
- **Acceptance:** Rankings change when soil or season input changes; breakdown visible.

### F11. Market Prices *(Phase 4 | S8)*
- **Purpose:** Support planting and selling decisions.
- **Inputs:** Agmarknet API (or mock data); selected crop and market.
- **Logic:** Fetch and cache daily prices; compute recent trend.
- **Output:** Current min/max/modal prices at nearby markets; price history chart.
- **Acceptance:** Prices load or fall back to cached/mock data with label.

### F12. Fertilizer and Fertigation Planning *(Phase 5 — Roadmap | S5-C)*
- **Purpose:** Recommend fertilizer type, amount, and timing.
- **Inputs:** Lab soil test; sensor pH/EC; crop nutrient needs by growth stage.
- **Logic:** Nutrient gap = crop requirement minus soil supply; split into stage-wise doses; Guardrails `G2`, `G3`, and `N10` apply.
- **Output:** Stage-wise fertilizer schedule with reasons.
- **Acceptance:** Schedule shown with warnings when data is stale.

### F13. Real Field Hardware *(Phase 5 — Roadmap | S5-A, S12)*
- **Purpose:** Build the physical field robot to replace the simulators in Section 3.7.
- **Components:** Soil unit (ESP32, capacitive moisture, DS18B20 soil temp, analog pH/EC, DHT22/BME280 air); Camera unit (ESP32-CAM); Rover platform (4WD chassis, motors/driver, GPS/RTK GNSS, IMU/compass, ultrasonic obstacle sensors, linear actuator probe, physical e-stop); Shared (GSM/LoRa, solar panel, battery).
- **Logic:** Soil readings every 15–30 minutes; scheduled images; local buffering when offline; deep sleep; same MQTT topics, payload, and image endpoint as 3.7.
- **Output:** Real readings and images with `"Live device"` label.
- **Acceptance:** Real device data appears with no app changes.

### F14. Community Pest Outbreak Alerts *(Phase 5 — Roadmap | S7, S9)*
- **Purpose:** Early warning from detections across many farms.
- **Inputs:** Anonymized observations from `F6`.
- **Logic:** If several detections of the same pest/disease occur within a set radius and time window, alert nearby farmers growing susceptible crops; Guardrail `G7` applies.
- **Output:** Area-level outbreak map; outbreak alerts.
- **Acceptance:** No exact locations or names shown.

### F15. Market Price Trends and Yield Estimates *(Phase 5 — Roadmap | S8, S5-D)*
- **Purpose:** Help plan crops for profit.
- **Inputs:** Historical prices; past yields; sensor and weather data.
- **Logic:** Seasonal baseline plus trend for prices; yield estimate from past seasons; Guardrail `G6` applies.
- **Output:** Low / likely / high ranges labeled `"Estimate"`.
- **Acceptance:** Never shows a single guaranteed number.

### F16. Regional Language and Voice Support *(Phase 5 — Roadmap; ARB structure from Phase 0 | S1, S12, S2, S5, S9)*
- **Purpose:** Make the app usable for farmers with limited English or literacy.
- **Inputs:** Language preference.
- **Logic:** All strings in ARB files (English, Telugu, Hindi to start); `flutter_tts` reads advice and alerts aloud.
- **Output:** Translated UI; speaker button on advice and alert cards.
- **Acceptance:** Switching language changes all visible text.

### F17. Offline Mode *(Phase 5 — Roadmap; basic caching from Phase 1 | S12, header)*
- **Purpose:** Work in fields with weak connectivity.
- **Inputs:** Local database cache.
- **Logic:** Read from local cache first; queue new entries (plots, scans, diary) and sync when online.
- **Output:** Sync status indicator; full basic functionality offline.
- **Acceptance:** Core screens open and new entries save without internet.

### F18. Satellite Crop Health Monitoring *(Phase 5 — Roadmap | S5-E)*
- **Purpose:** See crop stress across the whole field, not just at the sensor point.
- **Inputs:** Sentinel-2 imagery for plot polygon.
- **Logic:** Compute NDVI vegetation index; compare with previous images.
- **Output:** Color-coded health map of the plot; change over time.
- **Acceptance:** NDVI map shown for each plot with image date.

### F19. Farm Diary and Expense Tracking *(Phase 5 — Roadmap | S10)*
- **Purpose:** Record activities and costs; calculate profit.
- **Inputs:** Expense entries (seed, fertilizer, labour, water, pesticide); sales.
- **Logic:** Total costs per plot and season; profit = sales minus costs; profit per acre; feeds `F10` profitability score.
- **Output:** Diary list; season profit summary.
- **Acceptance:** Entries saved offline; profit summary correct.

### F20. Field Rover Missions (Simulated Moving Robot) *(Phase 4 | S13, S11)*
- **Purpose:** Test the soil at many points across a plot instead of one fixed spot, showing how soil varies within a field.
- **Inputs:** Plot polygon; sampling pattern (grid / zigzag); point spacing; dock location; rover simulator (Section 3.7).
- **Logic:** Generate sampling points inside the polygon; plan a route; send start command; track live position; save one geotagged reading per point; apply Guardrail `G10`; mark skipped points with a reason; mark mission complete or aborted.
- **Output:** Mission record, sampled points with readings, route trail, mission summary (points sampled, distance, time, battery used).
- **Acceptance:** Planned points all fall inside the plot; rover icon moves along route in real time; each sampled point stores a geotagged reading; e-stop halts immediately; low battery triggers return to dock; `"Simulated"` badge shown.

### F21. Soil Variability Map *(Phase 4 | S5-F)*
- **Purpose:** Show which parts of a plot are drier, more acidic, or saltier, so water and fertilizer can be applied where needed.
- **Inputs:** Geotagged readings from the latest completed rover mission (`F20`).
- **Logic:** Interpolate between sample points (inverse distance weighting) on a grid clipped to the plot polygon; split plot into 2 to 3 zones (e.g., low / medium / high moisture); generate zone-wise notes for irrigation (`F5`) and fertilizer (`F12`); apply Guardrail `G11`.
- **Output:** Color heat map per parameter (moisture, pH, EC, temperature) with sample point markers, zone outlines, and zone-wise advice; comparison with previous missions.
- **Acceptance:** Map appears after mission completes; colors match sampled values; map stays inside plot boundary; parameter selector works; `"Estimated between sample points"` label shown.

---

## 11. Feature-to-Screen-to-Phase Map

| ID | Feature | Screen(s) | Phase |
| :--- | :--- | :--- | :--- |
| `F1` | Plot mapping and management | `S3`, `S4` | 1 |
| `F2` | Live soil monitoring | `S5-A` | 1 |
| `F3` | Soil history and trends | `S5-B` | 1 |
| `F4` | Weather forecast per plot | `S2`, `S5` header | 1 |
| `F5` | Smart irrigation advice | `S2`, `S5-C` | 2 |
| `F6` | AI pest and disease detection | `S6` | 3 |
| `F7` | Smart alerts | `S9`, `S2` | 2 |
| `F8` | Scenario control panel | `S11` | 2 |
| `F9` | Crop history and rotation | `S5-D` | 4 |
| `F10` | Crop recommendation | `S5-D` | 4 |
| `F11` | Market prices | `S8` | 4 |
| `F12` | Fertilizer and fertigation | `S5-C` | 5 |
| `F13` | Real field hardware | `S5-A`, `S12` | 5 |
| `F14` | Community outbreak alerts | `S7`, `S9` | 5 |
| `F15` | Price trends and yield estimates | `S8`, `S5-D` | 5 |
| `F16` | Regional language and voice | `S1`, `S12`, `S2`, `S5`, `S9` | 5 |
| `F17` | Offline mode | `S12`, header | 5 |
| `F18` | Satellite crop health | `S5-E` | 5 |
| `F19` | Farm diary and expenses | `S10` | 5 |
| `F20` | Field rover missions (simulated) | `S13`, `S11` | 4 |
| `F21` | Soil variability map | `S5-F` | 4 |
