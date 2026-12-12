# AgriSense — Edge Cases & Failure Handling

> **Derived from:** [PROBLEM_STATEMENT.md](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/PROBLEM_STATEMENT.md), [ARCHITECTURE.md](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/ARCHITECTURE.md), and [IMPLEMENTATION.md](file:///c:/Users/Nishanth/Desktop/Nishanth/agritech/IMPLEMENTATION.md).  
> **Purpose:** Catalog critical edge cases, failure modes, and exact system behaviors across telemetry, offline mobile, AI inference, external APIs, and simulated rover missions.

---

## 1. Sensor Telemetry & Device Health

| Edge Case | Detection / Trigger | Expected System Behavior | Ref |
| :--- | :--- | :--- | :--- |
| **Out-of-range sensor reading** | Value outside Section 3.5 bounds (e.g., moisture `< 0` or `> 100%`, soil temp `< -5` or `> 60°C`, pH `< 3` or `> 10`, EC `< 0` or `> 10 dS/m`, humidity `< 0` or `> 100%`). | Store raw record in `SensorReading` with `quality_flag = "invalid"` (never overwrite history), exclude from irrigation/crop advice, and mark device `"Check sensor"`. | `G4`, `M2`, `M5` |
| **Device silent / offline** | No valid reading for `> 30 min` (offline status) or `> 6 hours` (alert). | Mark device offline on `S5-A`; after 6h, emit offline alert (`F7`) and attach stale-data warning to recommendations. | `F2`, `F7`, `G3` |
| **Stale lab soil test** | Latest `LabSoilTest` is `> 1 year` old (or missing). | Display stale-data warning on fertilizer/crop recommendations; never rely on low-cost NPK sensors alone without an accuracy warning. | `G3`, `N10` |
| **Simulated vs. real data mixing** | Device `mode = "simulated"` vs. `"real"` on the same farm/plot. | Keep `mode` on every device/reading/observation; always render `"Simulated"` badge for simulated sources and `"Live device"` for real hardware. | `M12`, `N1`, `F13` |
| **Duplicate / out-of-order payloads** | MQTT QoS retries or buffered ESP32 reconnect sending old timestamps. | Deduplicate on `(device_id, timestamp)` and sort charts/latest-reading queries by `timestamp` (not ingestion time). | `M2` |

---

## 2. Offline Mobile & Connectivity

| Edge Case | Detection / Trigger | Expected System Behavior | Ref |
| :--- | :--- | :--- | :--- |
| **Zero internet in the field** | Device has no network or backend is unreachable. | Core screens (`Home`, `Plots`, `History`, `Scan`, `Alerts`) load from Drift SQLite cache; new plots, scans, and diary entries save to local sync queue without blocking the user. | `M9`, `N9`, `F17` |
| **Flapping connection during sync** | Network drops mid-upload of queued observations/images. | Use idempotent client-generated UUIDs on queued records so retries do not create duplicate `Observation` or `Plot` rows. | `F17` |
| **Low-end Android memory/storage** | High-res camera photo or large telemetry history on low-RAM phone. | Resize/compress leaf images before TFLite inference and upload; paginate/downsample chart queries in Drift cache. | `M8` |
| **Offline language switch** | Farmer switches language (English / Telugu / Hindi) without internet. | Load UI strings from bundled Flutter ARB files and disease info from bundled `offline_disease_info.json` (ChromaDB multilingual details wait for sync). | `F16`, `F6` |

---

## 3. AI Pest & Disease Detection (`F6`)

| Edge Case | Detection / Trigger | Expected System Behavior | Ref |
| :--- | :--- | :--- | :--- |
| **Low-confidence prediction** | Top TFLite class confidence `< 60%` (e.g., blurry photo, non-leaf object, early/ambiguous symptoms). | Suppress single diagnosis; display `"Uncertain result. Please consult an agriculture expert."` and show the top 3 possibilities with confidence percentages. | `G1`, `M6`, `N2` |
| **Offline scan (no ChromaDB access)** | Internet off when farmer captures leaf photo. | Run TFLite + `offline_disease_info.json` locally (symptoms, organic-first treatments, safety notes); queue scan and fetch ChromaDB `"More details"` + `scan_embeddings` automatically after sync. | `F6`, `G5` |
| **Label mismatch between TFLite & JSON** | Model outputs a label missing from `offline_disease_info.json`. | Prevented in CI/build by `export_labels.py` parity test; at runtime, fall back to a generic safe advisory message (`"Consult local agriculture officer"`) without crashing. | `F6`, `G2` |
| **ChromaDB returns no chunks / offline** | Empty semantic match or ChromaDB container down when online. | Show offline basic guidance cleanly; omit `"More details"` section rather than failing the scan; never display knowledge text without its source attribution. | `N11` |

---

## 4. External APIs, Agronomy & Plots

| Edge Case | Detection / Trigger | Expected System Behavior | Ref |
| :--- | :--- | :--- | :--- |
| **Open-Meteo API failure / timeout** | HTTP error or timeout during hourly weather sync. | Serve last `WeatherCache` entry with visible `"last updated"` timestamp; if no cache exists, flag weather unavailable and avoid assuming zero rain blindly. | `F4`, `M10` |
| **Agmarknet API failure / missing key** | `data.gov.in` unreachable, rate-limited, or key unset. | Fall back to cached daily prices or labeled mock data; always display `low / likely / high` ranges labeled `"Estimate"`, never a single guaranteed number. | `F11`, `M7`, `M10`, `N4`, `G6` |
| **Threshold oscillation (alert fatigue)** | Moisture hovers near threshold (e.g., 29.8% -> 30.2% -> 29.9%). | Suppress duplicate `(plot_id, alert_type)` alerts for 12 hours unless severity increases. | `G8`, `F7` |
| **Invalid / self-intersecting plot polygon** | User draws crossing lines or < 3 points on `S4`. | Validate polygon geometry with Shapely (`is_valid`, non-zero area) before saving; prompt user to redraw. | `F1` |
| **Phone GPS drift outside plot** | Farmer stands near plot edge or walks across boundary while scanning. | Never assign telemetry or scans by live phone GPS alone; bind sensors to `Plot` at setup and let user explicitly select/confirm plot on `S6`. | `N5`, `M1` |

---

## 5. Field Rover & Soil Variability Map (`F20`, `F21`)

| Edge Case | Detection / Trigger | Expected System Behavior | Ref |
| :--- | :--- | :--- | :--- |
| **Rover exits plot boundary** | Live `RoverPosition` falls outside `Plot` polygon. | Geofence check immediately pauses the mission (`status = "paused"`), alerts the user, and blocks further sampling until resumed/returned. | `G10` |
| **Low battery mid-mission** | Rover battery drops below `20%`. | Abort remaining `SamplePoint`s (mark `skipped` with reason `"low_battery"`), transition mission to `"returning"`, and navigate back to dock. | `G10`, `F20` |
| **Rover stuck / lost signal** | Simulated stuck event (`F8`) or missed heartbeat. | Mark current `SamplePoint` as `skipped` with reason (`"stuck"` / `"lost_signal"`); pause or return to dock on prolonged signal loss. | `G10`, `F8` |
| **Emergency Stop triggered** | User taps Emergency Stop on `S13`. | Immediately publish `emergency_stop` on `agrisense/{device_id}/command`, halt rover motion, and set mission `status = "aborted"`. | `G10` |
| **Too few sample points for soil map** | Mission aborted after `< 3` sampled points. | Do not interpolate a misleading heat map; show `"Insufficient sample points"` on `S5-F`. When generated, clip grid to plot polygon and label `"Estimated between sample points"`. | `G11`, `F21` |

---

## 6. Privacy & Demo Control Panel (`S11`, `F8`, `F14`)

| Edge Case | Detection / Trigger | Expected System Behavior | Ref |
| :--- | :--- | :--- | :--- |
| **Small-area re-identification on Outbreak Map** | Only 1–2 farms in a village report a pest (`F14`). | Aggregate/coarsen markers to area/km-level clusters and strip all farmer names, plot IDs, and exact coordinates. | `G7`, `N8` |
| **Rapid scenario switching in Demo Panel** | Judge/admin clicks `"Dry spell"` -> `"Sensor fault"` -> `"Reset"` quickly. | `"Reset"` restores normal simulator parameters and clears active fault injection without deleting historical `SensorReading` rows (`M2`). | `F8`, `M2` |
