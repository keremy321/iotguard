# Phase 3B — Hardware implementation plan (one ESP32 + DHT + button, virtual alarm)

> **Status:** firmware is in `firmware/`, compile-checked but not flashed. Nothing has been run on real
> boards, and no firewall or network setting has been changed. The step-by-step procedure for the
> hardware day is [hardware_day.md](hardware_day.md).
>
> **Change of 2026-12-14 (before any hardware data):** the Arduino Uno alarm panel was dropped. The
> hardware experiment uses only **one ESP32 with a DHT sensor and a button**; the alarm is shown by the
> dashboard's **virtual alarm**. Previous experiments (simulator results in `results/testbed/sim/`,
> Experiment A) and the frozen alarm policy (`results/testbed/sim/policy_freeze.json`) are unchanged.

**Available hardware:** one ESP32, a DHT sensor and a push button. The original three-ESP32 design
(node01 sensor, node02 button, node03 alarm) is reduced to:

| Component | Role | Implementation |
|---|---|---|
| **ESP32** (`node02`) | The only physical IoT device. It publishes DHT telemetry once per second and runs the bounded anomaly scenarios when its button is pressed. | `firmware/node02_button` (`USE_DHT 1`) |
| Laptop | Mosquitto broker, monitor (detection and alarm state), dashboard. | — |
| **Virtual alarm** | The alarm indicator: an MQTT subscriber inside the dashboard with the same rules as a physical alarm node (`AlarmView`). | `src/iotguard/dashboard/live.py` |

All detection stays on the laptop. The ESP32 only produces traffic; the dashboard only displays the
alarm state. There is no physical alarm device, and the ESP32's on-board LED only shows that a scenario
is running. The hardware therefore demonstrates the **device → broker → detection** path physically, and
the alarm path as software.

**What is no longer used:** the `firmware/uno_alarm` sketch and the serial alarm bridge
(`iotguard.testbed.alarm --serial`, launcher `--alarm-port`) remain in the repository and are
unit-tested, but they are **not part of this experiment** and are not used. They can be used again if an
Uno is added later; that would not change any recording or result, because the alarm display only
subscribes. `node01_sensor` and `node03_alarm` also stay as optional sketches (see §8).

---

## 1. Network and broker (needs your permission before any change)

| Item | Plan |
|---|---|
| Isolated network | Windows **Mobile hotspot** on the laptop, **2.4 GHz** band (the ESP32 has no 5 GHz radio), own SSID and WPA2 password. Host IP normally `192.168.137.1`. Fallback: a travel router or phone hotspot used only for the testbed. |
| Broker | `configs/mosquitto/mosquitto.testbed.conf` created from the `.example` file: listeners on `127.0.0.1` and the hotspot IP only (never `0.0.0.0`), `allow_anonymous false`, `password_file` (git-ignored, created with `mosquitto_passwd`). |
| Firewall | One inbound rule for TCP 1883, **scoped to 192.168.137.0/24**. **Not created: requires your explicit decision** (command in hardware_day.md §3.4). |
| Monitor and dashboard | Run on the laptop and connect through `127.0.0.1`, with the password from the `IOTGUARD_MQTT_PASSWORD` environment variable. |
| ESP32 credentials | `firmware/node02_button/secrets.h` (git-ignored): `WIFI_SSID`, `WIFI_PASS`, `MQTT_HOST`, `MQTT_USER`, `MQTT_PASS`. `firmware/secrets.h.example` holds placeholders only. |

## 2. ESP32 — node02: DHT telemetry + button-triggered bounded scenarios

- Wi-Fi with retry, MQTT 3.1.1 via PubSubClient, reconnect with back-off (1 s → max 5 s), client id
  `iotguard-node02`, keepalive 30 s. It never publishes to `iotguard/alarm/#`.
- Reads the DHT22 (or DHT11: set `DHT_TYPE` in `config.h`) every 2 s and caches the last value.
- Publishes telemetry to `iotguard/dev/node02/telemetry` every **1.0 s ± 0.1 s** (uniform jitter, the
  same as the simulator), QoS 0, and a status message to `iotguard/dev/node02/status` every 30 s.
