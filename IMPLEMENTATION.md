# AgriSense — Implementation Plan

> **Derived from:** [PROBLEM_STATEMENT.md](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/PROBLEM_STATEMENT.md) and [ARCHITECTURE.md](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/ARCHITECTURE.md).  
> **Goal:** Provide a concrete repository layout, free/open-source tooling stack, phased engineering tasks, configuration design, and verification checklist to take AgriSense from empty workspace to a hackathon-ready demo (Phases 0–3) and stretch features (Phase 4).  
> **Constraint (`N6`):** 100% free and open-source tools, or free-tier services requiring **no payment method**.

---

## 0. Free & Open-Source Tooling Stack

| Layer | Selected Free / OSS Tool | License / Tier | Notes |
| :--- | :--- | :--- | :--- |
| **Mobile Framework** | Flutter (Dart) + Riverpod | BSD-3 / MIT | Runs on low-end Android (`M8`) |
| **Offline Mobile DB** | Drift (`drift` + `sqlite3_flutter_libs`) | MIT | Local SQLite cache & sync queue |
| **Maps & Charts** | `flutter_map` + OpenStreetMap tiles, `fl_chart` | BSD-3 / ODbL / MIT | Zero map API fees |
| **On-Device AI** | TensorFlow Lite (`tflite_flutter`) | Apache-2.0 | Offline PlantVillage inference |
| **Voice & Alerts** | `flutter_tts`, `flutter_local_notifications` | MIT / BSD-3 | Zero external accounts; FCM free tier optional |
| **Backend API** | Python + FastAPI + Uvicorn | MIT | Async REST + WebSocket/polling |
| **ORM & Migrations** | SQLAlchemy + GeoAlchemy2 + Alembic | MIT | PostGIS polygon & time-series queries |
| **Scheduler** | APScheduler (in-process) | MIT | No extra broker needed (Celery+Redis OSS optional) |
| **Spatial & Math** | Shapely, NumPy, SciPy | BSD-3 | Polygon geofencing & IDW interpolation |
| **Primary Database** | PostgreSQL + PostGIS (self-hosted) | PostgreSQL / GPL | Optional TimescaleDB Apache-2 edition |
| **Vector DB & Embeddings** | ChromaDB (self-hosted) + `sentence-transformers` | Apache-2.0 | Local CPU embeddings (`all-MiniLM-L6-v2`); no paid APIs |
| **MQTT Broker** | Eclipse Mosquitto (self-hosted) | EPL / EDL | Same broker interface for simulators & ESP32 |
| **Robot Simulators** | Python + `paho-mqtt` + `requests` | EPL-2.0 / Apache-2.0 | Soil, camera, and rover simulators |
| **ML Training** | TensorFlow/Keras on Google Colab / Kaggle | Free tier (no card) | Trained on public PlantVillage dataset |
| **External Data** | Open-Meteo API, `data.gov.in` Agmarknet | Free / Free key | Agmarknet has built-in mock JSON fallback |
| **Containers & CI** | Docker + Docker Compose, Git/GitHub, `pytest` | OSS / Free | Local or free-tier demo hosting |

---

## 1. Target Repository Structure

