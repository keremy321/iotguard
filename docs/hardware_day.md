# Hardware day — step-by-step guide (one ESP32 + DHT + button, virtual alarm on the dashboard)

Everything below has been prepared without hardware. **Nothing here has been run on a real board
yet**: the firmware compiles (see §5), but flashing, Wi-Fi, wiring and all physical measurements are
still open. Physical results go to `results/testbed/hw/` and are never pooled with the simulator
results in `results/testbed/sim/`. Design and rationale: [hardware_plan.md](hardware_plan.md).

Setup (decided 2026-12-14, before any hardware data): **one ESP32 = node02** (DHT telemetry + push-button
scenarios, the only physical device). There is **no Arduino Uno** and no other physical alarm. The alarm
is the **virtual alarm on the dashboard**: an MQTT subscriber with the same rules as a physical panel
(heartbeat, stale after 6 s, Last Will, no stale retained state). Detection, features, models and the
frozen alarm policy are the same code as in the simulator experiment.

Estimated time: about 3 h (setup 40 min, recordings ≈ 80 min, training and evaluation 10 min, demo
rehearsal 20 min, buffer for troubleshooting).

Commands are for **PowerShell in the project folder** (`C:\Users\Kerem\Desktop\Projects\IoT Intrusion`).

```powershell
$cli = "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
$py  = ".\.venv\Scripts\python.exe"
```

---

## 0. Checklist of parts

| Qty | Part | For |
|---|---|---|
| 1 | ESP32 board + USB **data** cable | node02 |
| 1 | DHT22 (or DHT11) module | node02 |
| 1 | Push button (momentary) | node02 |
| 1 | LED + 220–330 Ω | "scenario running", only if the board has no usable on-board LED (S3/C3) |
| 1 | 10 kΩ resistor | only for a bare 4-pin DHT (modules have it) |
| 1 | Breadboard, 5–6 jumper wires | |
| 1 | Laptop with Wi-Fi (Mobile hotspot) | broker, monitor, dashboard (virtual alarm) |

## 1. Identify the board

1. Plug in the ESP32. Device Manager → *Ports (COM & LPT)* shows e.g. `Silicon Labs CP210x (COM5)` or
   `USB-SERIAL CH340 (COM5)`. ESP32-S3/C3 with native USB show `USB Serial Device (COMx)`. No port →
   charge-only cable or missing CP210x/CH340 driver.
2. Ask arduino-cli:
   ```powershell
   & $cli board list
   ```
3. Module marking: `ESP32-WROOM-32` / `ESP32-WROVER` → **classic ESP32** (FQBN `esp32:esp32:esp32`);
   `ESP32-S3-WROOM-1` → **ESP32-S3** (`esp32:esp32:esp32s3`); `ESP32-C3` / SuperMini → **ESP32-C3**
   (`esp32:esp32:esp32c3`). If unsure, flash with the classic FQBN: the upload fails with "This chip is
   ESP32-S3/C3, not ESP32", which names the chip.
4. Write down the COM port. Below, **COM5 = ESP32**; replace it with yours.

## 2. Wiring

| ESP32 signal | Classic ESP32 | ESP32-S3 | ESP32-C3 |
|---|---|---|---|
| DHT DATA | GPIO 4 | GPIO 4 | GPIO 4 |
| button (other leg → GND) | GPIO 27 | GPIO 15 | GPIO 5 |
| scenario LED (→ 220 Ω → LED → GND) | GPIO 2 (on-board) | GPIO 16 | GPIO 6 |

```
ESP32 (node02)
  DHT VCC  -> 3V3   (not 5 V)
  DHT GND  -> GND
  DHT DATA -> GPIO4 (bare sensor: 10k DATA->3V3)
  GPIO27   -> button -> GND (active LOW, internal pull-up)
  on-board LED (GPIO2) = scenario running (S3/C3: external LED + resistor)
  USB      -> laptop (power, flashing, serial log)
```

