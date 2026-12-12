# AgriSense — System Architecture

> **Status:** Pre-implementation (derived from [AgriSense_Problem_Statement .txt](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/docs/AgriSense_Problem_Statement%20.txt)).  
> **Scope:** Integrated hardware/software platform for plot-level farming decisions. For the hackathon edition, all field hardware (soil sensor unit, pest camera unit, and moving field rover) is simulated in software behind the exact same MQTT/HTTP interfaces planned for physical devices.

---

## 1. Overview & Architectural Goals

AgriSense unifies field telemetry, crop history, weather forecasts, on-device AI pest/disease detection, and market prices into a single plot-centric decision-support system.

### Core Architectural Principles
- **Plot-Centric Data Model:** Every sensor reading, rover sample, observation, alert, recommendation, season, and expense is anchored to a `Plot` polygon (never relying on raw phone GPS alone).
- **Hardware-Agnostic Ingestion:** Simulated robots and future ESP32/physical rovers share identical MQTT topics, HTTP endpoints, JSON payloads, and device-token auth. Switching to real hardware requires zero backend or mobile app code changes.
- **Offline-First Mobile Experience:** Low-end Android devices in weak-connectivity fields must open core screens, run pest/disease inference, view basic treatment guidance, and queue new entries without internet access.
- **Explainable & Guardrailed Advice:** Every recommendation surfaces a `"Why?"` breakdown of inputs, enforces confidence/staleness/safety guardrails, and keeps agronomic rules (crop coefficients $K_c$, rotation rules, alert thresholds) in editable configuration files.
- **100% Free & Open-Source Stack:** No paid APIs, paid map tiles, or proprietary cloud ML services.

---

## 2. High-Level System Context

```mermaid
flowchart TB
    subgraph Field["Field Layer (Simulated for Hackathon / ESP32 Roadmap)"]
        SoilSim["Soil Sensor Unit<br/>(Python Simulator / ESP32)"]
        CamSim["Pest Camera Unit<br/>(Python Simulator / ESP32-CAM)"]
        RoverSim["Field Rover<br/>(Python Simulator / 4WD Rover)"]
    end

    subgraph Edge["Mobile Client (Flutter / Android)"]
        App["AgriSense App<br/>(Riverpod + flutter_map + fl_chart)"]
        TFLite["On-Device TFLite Model<br/>(PlantVillage MobileNet)"]
        Drift["Local SQLite Cache<br/>(Drift + Offline Disease JSON)"]
        App <--> TFLite
        App <--> Drift
    end

    subgraph Backend["Backend Platform (Docker Compose)"]
        MQTT["Eclipse Mosquitto<br/>(MQTT Broker)"]
        API["FastAPI Backend<br/>(REST API + Rules & Spatial Engine)"]
        Jobs["Scheduled Jobs<br/>(APScheduler / Celery + Redis)"]
        PG[("PostgreSQL + PostGIS<br/>(Relational, Spatial & Time-Series)")]
        Chroma[("ChromaDB<br/>(agri_knowledge & scan_embeddings)")]

        MQTT <--> API
        API <--> PG
        API <--> Chroma
        Jobs <--> API
        Jobs <--> PG
    end

    subgraph External["External Free APIs"]
        Weather["Open-Meteo API<br/>(7-Day Forecast)"]
        Market["data.gov.in Agmarknet<br/>(Market Prices + Mock Fallback)"]
        OSM["OpenStreetMap<br/>(Map Tiles)"]
    end

    SoilSim -- "MQTT / HTTP" --> MQTT
    RoverSim -- "MQTT (pos, soil, mission)" --> MQTT
    MQTT -- "MQTT (commands)" --> RoverSim
    CamSim -- "HTTP POST (images)" --> API

    App -- "HTTPS REST" --> API
    App -- "Map Tiles" --> OSM
    Jobs -- "Hourly Fetch" --> Weather
    Jobs -- "Daily Fetch" --> Market
```

---

## 3. Component Architecture

### 3.1 Mobile Client (Flutter / Dart)
Designed for low-end Android devices with minimum 48 dp touch targets, icon+text actions, light/dark themes, and multi-language support (ARB localization + `flutter_tts` voice readout).