```text
agritech/
├── ARCHITECTURE.md
├── IMPLEMENTATION.md
├── PROBLEM_STATEMENT.md
├── docker-compose.yml              # PostGIS, ChromaDB, Mosquitto, Redis, FastAPI, Simulators
├── .env.example                    # Non-secret template (DB URL, MQTT host, Agmarknet key placeholder)
├── config/                         # Editable agronomic & system rules (M13)
│   ├── crops.yaml                  # Kc by growth stage, moisture/temp thresholds, crop families
│   ├── rotation_rules.yaml         # Family/pest rotation constraints
│   ├── scoring_weights.yaml        # Crop recommendation weights (F10)
│   ├── alert_rules.yaml            # Alert thresholds & 12h dedup settings (G8)
│   └── sensor_ranges.yaml          # Valid physical bounds (Section 3.5)
├── data/
│   ├── knowledge_base/             # Source crop guides & pest fact sheets
│   ├── sample_images/              # PlantVillage test images for pest camera simulator
│   └── offline_disease_info.json   # Generated alongside ChromaDB ingestion (Section 3.6)
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml / requirements.txt
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint + lifespan (MQTT + scheduler)
│   │   ├── core/                   # Config loader, security/device tokens, DB session
│   │   ├── models/                 # SQLAlchemy + GeoAlchemy2 models
│   │   ├── schemas/                # Pydantic request/response & MQTT payload schemas
│   │   ├── api/                    # REST routers (plots, telemetry, advice, scans, market, rover, demo)
│   │   ├── mqtt/                   # Mosquitto subscriber & rover command publisher
│   │   ├── services/
│   │   │   ├── validation.py       # Sensor range checks & quality flags (G4)
│   │   │   ├── irrigation.py       # FAO-56 ET0 * Kc water balance (F5)
│   │   │   ├── alerts.py           # Rule evaluation & 12h dedup (F7, G8)
│   │   │   ├── weather.py          # Open-Meteo client + 1h WeatherCache (F4)
│   │   │   ├── market.py           # Agmarknet client + mock fallback (F11)
│   │   │   ├── rotation.py         # Rotation & crop scoring (F9, F10)
│   │   │   ├── knowledge.py        # ChromaDB client + sentence-transformers (F6)
│   │   │   └── spatial.py          # Shapely geofence/sampling & SciPy IDW soil map (F20, F21)
│   │   └── jobs/                   # APScheduler periodic tasks (weather, market, offline check)
│   ├── scripts/
│   │   ├── seed_demo.py            # Creates demo farmer, 3 plots, history, simulated devices (M11)
│   │   └── ingest_knowledge.py     # Chunks docs -> ChromaDB + generates offline_disease_info.json
│   └── tests/
├── simulators/
│   ├── common.py                   # Shared MQTT/HTTP client + device token auth
│   ├── soil_simulator.py           # Diurnal temp, moisture decay, pH/EC drift, fault injection
│   ├── camera_simulator.py         # Scheduled/on-demand image POSTs to /api/devices/{id}/images
│   ├── rover_simulator.py          # Point-to-point motion, hidden soil map, battery drain, geofence
│   └── controller.py               # HTTP/MQTT control hooks for Demo Control Panel (F8)
├── ml/
│   ├── train_plantvillage.ipynb    # Colab/Kaggle training script (MobileNet -> TFLite)
│   └── export_labels.py            # Verifies model labels == offline_disease_info.json keys
└── mobile/                         # Flutter app (Riverpod + Drift + flutter_map + fl_chart)
    ├── pubspec.yaml
    ├── assets/
    │   ├── models/plant_disease.tflite
    │   ├── labels.txt
    │   └── offline_disease_info.json
    └── lib/
        ├── l10n/                   # ARB localization files (en, te, hi)
        ├── data/                   # Drift SQLite tables, API client, sync queue
        ├── features/               # home, plots, scan, market, alerts, rover, demo_panel, diary
        └── shared/                 # Theme, "Simulated" badges, "Why?" cards, TTS helper
```

---

## 2. Phase-by-Phase Implementation Plan

### Phase 0 — Setup & Infrastructure
**Goal:** Runnable local stack, database schema, seed data, knowledge pipeline, and app shell.

1. **Docker Compose & Environment:**
   - Configure `postgres` (`postgis/postgis`), `chromadb` (`chromadb/chroma`), `mosquitto` (`eclipse-mosquitto`), `api` (FastAPI + `APScheduler`), and `simulators` (add `redis` only if migrating from `APScheduler` to Celery).
   - Create `.env.example` (never commit secrets — `N7`).
2. **Database & Migrations:**
   - Define SQLAlchemy + GeoAlchemy2 models for all 16 entities in Section 3.1 (`User`, `Farm`, `Plot`, `Device`, `SensorReading`, `RoverMission`, `SamplePoint`, `RoverPosition`, `LabSoilTest`, `Season`, `Observation`, `Alert`, `Recommendation`, `WeatherCache`, `MarketPrice`, `ExpenseEntry`).
   - Initialize Alembic migrations.
3. **Config & Seed Data:**
   - Populate `config/*.yaml` with initial crop coefficients, valid ranges, alert rules, and rotation rules (`M13`).
   - Write `backend/scripts/seed_demo.py` (`M11`) to create 1 demo farmer, 3 plots with realistic polygons, historical `Season` records, initial `LabSoilTest` entries, and registered `Device` records (`mode = "simulated"`).
4. **Knowledge Pipeline:**
   - Write `backend/scripts/ingest_knowledge.py` to chunk agronomy docs, embed with `sentence-transformers` (`all-MiniLM-L6-v2` / multilingual), upsert to ChromaDB `agri_knowledge`, and emit `offline_disease_info.json` from the same source.
