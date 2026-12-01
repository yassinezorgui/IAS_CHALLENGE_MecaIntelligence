# MecaIntelligence
## Intelligent Industrial Safety Monitoring System

**Project report · Proof-of-concept status · 1 December 2026**

**Team:** Blue Forge

**Challenge context:** IEEE IAS Challenge – TSYP14, Phase 2
**Project repository:** `Mahdyy04/IAS_CHALLENGE_MecaIntelligence` (branch `feat/yolo26-realtime-dashboard`, PR #1)

> **Evidence and status note.** This report describes the repository after the YOLO26 migration, pipeline/rule hardening, and real-time Safety Operations Center upgrade (`feat/yolo26-realtime-dashboard`, superseding commit `48c3129`). It distinguishes implemented and verified software capabilities from unmeasured detection performance. End-to-end YOLO26n + ByteTrack execution on the sample clip, background live streaming, SQLite persistence, dashboard interactions, and 18 automated unit/integration tests have been verified. **No precision, recall, or false-alarm performance percentages are reported:** the external PPE checkpoint is not distributed in the repository, and `data/ground_truth.csv` still contains only its header row.

## Executive summary

MecaIntelligence is a software proof of concept (PoC) supporting workshop safety monitoring. The system ingests recorded video, uploaded clips, or live webcam streams; detects and tracks personnel with **Ultralytics YOLO26** (`yolo26n.pt` + ByteTrack); optionally runs a secondary PPE helmet detector; maps each tracked person's foot point against resolution-scaled hazard-zone polygons; applies temporal debouncing and per-track cooldown rules; persists potential safety events with annotated evidence snapshots to SQLite; and presents both real-time pipeline telemetry and human review controls inside a three-tab Streamlit **Safety Operations Center**.

The project targets four manual monitoring bottlenecks: delayed or missed hazard observation, slow reporting, manual risk prioritization, and weak traceability through closure. Its TO-BE workflow introduces an AI-assisted observation, logging, and triage layer while preserving human accountability. **AI output is a potential report for competent human verification, never an autonomous safety verdict.**

Compared to the initial scaffold (`48c3129`), the repository now includes verified end-to-end YOLO26 inference on CPU, sanitized variable-frame-rate (VFR) video timing, graceful fallback when PPE weights are absent, corrected and unit-tested debounce counter-reset and cooldown logic, interval-based ground-truth evaluation matching, cross-platform dependency pins (including Intel `x86_64` macOS), and a thread-safe live camera/video engine (`LiveMonitorEngine`) feeding an auto-refreshing Streamlit dashboard with real-time `ZONE → DEBOUNCE → DB → SNAPSHOT` logging visibility. Key validation items remain open: an external licensed PPE checkpoint must be supplied, scene-specific zones must be HSE-calibrated, and labeled multi-condition test clips are required before reporting operational detection metrics.

## 1. Industrial problem and context

### 1.1 Problem statement

Workshop supervisors must verify that personnel wear mandatory personal protective equipment (PPE), remain outside restricted areas, and avoid visible operational hazards. Purely manual observation varies across shifts, introduces reporting latency, and leaves weak audit trails for corrective-action follow-up.

The initial PoC targets two camera-visible safety conditions:

1. A person is located inside a zone requiring head protection (`required_ppe: [helmet]`) without an associated helmet detection (`no_helmet`).
2. A person enters a configured restricted zone (`restricted: true`), triggering a `zone_intrusion` event.

The prototype does not cover all workplace hazards. Computer vision cannot infer hidden electrical states, internal mechanical wear, or legal compliance determinations.

### 1.2 AS-IS process

The baseline manual safety process defined in the project brief is:

**Hazard identification → hazard reporting → risk assessment → corrective action → verification and closure**

Observed process bottlenecks are reliance on continuous human visual attention, delayed manual reporting, non-standardized prioritization, and untracked follow-up. These hypotheses motivate the PoC; baseline facility incident rates and costs have not been empirically measured in this prototype.

### 1.3 Objectives and boundaries

The PoC delivers a software-only workflow supporting both recorded video and live webcam input:

- Detect and track people using a pretrained Ultralytics **YOLO26** model (`yolo26n.pt` default) with ByteTrack.
- Support optional secondary PPE/helmet detection (`helmet_classes` and explicit `no_helmet_classes`) when an external licensed checkpoint is supplied.
- Map tracked persons into resolution-scaled, YAML-configured image-space polygons.
- Apply consecutive-frame debouncing and per-track cooldown before persisting SQLite events and JPEG evidence snapshots.
- Stream live camera or video feeds inside a Streamlit dashboard with real-time debounce gauges, structured logging telemetry, and human triage actions (`pending` → `verified` / `rejected` / `closed`).
- Provide an interval-matching evaluation utility against manually labeled ground-truth CSV records.

Out of scope: training detectors from scratch, facial recognition, machine-control actuation, replacing HSE personnel or certified safety devices, fall detection, and unvalidated obstacle/vest/footwear/messaging integrations.

## 2. Proposed solution and process change

Three architectural options were evaluated in the project brief:

- **A — AI video monitoring:** camera-based computer vision for visible hazards only.
- **B — Sensor-based monitoring:** IoT/physical sensors for selected localized conditions.
- **C — Integrated AI safety management:** camera-based detection combined with structured alert persistence and human corrective-action tracking.

The project selects **Approach C**. The implemented PoC establishes the core software layers: dual-mode ingestion (CLI batch pipeline and live multi-threaded dashboard stream), deterministic rule evaluation, SQLite event persistence with snapshot evidence, live telemetry inspection, and human-in-the-loop review. Physical IoT sensors, automated external escalation, and enterprise HSE ticketing remain future integrations.

The proposed TO-BE process is:

**AI detection → event creation / real-time dashboard alert → human risk review and prioritization → corrective action tracking → human verification and closure → continued monitoring**

In the current codebase, batch execution resides in `src/pipeline.py`, real-time streaming runs in `src/live_monitor.py`, spatial polygon matching and scaling live in `src/zones.py`, temporal rule evaluation and telemetry state live in `src/rules.py`, SQLite persistence is encapsulated in `src/db.py`, and live visualization plus operator triage are implemented in `src/dashboard.py`. Risk priority maps deterministically from zone level (`green` → `low`, `orange` → `medium`, `red` → `high`). Operator workflow decisions (`verified`, `rejected`, `closed`) and free-text comments are persisted, while owner assignment and due-date tracking remain future enhancements.

## 3. Technical solution and architecture

### 3.1 Components

| Component | Technical implementation and current role |
|---|---|
| Video input & FPS sanitization | OpenCV `VideoCapture` with `resolve_video_fps()` clamps invalid VFR header values (`< 1` or `> 120` fps, e.g., `1000 fps` on screen-recorded MP4s) and measures effective frame rate from decoded timestamps before inference and MP4 encoding. |
| Person detector / tracker | Ultralytics **YOLO26** (`ultralytics>=8.4`, default `yolo26n.pt`; `yolo26s.pt`/`yolo26m.pt` selectable), restricted to COCO class `0` (`person`), `imgsz=640`, ByteTrack (`bytetrack.yaml`, `lap>=0.5.12`), configurable frame stride (`default=2`). |
| PPE detector | Optional secondary Ultralytics model (`models/yolov8s_ppe.pt` in `config/zones.yaml`; expects `Helmet` and supports explicit `no_helmet_classes`). Weights are external; if default weights are absent, the pipeline logs a warning and sets `ppe_enabled=False` to prevent false `no_helmet` alerts while keeping `zone_intrusion` active. |
| Zone geometry layer | `src/zones.py` loads YAML polygons, applies affine resolution scaling (`scale_config`) from reference `camera_resolution` to live frame dimensions, and evaluates each person's bottom-center ("feet") point with `cv2.pointPolygonTest`. |
| Rules & debounce engine | `src/rules.py` (`SafetyRules`) evaluates `zone_intrusion` and `no_helmet` (via `has_box_in_head` / `has_helmet` with `head_ratio=0.30`), enforces consecutive-frame debouncing (`default=15` processed frames ≈ 1.0 s at 30 fps / `stride=2`), resets counters on compliant frames and zone transitions using `(track_id, event_type, zone_id)`, enforces per-track cooldown (`default=30.0 s`), and exposes live state via `get_active_states()`. |
| Live vision worker | `src/live_monitor.py` (`LiveMonitorEngine`) runs YOLO26 + ByteTrack + rules in a thread-safe daemon thread (`threading.Lock` / `threading.Event`), caching weights while resetting ByteTrack predictor state per session, encoding JPEG frames with tinted zone overlays and inline debounce bars, and emitting millisecond-stamped structured logs (`SYSTEM`, `ZONE`, `DEBOUNCE`, `SNAPSHOT`, `DB`, `COOLDOWN`, `WARN`, `ERROR`). |
| Event database | `src/db.py` manages SQLite `events.db` with `init_db`, `insert_event`, `list_events`, and `update_status`. New events default to `pending`; operators transition them to `verified`, `rejected`, or `closed` (legacy `new`/`in_progress` rows remain supported). |
| Safety Operations Center | `src/dashboard.py` provides a 3-tab Streamlit UI (`Live Monitor & Real-Time Log`, `Event Triage & Review`, `Analytics & Zone Config`) with in-browser Webcam / Sample Video / Upload Video streaming, `@st.fragment(run_every=0.35)` auto-refresh while live (0% idle CPU when stopped), live debounce gauges, real-time log console, quick-review event cards, CSV export, zone schematic preview (`render_zone_map`), and a guarded DB reset utility. |
| Evaluation utility | `src/evaluate.py` matches persisted DB events against labeled intervals `[start_s - tolerance, end_s + tolerance]` (falling back to `start_s` if `end_s` is absent), writes `outputs/eval_results.csv`, and prints a metric summary. |
| Packaging & report builder | `pyproject.toml` and `requirements.txt` declare `ultralytics>=8.4`, `lap>=0.5.12`, and Intel `x86_64` macOS environment markers (`numpy<2`, `opencv-python<4.12`, `pandas<3`, `pyarrow<20` for `torch 2.2.2` ABI compatibility). `scripts/build_report.py` includes cross-platform TTF/built-in font fallbacks. |

### 3.2 End-to-end data flow

```text
Video file / Uploaded clip / Live Webcam (index 0..N)
     │
     ├── OpenCV VideoCapture + resolve_video_fps() + scale_config()
     │
     ├── Ultralytics YOLO26 (yolo26n.pt, class 0) + ByteTrack
     └── Optional PPE YOLO model (helmet_classes / no_helmet_classes)
                  │
                  ▼
     Geometric head-region association (head_ratio=0.30)
                  │
     Bottom-center foot point → cv2.pointPolygonTest(zone polygon)
                  │
     SafetyRules: consecutive-frame debounce (15) + cooldown (30s)
          │                                       │
          ▼                                       ▼
     SQLite events.db + snapshots/*.jpg      LiveMonitorEngine telemetry
     (INSERT latency + JPEG evidence)        (JPEG frames, debounce gauges,
          │                                   ZONE/DEBOUNCE/DB/SNAPSHOT log)
          └───────────────────┬───────────────────┘
                              ▼
     Streamlit Safety Operations Center (@st.fragment live refresh)
     → Human triage: Confirm (verified) / Reject (rejected) / Close (closed)
```

Learned inference remains strictly decoupled from deterministic policy logic: YOLO26 estimates bounding boxes and tracker IDs, whereas explicit Python code governs polygon scaling, zone containment, PPE association, temporal debouncing, cooldown suppression, and persistence.

### 3.3 Detection and PPE association

The default person detector was upgraded from `yolov8n.pt` to **Ultralytics YOLO26 nano (`yolo26n.pt`)**, requiring `ultralytics>=8.4`. Larger YOLO26 variants (`yolo26s.pt`, `yolo26m.pt`) can be selected via `--model` or the dashboard sidebar without code changes. Because standard COCO weights do not detect safety helmets, a secondary PPE model is supported via `--ppe-model` or `config/zones.yaml` (`ppe_model.weights`).

For PPE compliance, `has_box_in_head` / `has_helmet` tests whether a detected helmet bounding box center falls within the upper 30% (`head_ratio=0.30`) of a person's bounding box. Explicit `no_helmet_classes` detections are also extracted, drawn, and evaluated when supported by a PPE checkpoint. This geometric heuristic remains sensitive to crowding, occlusion, perspective distortion, and small bounding boxes.

To prevent false-alert floods when no PPE weights are present on disk, both `src/pipeline.py` and `src/live_monitor.py` now detect missing default PPE checkpoints gracefully: they emit a clear warning, disable `no_helmet` rule evaluation (`ppe_enabled=False`), and continue running `zone_intrusion` monitoring cleanly. Passing a nonexistent path explicitly via `--ppe-model` still fails fast with `FileNotFoundError`.

### 3.4 Zone checks and event rules

`config/zones.yaml` defines three example zones (`green_1`, `orange_1`, `red_1`) at a reference resolution of `1280×720`. When a webcam or uploaded clip runs at a different resolution, `scale_config()` scales polygon vertices proportionally to the actual frame dimensions before running `cv2.pointPolygonTest` on each track's bottom-center foot coordinate. Example polygons remain demonstration geometry and must be calibrated with HSE personnel for any real camera installation.

The previously reported counter-reset defect in `SafetyRules` has been resolved and unit-tested:

- Counters are consistently keyed and reset under `(track_id, event_type, zone_id)` whenever a violation clears on a frame or when a track moves between zones.
- Default `--debounce` was calibrated from `30` to `15` processed frames (~1.0 s at 30 fps with `stride=2`, matching the design target of 1.0–1.5 s).
- Per-track cooldown (`default=30.0 s`) suppresses duplicate event emissions while exposing remaining cooldown seconds to the live dashboard.

### 3.5 Database and dashboard workflow

Every newly emitted event starts with status `pending` (with legacy `new` and `in_progress` statuses still accepted for backward compatibility). Operators review evidence snapshots and record decisions via **Confirm** (`verified`), **Reject** (`rejected`), or **Close** (`closed`), with optional comments stored via `update_status()`.

The dashboard (`src/dashboard.py`) has been upgraded from a static table viewer into a three-tab **Safety Operations Center**:

1. **Live Monitor & Real-Time Log:** starts/stops `LiveMonitorEngine` in a background thread for Webcam, Sample Video (with loop playback), or Upload Video sources. An `@st.fragment(run_every=0.35)` viewport streams annotated JPEG frames, 5 live KPIs, active per-track debounce progress bars, a filterable millisecond-stamped `SYSTEM / ZONE / DEBOUNCE / SNAPSHOT / DB / COOLDOWN` console, and auto-updating SQLite event cards with 1-click review buttons. Auto-refresh stops automatically when idle (0% idle CPU).
2. **Event Triage & Review:** provides multi-select filters (status, zone, priority, event type), KPI metrics (including rejected ratio as a false-alarm proxy), CSV export, a selectable queue with confidence progress bars, and an evidence inspector with Confirm / Reject / Close actions that clear selection upon save.
3. **Analytics & Zone Config:** displays zone and status bar charts, a rendered zone geometry schematic (`render_zone_map`), a zone rule and PPE checkpoint status table, and a confirmation-guarded SQLite reset utility for clean demonstrations.

The sidebar also exposes explicit **Database path**, **Zones config**, and **Refresh dashboard** controls to prevent working-directory database mismatches.

## 4. Data processing and information management

### 4.1 Input and processing steps

1. **Acquire:** select an authorized video file, uploaded clip, or local webcam index (`0..N`); verify source readability and consent/license status.
2. **Normalize timing & geometry:** run `resolve_video_fps()` to guard against bogus VFR container FPS headers and `scale_config()` to align zone polygons with the active frame resolution.
3. **Decode & stride:** decode frames via OpenCV with configurable frame stride (`default=2`) to sustain real-time CPU throughput.
4. **Infer & track:** run YOLO26 (`classes=[0]`) + ByteTrack for persistent person track IDs, and optionally run the configured PPE model for `helmet_classes` / `no_helmet_classes`.
5. **Associate & locate:** match helmet / no-helmet box centers to each person's upper-30% head region and test each person's bottom-center foot point against scaled zone polygons.
6. **Apply temporal rules:** update `(track_id, event_type, zone_id)` consecutive-frame debounce counters and cooldown timers; emit live telemetry states (`ZONE`, `DEBOUNCE`, `COOLDOWN`).
7. **Persist:** insert event rows into SQLite `events.db` (measuring insert latency in the live console) and write annotated evidence snapshots to `snapshots/event_<id>.jpg`.
8. **Review:** stream real-time updates to the Operations Center dashboard and persist human verification status (`verified`, `rejected`, `closed`) and comments.

### 4.2 Data contract

The SQLite `events` table stores 13 columns:

`id`, `event_type`, `timestamp`, `video_time_s`, `source`, `zone_id`, `priority`, `confidence`, `track_id`, `image_path`, `status`, `status_updated`, and `comment`.

Source footage, snapshots, weights, and event databases may contain sensitive workplace imagery. Only authorized, consenting footage should be processed; retention should be minimized and access restricted. No facial recognition is implemented or permitted.

### 4.3 Dataset status

The repository includes a 9.94-second simulated workshop sample clip (`data/videos/untitled.mp4`, `1280×720`, 298 frames, effective `29.99 fps`). Its formal provenance/licensing should still be documented before external submission. `data/ground_truth.csv` remains header-only (`clip,start_s,end_s,event_type,zone_id`), and the PPE checkpoint is not distributed in git. Therefore, a labeled multi-clip evaluation benchmark does not yet exist in the repository.

## 5. Evaluation and validation plan

### 5.1 Required test design

Prepare 3–5 short, authorized clips covering compliant and violating scenarios across helmet presence/absence, zone entry/exit, lighting variation, distance, camera angle, and occlusion, and annotate true violation intervals in `data/ground_truth.csv`. Using a matching tolerance (default `±2.0 s`), compute:

- **TP:** emitted event matches an unmatched labeled interval `[start_s - tolerance, end_s + tolerance]`.
- **FP:** emitted event matches no remaining labeled interval.
- **FN:** labeled interval has no matching emitted event.
- **Precision:** `TP / (TP + FP)`.
- **Recall:** `TP / (TP + FN)`.
- **Detection delay:** emitted event `video_time_s` minus labeled `start_s`.
- **Notification delay:** persistence/notification timestamp minus detection timestamp.

All clip conditions and raw counts (`TP`, `FP`, `FN`) must be reported alongside derived metrics without substituting projected targets for measurements.

### 5.2 Current validation status

**No operational detection-performance metrics (precision, recall, false-alert rate, or missed-hazard rate) are reported yet**, because `data/ground_truth.csv` has no labeled intervals and no external PPE checkpoint is bundled.

However, substantial **engineering and functional verification** has now been completed:

- **Automated test suite (`pytest -v`):** **18 passed, 1 skipped** (the optional bundled-PPE checkpoint test) with zero warnings, covering SQLite CRUD/schema (`tests/test_database.py`), helmet geometry, consecutive-frame counter reset, cooldown enforcement, and `ppe_enabled=False` behavior (`tests/test_rules.py`), YOLO26 defaults, bogus FPS clamping, and explicit missing `--ppe-model` error handling (`tests/test_pipeline.py`), interval-based ground-truth matching (`tests/test_evaluate.py`), and resolution scaling, zone-map rendering, live rule telemetry, and missing-source error handling (`tests/test_live_monitor.py`).
- **End-to-end YOLO26 CLI run (`data/videos/untitled.mp4`):** processed `29.99 fps`, `stride=2`, `149` output frames (`1280×720`, `14.996 fps`) in `26.1 s` on Intel macOS CPU, writing `outputs/untitled_yolo26_annotated.mp4`, logging 2 `zone_intrusion` events in `red_1` (`t=4.80 s`, `t=8.74 s`), and saving visually inspected snapshots (`snapshots/event_1.jpg`, `snapshots/event_2.jpg`).
- **Real-time live engine & UI verification:** `LiveMonitorEngine` streamed all `149` frames at `~9.5 FPS` on CPU, emitting all 7 telemetry log stages (`SYSTEM`, `WARN`, `ZONE`, `DEBOUNCE`, `COOLDOWN`, `DB`, `SNAPSHOT`). `src/dashboard.py` passed `streamlit.testing.v1.AppTest` with 0 exceptions and 0 warnings, including the end-to-end event `Confirm` (`verified`) persistence workflow.
- **Evaluation utility fix:** `src/evaluate.py` now matches against the full labeled interval `[start_s - tolerance, end_s + tolerance]` rather than only `start_s ± tolerance`. Automated multi-clip pipeline invocation and notification-delay capture remain future improvements.

## 6. Ethics, safety, and risk controls

- Obtain explicit authorization and consent before recording people in any workshop environment.
- Present every detection as a **potential safety report requiring competent human verification**, enforced via a persistent dashboard banner.
- Never deploy this prototype as a certified safety alarm, sole protective control, automated disciplinary tool, or substitute for qualified HSE inspections.
- Never couple the software to machinery interlocks or actuation circuits.
- Minimize retention of videos and evidence snapshots; exclude facial recognition permanently.
- Calibrate zone polygons and PPE rules with responsible HSE personnel before interpreting alerts in any physical facility.

Key technical risks include detector false negatives/positives, person-to-helmet geometric misassociation, ByteTrack ID switches under occlusion or low contrast, uncalibrated camera geometry, absent external PPE weights, and misinterpretation of unmeasured prototype performance. Operational risks include unauthorized recording, mismatched database paths, and operator over-reliance on AI suggestions.

## 7. Implementation status and development priorities

### 7.1 Implemented and verified in the repository

- Python package (`pyproject.toml`, `requirements.txt`) with `ultralytics>=8.4`, `lap>=0.5.12`, and Intel macOS ABI compatibility markers.
- **YOLO26** (`yolo26n.pt`) + ByteTrack CLI pipeline (`src/pipeline.py`, `safety-monitor`) verified end to end on `data/videos/untitled.mp4` with VFR FPS sanitization (`resolve_video_fps`) and color-coded zone/HUD overlays.
- Graceful PPE fallback (`ppe_enabled=False` when default weights are absent, `--no-ppe` flag, and explicit `no_helmet_classes` box extraction).
- Resolution-aware YAML zone polygon scaling (`scale_config`) and schematic renderer (`render_zone_map`).
- Corrected and unit-tested `SafetyRules` debounce counter-reset, zone-transition reset, cooldown suppression, and live telemetry state (`get_active_states`).
- Thread-safe `LiveMonitorEngine` (`src/live_monitor.py`) supporting Webcam, Sample Video (with loop), and Upload Video streaming with millisecond-stamped `ZONE / DEBOUNCE / SNAPSHOT / DB / COOLDOWN` logging.
- Three-tab Streamlit **Safety Operations Center** (`src/dashboard.py`) with `@st.fragment` auto-refresh, live debounce progress gauges, real-time log console, quick-review event cards, CSV export, triage inspector (`Confirm` / `Reject` / `Close`), analytics charts, and guarded DB reset.
- Interval-based evaluation utility (`src/evaluate.py`) and 18 passing automated tests (`pytest -v`).
- Cross-platform ReportLab PDF generator (`scripts/build_report.py`) verified on macOS.

### 7.2 Not yet demonstrated or complete

- External licensed PPE/helmet weights (`models/yolov8s_ppe.pt` or a fine-tuned YOLO26 PPE checkpoint) are not bundled in the repository.
- Ground-truth labels in `data/ground_truth.csv` and measured multi-clip precision, recall, false-alert, and delay results are still absent.
- Example zone polygons in `config/zones.yaml` have not been calibrated against a real workshop camera plan with HSE personnel.
- Sample-video provenance/licensing and external checkpoint license documentation remain to be finalized.
- `src/evaluate.py` evaluates already-persisted DB rows rather than orchestrating batch inference across clips automatically or measuring notification delay.
- Dashboard triage records status and comments, but does not yet manage corrective-action owners, deadlines, or escalation notifications.

### 7.3 Recommended next steps

1. Obtain and document a licensed PPE/helmet checkpoint (or fine-tune `yolo26n.pt`/`yolo26s.pt` on a licensed hard-hat dataset) and verify its `model.names` mapping against `config/zones.yaml`.
2. Record or source 3–5 authorized test clips covering compliant and violating conditions (lighting, distance, occlusion) and populate `data/ground_truth.csv`.
3. Calibrate zone polygons to the actual camera perspective and validate boundary behavior with HSE stakeholders.
4. Run the full pipeline + `src/evaluate.py` across the labeled clips and report measured `TP`, `FP`, `FN`, precision, recall, and detection delay honestly alongside clip conditions.
5. Extend `src/evaluate.py` into a one-command multi-clip runner and add owner/deadline fields to the dashboard triage workflow in Phase 3.

## 8. Running the current prototype

Create a Python 3.10–3.12 virtual environment from the repository root and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[test,report]"
```

**Option A — Real-Time Safety Operations Center (Webcam, Sample Video, or Upload directly in browser):**

```bash
streamlit run src/dashboard.py
```

Open `http://localhost:8501`, select **Webcam** (index `0`), **Sample Video**, or **Upload Video** in the sidebar Control Deck, and click **Start Live Monitor** to watch live YOLO26 detections, debounce progress gauges, and real-time `ZONE / DEBOUNCE / SNAPSHOT / DB` logging.

**Option B — Batch / CLI Detection Pipeline:**

```bash
python -m src.pipeline \
  --source data/videos/untitled.mp4 \
  --output outputs/untitled_yolo26_annotated.mp4
```

Ultralytics automatically downloads `yolo26n.pt` on first use (`ultralytics>=8.4`). If `models/yolov8s_ppe.pt` is absent, the pipeline warns and runs with `zone_intrusion` enabled and `no_helmet` safely disabled; supply a licensed PPE checkpoint with `--ppe-model` to enable helmet compliance checks. To run the automated test suite and regenerate this report:

```bash
pytest -v
python scripts/build_report.py
```

## 9. Conclusion

MecaIntelligence demonstrates a clean, modular, human-in-the-loop architecture separating learned vision inference (YOLO26 + ByteTrack) from inspectable spatial/temporal safety rules, durable SQLite evidence storage, and real-time operator telemetry.

With the YOLO26 migration, VFR timing and debounce fixes, thread-safe live camera streaming, three-tab Safety Operations Center, and 18 passing automated tests, the prototype has progressed from an unverified scaffold to a **functional, demonstrable PoC**. Supplying a licensed PPE checkpoint, calibrating real workshop zones, and running measured multi-clip evaluation remain essential prerequisites before making any operational accuracy or industrial impact claims.

## References and project materials

1. Blue Forge, *Intelligent Industrial Safety Monitoring System (MecaIntelligence): PoC specification and engineering documentation*, project `README.md`, repository branch `feat/yolo26-realtime-dashboard` (PR #1).
2. International Organization for Standardization, **ISO 45001**, *Occupational health and safety management systems — Requirements with guidance for use*. Consult the current licensed standard for formal requirements.
3. International Organization for Standardization, **ISO 12100**, *Safety of machinery — General principles for design — Risk assessment and risk reduction*. Consult the current licensed standard for formal requirements.
4. Ultralytics YOLO26 (`ultralytics>=8.4`) documentation and model/dataset license terms, to be documented for all checkpoints selected for evaluation and deployment.

> This report is an engineering description of a proof-of-concept prototype. It is not a workplace risk assessment, legal opinion, certification, or guarantee of safety-system performance.