- **State Management:** Riverpod.
- **Offline Storage:** Drift (SQLite) caching plots, latest readings, advice, alerts, diary entries, and an outbound sync queue.
- **Bundled Knowledge:** A compact JSON file shipped inside the app binary containing one entry per TFLite disease/pest label (localized names, symptoms, organic-first treatments, safety notes, source). Generated from the same source documents as ChromaDB to guarantee consistency.
- **On-Device AI:** TensorFlow Lite (`MobileNet` trained on PlantVillage) executes locally with zero network dependency.
- **Maps & Visualization:** `flutter_map` with OpenStreetMap tiles (plot polygons, rover live track, soil variability heat maps) and `fl_chart` (soil parameter trends, market price trends).
- **Navigation Shell:**
  - **Bottom Tabs (5):** `Home (S2)` | `Plots (S3/S4)` | `Scan (S6)` | `Market (S8)` | `Alerts (S9)`
  - **Side Menu:** Profile, Language, Farm Diary (`S10`), Settings (`S12`), Demo Control Panel (`S11`, admin/demo only), About.
  - **Contextual Screens:** Onboarding/Login (`S1`), Tabbed Plot Detail (`S5` Tabs A–F: Live, History, Advice, Crops, Satellite, Soil Map), Outbreak Map (`S7`), Rover Mission (`S13`).

### 3.2 Backend Platform (Python FastAPI)
A modular monolith orchestrated via Docker Compose:

- **API & Ingestion Gateway:**
  - REST endpoints for the mobile app (plots, telemetry history, recommendations, observations, alerts, market/weather, rover mission control, and Demo Control Panel triggers).
  - Image ingestion endpoint (`POST /api/devices/{device_id}/images`) shared by the camera simulator, rover, and future ESP32-CAM.
  - MQTT consumer/publisher integrated with Eclipse Mosquitto (with HTTP POST fallback for sensor payloads).
- **Validation & Device Health Service:**
  - Validates incoming readings against physical bounds (Moisture `0–100%`, Soil Temp `-5–60°C`, pH `3–10`, EC `0–10 dS/m`, Humidity `0–100%`).
  - Out-of-range readings are stored/flagged as invalid, excluded from recommendations, and mark the device `"Check sensor"` (Guardrail G4).
  - Devices are marked online if a reading arrived within the last 30 minutes; missing readings for >6 hours trigger an offline alert.
- **Agronomy Rules & Decision Engine (Config-Driven):**
  - **Irrigation (F5):** Computes crop water need via FAO-56 reference evapotranspiration $\times K_c$ (per crop growth stage), subtracts forecast rainfall, and compares against soil moisture thresholds to output action (`Irrigate today / in X days / Skip`), volume (mm & litres for plot area), and `"Why?"` explanation.
  - **Alerts (F7):** Evaluates moisture thresholds, heat stress, heavy rain, disease-favorable humidity (>85% for 48+ hours), and offline sensors. Enforces 12-hour alert deduplication per plot/type unless severity escalates (Guardrail G8).
  - **Crop Rotation & Recommendation (F9, F10):** Rule-based rotation (avoiding consecutive same-family/shared-pest crops, favoring legumes after cereals) and weighted multi-factor scoring (soil, season, water, rotation, price outlook) with config-driven weights designed to be swappable for an ML model.
- **Spatial & Rover Engine (F1, F20, F21):**
  - **Shapely:** Computes plot area (acres/hectares), generates grid/zigzag sampling points strictly inside plot polygons, and enforces rover geofencing (pausing missions if a position falls outside the polygon).
  - **NumPy / SciPy:** Performs Inverse Distance Weighting (IDW) interpolation on completed rover mission readings clipped to the plot polygon, partitioning plots into 2–3 zones (low/medium/high) for soil variability heat maps.
- **Knowledge Retrieval Service:**
  - Queries ChromaDB (`agri_knowledge`) using local `sentence-transformers` embeddings (`all-MiniLM-L6-v2` or `paraphrase-multilingual-MiniLM-L12-v2` for Telugu/Hindi) to enrich online pest scans with sourced agronomy guidance.
- **Scheduled Jobs (APScheduler / Celery + Redis):**
  - Hourly weather sync from Open-Meteo per plot centroid (1-hour cache).
  - Daily market price sync from `data.gov.in` Agmarknet (with mock data fallback).
  - Periodic alert evaluation and stale-data checks.

### 3.3 Field Robot Simulation Layer (Hackathon Scope)
All simulated devices register in the `Device` table with `mode = "simulated"` and are controlled from the **Demo Control Panel (S11 / F8)**:
1. **Soil Sensor Simulator (`paho-mqtt` / `requests`):** Publishes readings every 1–5 minutes per plot following diurnal temperature cycles, moisture decay/irrigation spikes, slow pH/EC drift, noise, and injectable faults/dropouts.
2. **Pest Camera Simulator:** Uploads sample PlantVillage leaf/pest images on schedule or on demand (`"Pest spotted"` scenario) to the server's image endpoint, triggering server-side disease inference and `Observation` creation tagged `"Robot camera (simulated)"`.
3. **Field Rover Simulator:** Plans/executes grid or zigzag sampling missions inside a plot polygon using a hidden spatial variation map, streams live positions every 1–2s, simulates probe sampling, drains battery (auto-returning to dock below 20%), and supports injected stuck/signal-loss/e-stop events.