5. **Simulator & Flutter Skeletons:**
   - Build minimal `soil_simulator.py` and `camera_simulator.py` publishing to Section 3.7 topics/endpoints.
   - Scaffold Flutter app with Riverpod, Drift SQLite, `flutter_map`, ARB localization structure (`F16`), and 5-tab navigation (`Home`, `Plots`, `Scan`, `Market`, `Alerts`).

---

### Phase 1 — Foundation (Demo Core)
**Goal:** Plot management, live simulated telemetry, historical trends, and per-plot weather.

1. **Plot Mapping & Management (`F1` — `S3`, `S4`):**
   - Implement `POST/GET/PATCH/DELETE /api/plots` with PostGIS polygon storage and Shapely area calculation (acres + hectares).
   - Build Flutter plot list (`S3`) and interactive `flutter_map` polygon drawing / GPS-walk screen (`S4`).
2. **Live Soil Monitoring (`F2` — `S5-A`):**
   - Implement MQTT subscriber on `agrisense/{plot_id}/{device_id}/soil` and HTTP fallback `POST /api/devices/{device_id}/readings`.
   - Enforce Section 3.5 range validation (`validation.py`): store all readings in append-only time-series (`M2`), flag out-of-range values, and mark device `"Check sensor"` (`G4`).
   - Track device online status (reading within 30 minutes).
   - Render `S5` Tab A with `"Simulated"` badge (`M12`).
3. **Soil History & Trends (`F3` — `S5-B`):**
   - Add `GET /api/plots/{id}/readings?range=day|week|month|season` with hourly/daily SQL aggregation plus `LabSoilTest` markers.
   - Render `fl_chart` line charts in `S5` Tab B, backed by Drift cache for offline viewing.
4. **Weather Forecast per Plot (`F4` — `S2`, `S5` header):**
   - Implement `weather.py` querying Open-Meteo by plot centroid, caching in `WeatherCache` for 1 hour, and returning `last_updated` + fallback on API failure (`M10`).

---

### Phase 2 — Decision Support (Demo Core)
**Goal:** Actionable irrigation advice, smart alerts, and live demo scenario triggers.

1. **Smart Irrigation Advice (`F5` — `S2`, `S5-C`):**
   - Implement `irrigation.py` using FAO-56 $ET_0 \times K_c$ (from `config/crops.yaml`), subtracting forecast rainfall and checking soil moisture thresholds.
   - Return action (`Irrigate today / in X days / Skip`), volume (mm and litres), `"Why?"` input breakdown (`G9`), stale-data warnings if reading > 6h (`G3`), and advisory disclaimer (`G2`).
2. **Smart Alerts (`F7` — `S9`, `S2`):**
   - Implement `alerts.py` checking moisture, heat stress, heavy rain, disease-risk humidity (>85% for 48+ hours), and 6h offline devices.
   - Enforce 12-hour deduplication per `(plot_id, alert_type)` unless severity increases (`G8`).
   - Add `GET /api/alerts` and `POST /api/alerts/{id}/acknowledge`; wire `flutter_local_notifications` (100% free/offline, with optional FCM free tier).
3. **Demo Control Panel (`F8` — `S11`):**
   - Expose `POST /api/demo/scenario` to trigger simulator states: `start/stop`, `dry_spell`, `high_humidity`, `heavy_rain`, `heat_wave`, `sensor_fault`, `robot_offline`, `pest_spotted`, and `reset`.
   - Build `S11` in Flutter side menu (admin/demo only) with one-tap scenario buttons.

---

### Phase 3 — AI Pest & Disease Detection (Demo Core — Hackathon Ready)
**Goal:** Offline-first leaf scan with online ChromaDB enrichment.

1. **Model Training & Bundling (`F6`):**
   - Train MobileNet on PlantVillage (Colab/Kaggle free tier), export to `plant_disease.tflite`, and bundle in `mobile/assets/models/`.
   - Run `export_labels.py` to assert 1:1 label parity with `offline_disease_info.json`.
2. **On-Device Inference & Guardrails (`S6`):**
   - Run TFLite inference locally; return top 3 predictions.
   - If top confidence < 60% (`G1`), display `"Uncertain result. Please consult an agriculture expert."` + top 3 classes.
   - Otherwise, render symptoms, organic-first treatments, and safety notes (`G5`) from `offline_disease_info.json`.
   - Save `Observation` to Drift SQLite and queue for sync.
3. **Online Enrichment & Camera Simulator Sync:**
   - Implement `POST /api/observations` and `POST /api/devices/{device_id}/images` (for `camera_simulator.py` `"Robot camera (simulated)"`).
   - When online, query ChromaDB `agri_knowledge` (with source citations `N11`) and optional `scan_embeddings` for visually similar past cases.