* DHT: VCC → **3V3** (not 5 V). A bare 4-pin sensor needs 10 kΩ DATA → 3V3. For a DHT11, set
  `#define DHT_TYPE DHT11` in `firmware/node02_button/config.h`.
* Button: one leg to the GPIO, the diagonal leg to GND.
* The LED on the ESP32 only shows "a scenario is running". It is **not** the alarm. The alarm is on the
  dashboard (§8).
* To use other pins, edit `PIN_…` in `firmware/node02_button/config.h`.

## 3. Isolated network, broker and credentials

**3.1 Hotspot.** Settings → Network & internet → Mobile hotspot: share over Wi-Fi, *Properties* →
name `IoTGuard-Testbed`, a new password, band **2.4 GHz**. Turn it on. Check the laptop address:
```powershell
Get-NetIPAddress -AddressFamily IPv4 | Where-Object IPAddress -like "192.168.137.*"
```
(normally `192.168.137.1`; use the printed address everywhere below).

**3.2 Broker password file** (git-ignored). The user name must be `iotguard` (as in `configs/testbed.hw.toml`):
```powershell
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -c configs\mosquitto\passwd iotguard
```

**3.3 Broker config** (git-ignored copy of the example; listeners on loopback and the hotspot address only):
```powershell
(Get-Content configs\mosquitto\mosquitto.testbed.conf.example) -replace "<TESTBED_IP>", "192.168.137.1" |
    Set-Content -Encoding ascii configs\mosquitto\mosquitto.testbed.conf
```

**3.4 Firewall — needs your explicit decision (not done automatically).** The ESP32 can only reach
the broker if Windows Firewall allows inbound TCP 1883 from the hotspot subnet. Narrowest rule
(run in an *administrator* PowerShell, only if you agree):
```powershell
New-NetFirewallRule -DisplayName "IoTGuard MQTT testbed" -Direction Inbound -Protocol TCP -LocalPort 1883 `
    -RemoteAddress 192.168.137.0/24 -Action Allow