---

## 4. Data Architecture & Storage Layout

AgriSense enforces a strict separation between **transactional/time-series/geospatial data** (PostgreSQL + PostGIS) and **semantic knowledge/similarity vectors** (ChromaDB).

| Store | Technology | Contents | Access / Retention Rules |
| :--- | :--- | :--- | :--- |
| **Primary DB** | PostgreSQL + PostGIS (optional TimescaleDB) | `User`, `Farm`, `Plot` (polygons), `Device`, `SensorReading` (time-series), `RoverMission`, `SamplePoint`, `RoverPosition`, `LabSoilTest`, `Season`, `Observation`, `Alert`, `Recommendation`, `WeatherCache`, `MarketPrice`, `ExpenseEntry` | Append-only time-series for `SensorReading` (never overwrite). Spatial queries via PostGIS. |
| **Vector DB** | ChromaDB (persistent self-hosted) | **`agri_knowledge`**: Chunked crop guides, pest fact sheets, treatment/safety notes with metadata (`crop`, `disease`, `topic`, `language`, `source`, `url`, `date`).<br/>**`scan_embeddings`** *(optional)*: Past leaf scan image embeddings for visual similarity lookup. | Strictly for semantic retrieval and similarity search. Never store sensor readings, prices, or transactional records here. Always cite source when displaying text. |
| **Mobile Cache** | Drift (SQLite) + Bundled JSON | Offline snapshot of farmer's plots, latest readings, advice, alerts, diary, outbound sync queue; static disease info JSON matched to TFLite labels. | Read-first on mobile; syncs queued writes when connectivity returns. |

### Core Entity Relationships
- `User` 1─* `Farm` 1─* `Plot`
- `Plot` 1─* `Device` (soil sensor / pest camera / rover)
- `Plot` 1─* `SensorReading`, `LabSoilTest`, `Season`, `Observation`, `Alert`, `Recommendation`, `RoverMission`, `ExpenseEntry`
- `RoverMission` 1─* `SamplePoint` and `RoverPosition`
- `SensorReading` optionally links to `RoverMission` + `SamplePoint` (with `lat`, `lon`, `depth_cm`).

---

## 5. Communication Contracts & Key Data Flows

### 5.1 Robot / Device Interface (Simulated & Real)

| Channel | Topic / Endpoint | Purpose |
| :--- | :--- | :--- |
| **MQTT** | `agrisense/{plot_id}/{device_id}/soil` | Soil & environment telemetry (JSON payload; HTTP POST fallback) |
| **MQTT** | `agrisense/{plot_id}/{device_id}/position` | Live rover GPS, heading, speed, battery (every 1–2s) |
| **MQTT** | `agrisense/{plot_id}/{device_id}/mission` | Rover mission status updates (`planned`, `running`, `paused`, `returning`, `completed`, `aborted`) |
| **MQTT** | `agrisense/{device_id}/command` | Commands to rover (`start`, `pause`, `resume`, `return_to_dock`, `emergency_stop`) |
| **HTTP** | `POST /api/devices/{device_id}/images` | Multipart leaf/pest image upload (`plot_id`, `timestamp`, image file) |

**Standard Soil Payload:**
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
*(Rover soil readings append `"lat"`, `"lon"`, `"depth_cm"`, `"mission_id"`, `"point_id"`.)*

### 5.2 Offline-First AI Pest & Disease Detection Flow (F6)

```mermaid
sequenceDiagram
    actor Farmer
    participant App as Flutter App (S6)
    participant TFLite as On-Device TFLite
    participant JSON as Bundled Disease JSON
    participant Cache as Drift SQLite Queue
    participant API as FastAPI + ChromaDB

    Farmer->>App: Capture leaf photo for Plot
    App->>TFLite: Run inference (offline)
    TFLite-->>App: Top 3 labels + confidence scores
    alt Confidence < 60% (Guardrail G1)
        App->>Farmer: Show "Uncertain result..." + Top 3 possibilities
    else Confidence >= 60%
        App->>JSON: Lookup label (symptoms, organic-first treatments, safety)
        JSON-->>App: Basic offline guidance
        App->>Farmer: Display result + basic guidance
    end
    App->>Cache: Save Observation locally & queue for sync

    opt When Online
        Cache->>API: Sync queued Observation + image
        API->>API: Query ChromaDB (agri_knowledge) & scan_embeddings
        API-->>App: Return "More details" with cited sources & similar cases
    end
```