---

### Phase 4 — Additions (Stretch / High Demo Value)
**Goal:** Crop planning, market visibility, and visual field rover + soil heat maps.

1. **Crop History & Rotation (`F9` — `S5-D`):**
   - Season timeline endpoint + rule-based rotation engine (`config/rotation_rules.yaml`).
2. **Crop Recommendation (`F10` — `S5-D`):**
   - Weighted scoring module (`config/scoring_weights.yaml`) returning top 5 crops with score breakdown and reasons.
3. **Market Prices (`F11` — `S8`):**
   - Daily `data.gov.in` Agmarknet sync with mock data fallback, trend chart, and `"Estimate"` range formatting (`G6`).
4. **Field Rover Missions (`F20` — `S13`, `S11`):**
   - Implement `POST /api/plots/{id}/missions` using Shapely to generate grid/zigzag `SamplePoint`s strictly inside the plot polygon.
   - Wire MQTT `position`, `soil`, `mission`, and `command` topics between `rover_simulator.py`, FastAPI, and `S13` live map.
   - Enforce `G10` geofence pause, Emergency Stop button, and <20% battery auto-return-to-dock.
5. **Soil Variability Map (`F21` — `S5-F`):**
   - Run SciPy IDW interpolation clipped to the plot polygon on completed mission readings, segment into 2–3 zones, and render heat map with sample markers and `"Estimated between sample points"` (`G11`).

---

### Phase 5 — Roadmap (Placeholders & Future Work)
- Keep `S5-E` (Satellite NDVI `F18`), `S7` (Outbreak Map `F14`), `S10` (Farm Diary `F19`), and `F12` Fertilizer Schedule as clean roadmap placeholders in the demo UI.
- Future hardware (`F13`) connects ESP32 / ESP32-CAM / 4WD rover to the exact Section 3.7 MQTT/HTTP interface.
- Expand ARB translations (`F16`) and background Drift sync (`F17`).

---

## 3. Configuration & Rules Design (`M13`)

All agronomic logic is externalized in `config/*.yaml` so agronomists/admins can tune behavior without code changes:
- `sensor_ranges.yaml`: min/max bounds for moisture, soil temp, pH, EC, humidity.
- `crops.yaml`: growth stage durations, $K_c$ values, optimal moisture/temperature bands, crop family, major pests.
- `alert_rules.yaml`: threshold rules, 48h high-humidity window, 6h offline timeout, 12h cooldown.
- `rotation_rules.yaml`: consecutive-family blocks, legume-after-cereal bonus, shared-pest penalties.
- `scoring_weights.yaml`: weights for soil, season, water, rotation, and price fit.

---

## 4. Verification & Demo Readiness Checklist

### Automated Tests
- **Backend (`pytest`):**
  - Range validation rejects out-of-bounds readings and flags device `"Check sensor"` (`G4`).
  - FAO-56 irrigation advice shifts when moisture drops or rain is forecast (`F5`).
  - Alert deduplication suppresses repeat alerts within 12h unless severity increases (`G8`).
  - Shapely sampling points all lie within plot polygon; out-of-bounds rover position triggers geofence pause (`G10`).
  - IDW soil map output stays clipped to plot boundary (`F21`).
- **ML / Offline Parity:**
  - Test asserting every label in `labels.txt` has a complete entry in `offline_disease_info.json` (`F6`).
- **Mobile (`flutter test`):**
  - Low-confidence (<60%) scan renders uncertainty banner + top 3 (`G1`).
  - Offline mode opens cached plots, charts, and runs TFLite scan without network (`M9`, `N9`).

### Hackathon Demo Flow (3–5 Minutes)
1. Launch `docker compose up` + `seed_demo.py` (3 plots, simulated devices active).
2. Open Flutter app -> `Home (S2)` shows weather + today's plot actions.
3. Open `Plot Detail (S5)` -> show live `"Simulated"` telemetry, history chart, and `"Why?"` irrigation advice.
4. Open `Demo Control Panel (S11)` -> trigger `"Dry spell"` and `"Sensor fault"` -> show live advice flip and `"Check sensor"` flag within seconds.
5. Open `Scan (S6)` (with internet off) -> scan leaf -> show offline TFLite result + organic-first treatment; reconnect to show ChromaDB `"More details"` with source citation.
6. *(If Phase 4 complete)* Start a simulated rover mission (`S13`) -> watch live rover track -> view generated IDW soil variability map (`S5-F`).
