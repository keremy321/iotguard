# IoTGuard firmware

The available hardware is **one ESP32 with a DHT sensor and a push button** (no Arduino Uno), so one sketch is
used ([docs/hardware_plan.md](../docs/hardware_plan.md)). The alarm is shown by the dashboard's virtual alarm.

| Sketch | Board | Role | Network |
|---|---|---|---|
| `node02_button` | ESP32 | The only physical IoT device: DHT telemetry (`USE_DHT 1`) + push-button bounded scenarios | publishes `iotguard/dev/node02/telemetry` (1.0 s ± 0.1 s), `.../status` (30 s), scenario traffic, ground truth on `iotguard/control/node02/scenario` |

Kept in the repository but **not used** in the current experiment:

| Sketch | Role |
|---|---|
| `uno_alarm` | Arduino Uno / Nano LED alarm panel (D9 / D10 / D11), driven over USB by `python -m iotguard.testbed.alarm --serial COMx`. Dropped on 2026-12-14. |
| `node01_sensor` | second device: DHT telemetry `iotguard/dev/node01/telemetry` (add `"node01"` to `configs/testbed.hw.toml` before recording) |
| `node03_alarm` | Wi-Fi alarm subscriber of `iotguard/alarm/state` (QoS 1) with the same LED rules |

**ESP32 sketches**
* Each sketch folder needs its own `secrets.h` (copy of `firmware/secrets.h.example`, git-ignored).
* GPIOs are chosen automatically for classic ESP32, ESP32-S3 and ESP32-C3 in each sketch's `config.h`
  (table in `docs/hardware_plan.md` §4). Override a pin by editing `config.h`.
* Libraries: PubSubClient (Nick O'Leary) **must be installed**. ArduinoJson 7, DHT sensor library and
  Adafruit Unified Sensor are already installed. Board package: esp32 by Espressif 3.3.x.
* All timing is non-blocking (`millis()` schedules; no `delay()` in the main loop). Wi-Fi and MQTT
  reconnect with back-off (1 s → 5 s); the only blocking call is PubSubClient's TCP connect attempt
  (socket timeout 2 s). After a reconnect, telemetry restarts on its normal schedule (no catch-up burst
  that would look like an anomaly).
* Payloads have a fixed length (zero-padded string fields), so the payload size of normal traffic does
  not drift with uptime or sequence numbers.
* Serial monitor: 115200 baud; one status line every 10 s plus connection events. node02 also accepts
  the serial commands `1`–`4` (start a scenario) and `s` (status).

**Compile status** (no upload; commands and sizes in `docs/hardware_day.md` §5.2). `node02_button`
compiles for classic ESP32, ESP32-S3 and ESP32-C3 (68–74 % of program flash). It was checked with `--warnings all` and reports no sketch warnings. The ESP32 builds
used a placeholder `secrets.h` and PubSubClient 2.8.0 from a temporary library folder, so PubSubClient
still has to be installed in the Arduino IDE before the first real build. **Nothing has been flashed or
run on a board yet.**
