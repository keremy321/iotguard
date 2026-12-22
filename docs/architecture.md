# IoTGuard — architecture

IoTGuard has two scientifically separate parts that share only the repository and the dashboard:

* **Experiment A** — offline network-intrusion detection on the CICIoT2023 CSV feature release
  (packet-window features; Dummy / Decision Tree / Random Forest / XGBoost).
* **Experiment B** — an MQTT testbed with behavioural monitoring at the subscriber (application
  layer): simulated devices and one physical ESP32 node, three detectors, a hybrid alarm policy
  and a virtual alarm on the dashboard. This is **not** packet-level intrusion detection, and Experiment A does not
  validate it.

## 1. System overview (Experiment B, live)

```mermaid
flowchart LR
    subgraph Devices["Devices (one environment per session)"]
        N2["node02 ESP32<br/>DHT telemetry + button scenarios"]
        SIM["simulator service<br/>sim01-sim03 (loopback only)"]
    end
    B[("Mosquitto 2<br/>loopback / isolated hotspot<br/>auth on the testbed")]
    subgraph Monitor["Monitor (Python, one process)"]
        ING["ingest<br/>all topics (#)"] --> WIN["5 s windows, 1 s step<br/>8 features per device"]
        WIN --> GATE["gate<br/>warm-up / inactive"]
        GATE --> DET["detectors<br/>topic rule · z-score · Isolation Forest"]
        DET --> POL["hybrid alarm policy<br/>+ latches"]
        POL --> PUB["alarm publisher<br/>heartbeat 2 s, Last Will"]
    end
    DB[("SQLite (WAL)<br/>messages · windows · scores<br/>events · ground truth")]
    N2 & SIM -->|"iotguard/dev/&lt;id&gt;/…"| B
    N2 & SIM -.->|"iotguard/control/&lt;id&gt;/scenario<br/>ground truth only"| B
    B --> ING
    ING & WIN & DET & POL --> DB
    PUB -->|"iotguard/alarm/state (retained, QoS 1)"| B
    B -.->|"optional, unused in the single-ESP32 experiment"| BRG["serial alarm bridge<br/>(Arduino Uno panel)"]
    B --> VD["virtual alarm<br/>(dashboard)"]
    DB -->|"read-only"| DASH["Streamlit dashboard<br/>127.0.0.1:8501"]
    DASH -.->|"start one bounded scenario<br/>(loopback control channel, token)"| SIM
```

Ground-truth markers on `iotguard/control/#` are stored for evaluation and shown to the operator;
they are excluded from the features (unit-tested) and never reach a detector.

## 2. Detection and alarm pipeline (per device, every second)

```mermaid
flowchart TB
    W["window (t_end − 5 s, t_end]<br/>message_count, total/mean/std payload,<br/>mean/std inter-arrival, unique topics,<br/>unexpected-topic ratio"]
    W --> G{"gate"}
    G -->|"first 5 windows / ≥10 empty"| NS["not scored<br/>(resets runs)"]
    G -->|scored| R["topic allowlist rule<br/>≥ 1 foreign topic"]
    G -->|scored| Z["z-score baseline<br/>max |z| > thr"]
    G -->|scored| IF["Isolation Forest<br/>−score_samples > thr"]
    R -->|alert| Y1["yellow at once<br/>(never red alone)"]
    Z & IF -->|"alert run on the same device + detector"| RUN{"consecutive<br/>alerts"}
    RUN -->|1| LOG["logged only<br/>(stays green)"]
    RUN -->|2| Y2["yellow"]
    RUN -->|"≥ 3"| RED["red"]
    Y1 & Y2 & RED --> L["latch: red 10 s, yellow 5 s"]
    L --> S["alarm state: normal · warning · alarm<br/>(offline via Last Will / clean shutdown)"]
```

Thresholds: 99th percentile (numpy `higher`) of the detector's scores on a separate 20-minute
normal calibration session; ties with the threshold are not alerts.

## 3. Subscriber rules (alarm bridge, virtual alarm, optional node03)

```mermaid
stateDiagram-v2
    [*] --> Stale: boot / (re)connect
    Stale --> Probe: first non-offline message (may be a stale retained one)
    Probe --> Live: second message, same boot, higher seq
    Live --> Live: newer seq (normal → green, warning → yellow, alarm → red)
    Live --> Stale: > 6 s without message · disconnect
    Live --> Stale: offline message (Last Will or shutdown)
    Probe --> Stale: offline message
```

The dashboard's virtual alarm (and the optional serial alarm bridge) read the MQTT retain flag directly, so a retained message is never
shown and the first live heartbeat is accepted. The diagram shows the stricter variant for an ESP32
alarm node (node03, PubSubClient cannot see the retain flag): two-heartbeat confirmation. Both
behaviours are unit-tested in `AlarmView`.

The available hardware is **one ESP32 with a DHT sensor and a button**. The alarm is shown only by the
dashboard's virtual alarm; there is no physical alarm device (see [hardware_plan.md](hardware_plan.md)).
The serial bridge and the `uno_alarm` sketch are kept but unused.

## 4. Process view of the demo

```mermaid
flowchart LR
    L["scripts/demo.ps1 → iotguard.testbed.launcher<br/>start · status · stop<br/>(state: data/run/demo.json)"]
    L --> BR["mosquitto<br/>(only if port 1883 is free)"]
    L --> MON["monitor --model sim|hw<br/>session &lt;mode&gt;_demo_&lt;time&gt;"]
    L --> SVC["sim_service (sim mode only)"]
    L --> DISP["alarm display (log only;<br/>optional serial bridge, unused)"]
    L --> ST["streamlit dashboard"]
    MON -. "stop file → final windows,<br/>offline (shutdown)" .- L
```

The launcher refuses to start next to another monitor, recorder or simulator (no duplicate
recordings or devices) and stops its components through stop files (clean shutdown), killing only
processes it started.

## 5. Experiment A pipeline

```mermaid
flowchart LR
    D["CICIoT2023 CSV release<br/>309 files, 46.6 M rows"] --> S["uniform-rate sample<br/>(seeded, no class quotas)"]
    S --> C["clean (NaN / inf)"] --> DD["exact dedup +<br/>drop conflicting-label groups"]
    DD --> SP1["S1 random stratified 70/15/15"]
    DD --> SP2["S2 hybrid capture-aware<br/>(file- or block-disjoint)"]
    SP1 & SP2 --> AUD["shortcut audit on train/val<br/>→ feature sets F0 / F1 / F2 (frozen)"]
    AUD --> M["Dummy · DT · RF · XGBoost<br/>grid on validation macro-F1"]
    M --> T["test, once per model × feature set × split"]
```

## 6. Repository map

| Path | Content |
|---|---|
| `src/iotguard/offline/` | Experiment A pipeline (acquire, prepare, dedup, split, audit, train/eval, figures) |
| `src/iotguard/testbed/` | topics, storage, features, detectors, alarm (policy, view, display), monitor, simulator + service, record, replay, train/evaluate, figures, launcher, hardware helpers |
| `src/iotguard/dashboard/` | Streamlit app: live monitor, offline experiments, event history |
| `firmware/` | node02_button (the ESP32 used); uno_alarm, node01_sensor, node03_alarm (optional, unused) |
| `configs/` | `offline.toml`, `testbed.toml`, `testbed.hw.toml`, Mosquitto configs |
| `scripts/` | `demo.ps1` (launcher), `run_broker.ps1` |
| `results/` | metrics, tables and figures (small files); models and data stay git-ignored |
| `docs/` | methodology, provenance, architecture, hardware plan + hardware day, references, presentation |