- **Fixed-length payloads** (zero-padded string fields), so the payload size of normal traffic does not
  drift with uptime or sequence numbers (`mean_payload` is a model feature):
  `{"d":"node02","seq":"00000123","temp":"23.45","hum":"45.1","rssi":"-061","up":"00012345","err":"0"}`.
  A failed DHT read keeps the length and sets `err` to `"1"`.
- **Push button** (debounced 50 ms; presses during a scenario or the 30 s cool-down are ignored) starts
  the next scenario in a fixed cycle: `high_rate → large_payload → unexpected_topic → irregular_interval`.
  Serial commands `1`–`4` start the same scenarios if the button fails.
- Before a scenario it publishes `{"device":"node02","scenario":"<name>","event":"start"}` on
  `iotguard/control/node02/scenario`, and `"event":"end"` afterwards. This is ground truth only and never
  a model input.
- Parameters are compile-time constants identical to `configs/testbed.toml`, with hard caps checked by
  `static_assert`: ≤ 50 msg/s, payload ≤ 4096 bytes, ≤ 60 s per scenario.

  | Scenario | Firmware behaviour | Duration |
  |---|---|---|
  | high_rate | telemetry at 20 msg/s | 20 s |
  | large_payload | telemetry padded to 1,500–3,000 bytes (`setBufferSize(3328)`) | 20 s |
  | unexpected_topic | normal telemetry + 1 msg/s on `cmd/exec`, `config/dump`, `debug/shell`, `ota/upload` | 20 s |
  | irregular_interval | bursts of 5 messages 50 ms apart, then 4–7 s pauses | 30 s |
- The scenario LED is on while a scenario runs. Scenario traffic goes only to our own broker on the
  isolated network.

## 3. Alarm path: monitor → MQTT → virtual alarm

```
monitor ──MQTT iotguard/alarm/state (retained, QoS 1, heartbeat 2 s, Last Will "offline")──► broker
                                                                                              │
                                                       dashboard virtual alarm (AlarmView) ◄──┘
```

- The monitor publishes the alarm state exactly as in the simulator experiment (hybrid policy, latches
  5 s yellow / 10 s red, heartbeat, Last Will). The dashboard's virtual alarm is an MQTT subscriber
  (`AlarmDisplayClient`) with the `AlarmView` rules: green is shown only with a live heartbeat; stale
  retained states are never shown; `offline` (Last Will or clean shutdown), a broker disconnect, or no
  heartbeat for 6 s → STALE / OFFLINE.
- The launcher also starts a log-only alarm display (one JSON line per change), which is the same
  `AlarmView` without serial output.

| Condition | Virtual alarm |
|---|---|
| `normal` with a fresh heartbeat | green, NORMAL |
| `warning` (hybrid policy: topic-rule alert, or 2 consecutive z-score / IF alerts on the device; latched 5 s) | yellow, WARNING |
| `alarm` (hybrid policy: 3 consecutive z-score / IF alerts on the device; latched 10 s by the monitor) | red, ALARM |
| stale: monitor offline, no heartbeat for > 6 s, broker lost | grey, STALE / OFFLINE |

**What is not shown on hardware:** a separate network node or physical device receiving the alarm, and the
PubSubClient rule for the missing retain flag (unit-tested in software). The fail-safe chain shown is
monitor (Last Will and heartbeat) → `AlarmView` in the dashboard.

## 4. Pins

| Signal | Classic ESP32 DevKit | ESP32-S3 DevKitC-1 | ESP32-C3 DevKitM/SuperMini |
|---|---|---|---|
| DHT data | GPIO 4 | GPIO 4 | GPIO 4 |
| button (to GND, `INPUT_PULLUP`) | GPIO 27 | GPIO 15 | GPIO 5 |
| scenario LED | GPIO 2 (on-board LED on most DevKits) | GPIO 16 + resistor (on-board RGB is addressable) | GPIO 6 + resistor |

The ESP32 sketch picks these pins automatically from the selected board (`config.h`). Avoided pins:
classic ESP32 strapping pins 0, 2, 5, 12, 15 for inputs, flash 6–11, input-only 34–39; ESP32-S3 0, 3,
45, 46 and 26–32; ESP32-C3 2, 8, 9, 12–17, 18/19.

## 5. Components

