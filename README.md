# IoTGuard — IoT Intrusion & Anomaly Detection

University IoT course project (Kerem Yılmaz, Muhammet Burak Asarcıklı).

The project has two **scientifically separate** experiments and one dashboard:

| | Experiment A — offline NIDS | Experiment B — MQTT testbed |
|---|---|---|
| Data | CICIoT2023 (public, packet-window features) | Our own MQTT traffic: simulated devices and one physical ESP32 (DHT + button; alarm shown by the dashboard's virtual alarm) |
| Task | Supervised binary classification (benign vs. attack) | Unsupervised behavioural anomaly detection at the MQTT subscriber |
| Models | Dummy, Decision Tree, Random Forest, XGBoost | Topic-allowlist rule, calibrated z-score baseline, Isolation Forest + hybrid alarm policy |
| Status | Complete (`results/offline/final/`) | Software complete and evaluated with simulated devices (`results/testbed/sim/`); firmware compile-checked; **physical hardware runs not yet performed** |

> Experiment A does **not** validate Experiment B: different data, network layer and learning setup.
> Experiment B is application-layer monitoring at an MQTT subscriber; it is not packet-level
> intrusion detection. Simulated and physical results are recorded, trained and reported separately.

Documentation: [methodology](docs/methodology.md) · [architecture](docs/architecture.md) ·
[data provenance](docs/data_provenance.md) · [references](docs/references.md) ·
[hardware plan](docs/hardware_plan.md) · [hardware day guide](docs/hardware_day.md) ·
[firmware](firmware/README.md) · [Turkish presentation draft](docs/presentation/sunum_taslagi.md).

## Setup (Windows, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,hw]"      # hw = pyserial (optional, only for the unused serial alarm bridge)
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt   # exact versions of the reported results
.\.venv\Scripts\python.exe -m pytest -q                                # full suite (integration tests start their own brokers)
```
Tested with Python 3.14.0 on Windows 11 (Intel Core Ultra 7 255HX, 16 GB RAM), CPU only.
Mosquitto 2.0.x is needed for Experiment B (`C:\Program Files\mosquitto`).

## Quick start — software demo

```powershell
.\scripts\demo.ps1 start      # broker (if needed) + monitor + simulator service + alarm display + dashboard
.\scripts\demo.ps1 status
.\scripts\demo.ps1 stop       # clean shutdown (monitor publishes "offline (shutdown)")
```
The dashboard opens at <http://127.0.0.1:8501> (loopback only): **Live Security Monitor**
(SIMULATION / PHYSICAL HARDWARE badge, device cards, rates, payloads, IF and z-score scores with
thresholds, topic violations, virtual alarm, event timeline with the responsible detector, buttons
to start one bounded scenario), **Offline Experiments** (Experiment A and the testbed evaluations) and
**Event History** (filter, search, CSV export). The launcher refuses to start next to another
monitor, recorder or simulator, so recordings are never duplicated. Logs: `data/run/logs/<session>/`.
Needs the simulator model (`models/testbed/sim/detectors.joblib`, see below).

## Experiment A — reproduce

```powershell
.\.venv\Scripts\python.exe -m iotguard.offline.acquire --workers 8              # 309 CSV files (~8.9 GB), hash-verified
.\.venv\Scripts\python.exe -m iotguard.offline.pipeline --profile smoke          # ~100k rows, quick check
.\.venv\Scripts\python.exe -m iotguard.offline.pipeline --profile final          # ~1M rows, reported results
```
Settings: [configs/offline.toml](configs/offline.toml). Outputs: `results/offline/<profile>/`
(`metrics.csv`, `metrics_table.md`, confusion matrices, split/dedup/audit reports, `run_info.json`,
figures in `figures/light|dark`). Headline (test, once per model): best macro-F1 0.916 (S1 random)
and 0.937 (S2 hybrid capture-aware split), both Random Forest; XGBoost has the lowest FPR (0.023–0.033).
Details and limitations: [methodology §A](docs/methodology.md).

## Experiment B — MQTT testbed

Topics: `iotguard/dev/<device>/telemetry|status` (allowlisted), other device suffixes (unexpected-topic
scenario), `iotguard/control/<device>/scenario` (ground truth only, **never a feature**),
`iotguard/alarm/state` (retained, QoS 1, heartbeat 2 s, Last Will `offline`). Scenarios (bounded by
`[limits]`: ≤ 50 msg/s, ≤ 4 KB, ≤ 60 s; loopback/private brokers only): `high_rate`, `large_payload`,
`unexpected_topic`, `irregular_interval`.

**Reproduce the simulator results** (broker on 127.0.0.1:1883: `.\scripts\run_broker.ps1`):
```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m iotguard.testbed.record --session sim_train_normal   --kind sim_train_normal --mode normal --duration 1200
& $py -m iotguard.testbed.record --session sim_cal_normal_20m --kind sim_val_normal   --mode normal --duration 1200
& $py -m iotguard.testbed.train_detectors --profile sim --train sim_train_normal --calibrate sim_cal_normal_20m
& $py -m iotguard.testbed.record --session sim_eval_04 --kind sim_eval --mode eval --model sim   # also _05, _06
& $py -m iotguard.testbed.evaluate --profile sim --sessions sim_eval_04 sim_eval_05 sim_eval_06
```
(The reported sessions 04–06 were recorded in parallel on loopback brokers 1883/1884/1885 with `--port`.)
Session names are seed tags, so recordings are reproducible; each prints a replay check (live windows =
offline recomputation). Outputs: `results/testbed/sim/` — `metrics_tables.md`, `policy_comparison.csv`,
event/window/false-alarm CSVs, `model_card.json`, `policy_freeze.json`, figures.

**Final simulator results** (model `48a0fb3b0c41`, frozen hybrid policy, 24 events, [methodology §B.10](docs/methodology.md)):

| | Original policy | Hybrid policy |
|---|---|---|
| Events reaching red | 18/24 | 24/24 |
| Median latency to red (live) | 0.8 s | 2.8 s |
| False-alarm episodes per device-hour | 18.7 | 6.2 |
| Green during no-scenario time | 81.6 % | 93.2 % (92.8 % as published live; 95 % target **not** met) |

Per detector: z-score baseline recall 1.00 / FPR 0.03 %; Isolation Forest recall 0.42 / FPR 0.87 %
(misses large payloads: score saturation); topic rule exact for its scenario only.

**Simulator service** (used by the dashboard and the launcher; control channel on 127.0.0.1 with a token):
```powershell
& $py -m iotguard.testbed.sim_service serve --tag my_demo     # continuous normal traffic
& $py -m iotguard.testbed.sim_service inject --scenario high_rate --device sim02
& $py -m iotguard.testbed.sim_service status
```

**Physical hardware** (not yet performed): **one ESP32** (`node02`: DHT telemetry + button-triggered
scenarios) and nothing else; the alarm is shown by the dashboard's **virtual alarm** (no Arduino Uno, no
physical alarm device). Plan: [docs/hardware_plan.md](docs/hardware_plan.md);
step-by-step procedure with exact commands: [docs/hardware_day.md](docs/hardware_day.md). Separate
hardware model (`--profile hw`, `configs/testbed.hw.toml`), guided recordings (`iotguard.testbed.hw_session`),
demo: `.\scripts\demo.ps1 start -Mode hw`. The serial alarm bridge and `firmware/uno_alarm` stay in the
repository but are not part of this experiment.

## Tests

`pytest -q` runs unit tests (features, detectors, calibration ties, alarm policy, alarm view, storage,
simulator, tooling), the evaluation end-to-end test, dashboard tests (Streamlit AppTest on a synthetic
database) and integration tests over real MQTT with their own Mosquitto on a free loopback port:
monitor failure (hung, killed → Last Will), broker outage and recovery, clean shutdown, and the simulator
service with all four scenarios. The integration tests take about 4 minutes and are skipped without Mosquitto.
A full launcher run (all four scenarios → warning → alarm → normal, clean shutdown) is recorded in
[methodology §B.12](docs/methodology.md).

## Repository layout

```
configs/            experiment configuration (TOML) and Mosquitto configs
src/iotguard/       offline/ = Experiment A; testbed/ = Experiment B; dashboard/ = Streamlit app
firmware/           node02_button (the ESP32 used); optional/unused: uno_alarm, node01_sensor, node03_alarm
scripts/            demo.ps1 (launcher), run_broker.ps1
tests/              pytest suite
docs/               methodology, architecture, provenance, references, hardware guides, presentation (TR)
results/            small result files and figures (no datasets or model weights)
data/, models/      local only, git-ignored
```