# remove it after the demo:
Remove-NetFirewallRule -DisplayName "IoTGuard MQTT testbed"
```

**3.5 Password for the Python side** (current shell only; never stored in a file):
```powershell
$env:IOTGUARD_MQTT_PASSWORD = Read-Host "MQTT password for iotguard"
```

**3.6 Start the testbed broker** (own window; leave it running):
```powershell
.\scripts\run_broker.ps1 -Testbed
```
Check from a second window:
```powershell
& "C:\Program Files\mosquitto\mosquitto_sub.exe" -h 127.0.0.1 -u iotguard -P $env:IOTGUARD_MQTT_PASSWORD -t "iotguard/#" -v
```

## 4. ESP32 credentials (`secrets.h`, git-ignored)

```powershell
Copy-Item firmware\secrets.h.example firmware\node02_button\secrets.h
notepad firmware\node02_button\secrets.h     # set WIFI_SSID, WIFI_PASS, MQTT_HOST (192.168.137.1), MQTT_PASS
```

## 5. Library, compile and flash

**5.1 PubSubClient** (missing on this laptop; everything else is installed): Arduino IDE → Library
Manager → "PubSubClient" by Nick O'Leary → Install, or
```powershell
& $cli lib install PubSubClient
```

**5.2 Compile** (replace the FQBN with the board's, §1).
```powershell
& $cli compile --fqbn esp32:esp32:esp32 firmware\node02_button
```
Verified without hardware (arduino-cli 1.4.1, esp32 core 3.3.8, PubSubClient 2.8.0, placeholder
`secrets.h`): the build succeeds (exit code 0) with no warnings from the sketch sources. Program flash
used by node02_button (`USE_DHT 1`): classic ESP32 917,471 B (69 %), ESP32-S3 899,865 B (68 %),
ESP32-C3 973,203 B (74 %); checked 2026-12-10. The firmware is unchanged by the switch to the
virtual alarm. Compiling is not a functional test: Wi-Fi, MQTT, sensor and LED behaviour are verified
only from §5.3 (serial output) and §6–§8.

**5.3 Flash** (close any serial monitor on that port first):
```powershell
& $cli upload -p COM5 --fqbn esp32:esp32:esp32 firmware\node02_button
& $cli monitor -p COM5 -c baudrate=115200          # ESP32 log; Ctrl+C to leave
```
If the upload hangs at "Connecting...": hold **BOOT**, tap **EN/RST**, release BOOT. The Arduino IDE
works too (board "ESP32 Dev Module" / "ESP32S3 Dev Module" / "ESP32C3 Dev Module").

**Expected**
* `[iotguard] node02 … DHT on`, `[wifi] connected, IP 192.168.137.x`, `[mqtt] connected as iotguard-node02`,
  every 10 s a `[diag] …` line, and `serial commands: 1=high_rate …`.
* `mosquitto_sub` (§3.6) shows `iotguard/dev/node02/telemetry` once per second with `"err":"0"`
  (`"err":"1"` = DHT read failed).

## 6. Smoke tests (≈ 10 min)

Close the serial monitor afterwards (not required, but keeps the log window clear).

1. **Telemetry:** about 1 message per second on `iotguard/dev/node02/telemetry`, fixed payload length,
   `"err":"0"`, plausible `temp` / `hum` (breathe on the sensor: humidity rises).
2. **Button + ground truth:** with `mosquitto_sub` running, press the button once. The scenario LED lights
   for 20 s, `iotguard/control/node02/scenario` shows `start` and `end`, and 20 msg/s appear on node02's
   telemetry (high_rate). A second press within the 30 s cool-down is ignored (serial message). This
   advances node02's scenario cycle, which does not matter (sessions record scenario names from the markers).
3. **Reconnection:** switch the hotspot off for ~20 s and on again; the ESP32 reconnects within ~15 s
   (serial `[wifi] connected`, `[mqtt] connected`).

The virtual alarm is checked in §8 (it needs the trained hardware model).

## 7. Hardware recordings, model and evaluation (≈ 80 min)

Keep the setup unchanged during all recordings (same positions, same hotspot, laptop on AC power).
Nobody presses the button during the two normal sessions.

```powershell
# 7.1 normal training data (20 min) and a SEPARATE 20-min calibration session (same procedure as the simulator model)
& $py -m iotguard.testbed.hw_session --session hw_train_normal   --kind hw_train_normal --duration 1200
& $py -m iotguard.testbed.hw_session --session hw_cal_normal_20m --kind hw_val_normal   --duration 1200

# 7.2 train + calibrate the hardware model (profile hw; refuses sessions with scenario markers or sim_* kinds)
& $py -m iotguard.testbed.train_detectors --config configs\testbed.hw.toml --profile hw `
      --train hw_train_normal --calibrate hw_cal_normal_20m

# 7.3 THREE evaluation sessions (8 prompted button presses each = 24 events, as in the simulator evaluation)
& $py -m iotguard.testbed.hw_session --session hw_eval_01 --kind hw_eval --model hw --eval
& $py -m iotguard.testbed.hw_session --session hw_eval_02 --kind hw_eval --model hw --eval
& $py -m iotguard.testbed.hw_session --session hw_eval_03 --kind hw_eval --model hw --eval

# 7.4 evaluation with the frozen hybrid policy (same code and metrics as the simulator evaluation)
& $py -m iotguard.testbed.evaluate --config configs\testbed.hw.toml --profile hw --sessions hw_eval_01 hw_eval_02 hw_eval_03
```

Each `hw_session` run aborts if node02 is silent in the first 20 s, and ends with a JSON summary
(messages per device, scenario markers, `replay_check.identical` must be `true`). Summaries are in
`data/testbed/sessions/`. Each evaluation session takes about 12–13 min (60 s warm-up, then each
scenario plus at least 60 s of normal traffic). Results and figures go to `results/testbed/hw/` and are
also on the dashboard under *Offline Experiments → Experiment B (physical hardware)*. The alarm policy
is the frozen hybrid policy (`results/testbed/sim/policy_freeze.json`); do **not** tune it on the
hardware results. The number of sessions (3) is fixed here, before any hardware data exists.