| Qty | Part | Notes |
|---|---|---|
| 1 | ESP32 development board | confirm the model (pins §4) |
| 1 | DHT22 (preferred) or DHT11 | 3-pin modules include the pull-up; a bare 4-pin sensor needs 10 kΩ DATA→3V3 |
| 1 | Push button (momentary) | to GND, internal pull-up |
| 0–1 | LED + 220–330 Ω | only for S3/C3 boards without a usable on-board LED |
| 1 | Breadboard, jumper wires | |
| 1 | USB **data** cable | Micro-USB or USB-C |

## 6. Wiring

```
ESP32 (node02)
  DHT VCC  -> 3V3   (not 5 V)
  DHT GND  -> GND
  DHT DATA -> GPIO4 (bare sensor: 10k DATA->3V3)
  GPIO27   -> button -> GND (active LOW)
  on-board LED (GPIO2) = scenario running
```
The ESP32 reaches the laptop over Wi-Fi; its USB cable is for power, flashing and the serial log.

## 7. Software setup

| Item | Version / status |
|---|---|
| esp32 by Espressif | 3.3.8 (installed) |
| PubSubClient (Nick O'Leary) | **must be installed** (Library Manager) |
| DHT sensor library (Adafruit) + Adafruit Unified Sensor, ArduinoJson | installed |

Compile results: [hardware_day.md](hardware_day.md) §5.2.

## 8. Hardware model: training, calibration and evaluation

The hardware model (profile **`hw`**) is trained, calibrated and reported **separately** from the
simulator model (`sim`). `train_detectors` and `evaluate` refuse sessions whose kind doesn't start with
`hw_`. No simulator may run on the testbed broker during hardware recordings. The procedure is the same
as for the simulator model (20-min normal training session, separate 20-min calibration session, 99th
percentile thresholds, frozen hybrid policy). The exact commands are in hardware_day.md §7.

**Consequences of a single device**, fixed now, before any hardware data exists:
- The model is trained on one device: ≈ 1,200 training windows and ≈ 1,200 calibration windows, a third
  of the simulator's. The 99th-percentile threshold therefore rests on ≈ 12 windows of the normal tail.
- **Three** evaluation sessions (`hw_eval_01`–`03`) with 8 button-triggered scenarios each → **24
  events**, the same number as the simulator evaluation. False-alarm rates rest on one device's
  normal time (about a third of the simulator evaluation's device-hours), so they are less precise.
- Results describe one ESP32 on one hotspot. They say nothing about several devices interfering with
  each other, and the alarm display is virtual (no physical alarm node was tested).

Thresholds and the alarm policy are never changed after seeing evaluation results. If the hardware
model is re-trained, all `hw_eval_*` sessions are recorded again.

**With more ESP32s later:** flash `node01_sensor` (second device: add `"node01"` to `[simulator]
devices` in `configs/testbed.hw.toml` **before** recording) and/or `node03_alarm` (Wi-Fi alarm
subscriber). Any change in devices needs new hardware recordings.

## 9. Phase 3B acceptance tests
1. The sketch compiles (done, see hardware_day.md §5.2). node02 telemetry appears at ~1 msg/s with
   `err:"0"` (DHT working).
2. Button: each press runs exactly one bounded scenario, with matching start/end messages in
   `ground_truth`.
3. Virtual alarm (hw demo): green with a live heartbeat; yellow → red during a button scenario; back to
   green after the latch.
4. Fail-safe: the virtual alarm shows STALE / OFFLINE when (a) the monitor is stopped or killed (Last
   Will), (b) the broker stops. It returns to green after recovery.
5. Live demo succeeds three times in a row.

## 10. Hardware risks
- The Windows hotspot must use 2.4 GHz. Some laptops switch the band automatically; set it explicitly.
- USB power: ESP32 brown-out resets during Wi-Fi bursts on weak ports. Use a short cable or a powered hub.
- DHT11 is slow and coarse (1 °C). Values are cached and read at most every 2 s.
- Wi-Fi jitter is larger than in the simulator. This is why the hardware model is trained on hardware
  data and not transferred from the simulator model.
- A single ESP32 is a single point of failure for the demo: keep the software demo as a fallback
  (hardware_day.md §10).
