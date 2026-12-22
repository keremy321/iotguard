// IoTGuard alarm panel on an Arduino Uno/Nano (single-ESP32 setup; replaces node03).
//
// The Uno has no network interface. The laptop runs the MQTT alarm subscriber
//     python -m iotguard.testbed.alarm --config configs/testbed.hw.toml --serial COM6
// which applies the full node03 display rules (live heartbeat, stale after 6 s, Last Will "offline",
// retained-message protection) and sends the resulting display over USB serial twice per second:
//     'G' green   'Y' yellow   'R' red   'S' stale/offline (blinking yellow)     (newline optional)
// Fail-safe on the Uno itself: no valid frame for LINK_TIMEOUT_MS (bridge stopped, cable pulled,
// laptop asleep) -> blinking yellow. Green is therefore only shown while the bridge is alive and the
// bridge itself only reports green with a fresh monitor heartbeat.
//
// Wiring: each LED anode -> 220 ohm -> pin, cathode -> GND.

const uint8_t PIN_GREEN = 9;
const uint8_t PIN_YELLOW = 10;
const uint8_t PIN_RED = 11;
const unsigned long BAUD = 115200;
const unsigned long LINK_TIMEOUT_MS = 3000;     // bridge sends every 500 ms
const unsigned long BLINK_HALF_PERIOD_MS = 250; // 2 Hz, same as node03

enum Display : char { GREEN = 'G', YELLOW = 'Y', RED = 'R', STALE = 'S' };

Display shown = STALE;
unsigned long lastFrame = 0;
bool linkSeen = false;

void setLeds(bool g, bool y, bool r) {
  digitalWrite(PIN_GREEN, g ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, y ? HIGH : LOW);
  digitalWrite(PIN_RED, r ? HIGH : LOW);
}

void setup() {
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  Serial.begin(BAUD);
  // power-on lamp test (wiring check): green, yellow, red, 300 ms each
  setLeds(true, false, false); delay(300);
  setLeds(false, true, false); delay(300);
  setLeds(false, false, true); delay(300);
  setLeds(false, false, false);
  Serial.println(F("IOTGUARD-UNO-ALARM 1.0 ready"));
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == GREEN || c == YELLOW || c == RED || c == STALE) {
      shown = (Display)c;
      lastFrame = millis();
      linkSeen = true;
    }                                            // anything else (newline, noise) is ignored
  }
  unsigned long now = millis();
  Display d = (linkSeen && now - lastFrame <= LINK_TIMEOUT_MS) ? shown : STALE;
  switch (d) {
    case GREEN:  setLeds(true, false, false); break;
    case YELLOW: setLeds(false, true, false); break;
    case RED:    setLeds(false, false, true); break;
    default:     setLeds(false, (now / BLINK_HALF_PERIOD_MS) % 2 == 0, false); break;
  }
}