### 5.3 Field Rover Mission & Soil Variability Map Flow (F20, F21)
1. **Plan:** Backend uses Shapely to generate a grid or zigzag set of `SamplePoint`s strictly inside the `Plot` polygon.
2. **Execute:** Backend sends `start` via MQTT `command`. Rover streams `position` and `soil` readings per point.
3. **Safety (G10):** Geofence check pauses the mission if any position exits the plot polygon; battery < 20% or lost signal triggers automatic return-to-dock; UI Emergency Stop is always accessible.
4. **Interpolate (F21):** Upon mission completion, NumPy/SciPy runs IDW interpolation clipped to the plot polygon, generates 2–3 management zones, and renders the heat map with sample markers and `"Estimated between sample points"` label (G11).

---

## 6. Guardrails & System Invariants

| ID | Rule / Guardrail | Architectural Enforcement |
| :--- | :--- | :--- |
| **G1 / N2** | Low-confidence AI (< 60%) | Suppress single diagnosis; display `"Uncertain result. Please consult an agriculture expert."` + top 3 classes. |
| **G2 / N3** | Advisory disclaimer & dosage | All fertilizer/pesticide/crop advice carries `"Advisory. Confirm with your local agriculture officer."`; no off-label doses. |
| **G3 / N10** | Stale data warning | Warn on recommendations if latest sensor reading > 6h old or lab soil test > 1 year old (and warn on low-cost NPK-only advice). |
| **G4 / M5** | Sensor fault handling | Out-of-range readings are flagged, excluded from advice calculations, and set device status to `"Check sensor"`. |
| **G5** | Chemical safety | Organic/non-chemical options always appear before chemical options, paired with PPE and pre-harvest interval notes. |
| **G6 / M7 / N4** | Forecast uncertainty | Price and yield forecasts always render `low / likely / high` ranges labeled `"Estimate"`. |
| **G7 / N8** | Privacy | Outbreak maps aggregate detections to area/km-level clusters; never expose exact farm coordinates or farmer names. |
| **G8** | Alert fatigue | Suppress identical alert types on the same plot for 12 hours unless severity increases. |
| **G9 / M3** | Explainability | Every recommendation includes a `"Why?"` section listing exact inputs used. |
| **G10** | Rover safety | Polygon geofencing, persistent Emergency Stop, and auto-return on low battery/signal loss enforced in simulator and backend. |
| **G11** | Soil map accuracy | Variability maps display sample point markers and `"Estimated between sample points"`. |
| **M12 / N1 / N12** | Simulation transparency | All simulated telemetry, images, and rover tracks carry `mode = "simulated"` and display a `"Simulated"` badge in the UI. |
| **N7** | Secret hygiene | API keys (e.g., `data.gov.in`) and device tokens live in environment variables / `.env`, never in source control. |

---

## 7. Deployment & Phased Roadmap

### Local / Demo Deployment (Docker Compose)
- `api`: FastAPI backend + APScheduler
- `db`: PostgreSQL + PostGIS (persistent volume)
- `chroma`: ChromaDB server (persistent volume)
- `mqtt`: Eclipse Mosquitto broker
- `simulators`: Python soil, camera, and rover simulator workers (controllable via Demo Control Panel `S11`)
- `seed`: Initialization script creating a demo farmer, 3 plots, historical seasons, and simulated devices (`M11`).

### Delivery Phases
- **Phase 0 (Setup):** Repo, Docker Compose, PostGIS, Mosquitto, ChromaDB ingestion pipeline, Flutter skeleton, simulator stubs, seed script.
- **Phase 1 (Foundation):** Plot mapping (`F1`), live simulated soil monitoring (`F2`), soil history & lab markers (`F3`), per-plot weather (`F4`).
- **Phase 2 (Decision Support):** Smart FAO-56 irrigation (`F5`), smart alerts with 12h dedup (`F7`), Demo Control Panel (`F8`).
- **Phase 3 (AI):** On-device TFLite pest/disease scan + offline JSON + online ChromaDB enrichment (`F6`). *(Phases 0–3 = Hackathon Demo Ready)*
- **Phase 4 (Additions):** Crop rotation (`F9`), crop recommendation (`F10`), market prices (`F11`), simulated rover missions (`F20`), IDW soil variability maps (`F21`).
- **Phase 5 (Roadmap):** Fertilizer planning (`F12`), ESP32/physical hardware (`F13`), community outbreak map (`F14`), price/yield trends (`F15`), regional languages & voice (`F16`), full offline sync (`F17`), Sentinel-2 NDVI (`F18`), farm diary (`F19`).