## 8. Demo rehearsal (≈ 20 min, at least 3 complete runs)

```powershell
.\scripts\demo.ps1 start -Mode hw      # monitor (hw model) + dashboard with the virtual alarm; no serial port needed
# ... demo ...
.\scripts\demo.ps1 stop
```
(Without `-AlarmPort` the launcher only writes a log line per alarm change in
`data\run\logs\<session>\alarm_display.jsonl`; the visible alarm is the dashboard's virtual alarm.)

Script for one run:
1. The dashboard shows PHYSICAL HARDWARE, the node02 card is live and the virtual alarm is green (NORMAL).
2. Press the button (high_rate). Within ~3 s the virtual alarm goes yellow, then red. The event timeline
   names the detector.
3. After the scenario and the 10 s latch, the alarm returns to green.
4. Show *Event History* (incident with duration and "recovered") and *Offline Experiments*.

Optional failure demo: `.\scripts\demo.ps1 stop` → the virtual alarm shows STALE / OFFLINE at once
(Last Will / clean shutdown). Pulling the ESP32's power makes node02's card go stale (no telemetry).

## 9. Troubleshooting

| Symptom | Check / fix |
|---|---|
| No COM port | data cable, other USB port, CP210x/CH340 driver |
| ESP32 upload "Connecting…" timeout | BOOT + EN trick (§5.3); close the serial monitor first |
| `[wifi] connecting…` forever | 2.4 GHz band, SSID/password in `secrets.h`, hotspot on |
| `[mqtt] connect failed (state 5)` | wrong user/password (`mosquitto_passwd`), user must be `iotguard` |
| `state -2` (connection refused / timeout) | broker not running with `-Testbed`, wrong `MQTT_HOST`, firewall rule (§3.4) |
| `[dht] read failed` / `"err":"1"` | DATA on GPIO 4, VCC on 3V3, pull-up for bare sensors, `DHT_TYPE` matches the sensor |
| Launcher: "refusing to start: other IoTGuard processes" | a recording or older demo still runs: `.\scripts\demo.ps1 status` / `stop` |
| Launcher: "set $IOTGUARD_MQTT_PASSWORD" | §3.5 in the same PowerShell window |
| Launcher: "model missing" | §7.2 not done yet (the demo needs `models\testbed\hw\detectors.joblib`) |
| Dashboard virtual alarm stays STALE | monitor running? `mosquitto_sub -t iotguard/alarm/state` shows heartbeats every 2 s? password set in the shell that started the demo? |
| Brown-outs / random resets | power from a powered hub, shorter cable |

## 10. Fallbacks

* **No Wi-Fi / network problems:** run the software demo (`.\scripts\demo.ps1 start`), which uses the same
  monitor, detectors, alarm policy and dashboard with simulated devices. Say clearly that it is the
  simulation.
* **DHT broken:** node02 keeps publishing fixed-length telemetry (`err:"1"`); detection does not use the
  values. Before the recordings you can also set `USE_DHT 0` (fixed placeholder values, `err:"2"`), but
  then keep it for **all** hardware sessions.
* **Button broken:** node02 serial commands `1`–`4` (serial monitor on COM5) start the same bounded scenarios.
* **Not enough time for the hardware recordings:** present the simulator results and mark the
  hardware results as not measured (the slides have placeholders). Do not reuse the simulator
  model for hardware sessions (the tools refuse it).

## 11. After the demo

```powershell
.\scripts\demo.ps1 stop
Remove-NetFirewallRule -DisplayName "IoTGuard MQTT testbed"     # if created in §3.4
```
Turn the hotspot off. Fill the hardware placeholders in `docs/presentation/` with the
`results/testbed/hw/` numbers and photos.
