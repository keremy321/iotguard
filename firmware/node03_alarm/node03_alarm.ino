// IoTGuard node03 - physical MQTT security alarm (green / yellow / red LEDs).
//
// Subscribes to iotguard/alarm/state (QoS 1) and implements the reference subscriber logic
// AlarmView(retain_flag_available=False) of src/iotguard/testbed/alarm.py (unit-tested in Python):
//   * PubSubClient does not expose the MQTT retain flag. After every (re)connect and after an "offline"
//     message, the first live-looking message only primes (boot, seq); a colour is shown once a second
//     message with the same boot id and a higher seq arrives (<= 2 s with a running monitor). A stale
//     retained state from a crashed monitor is therefore never displayed as current.
//   * a message whose seq is <= the last accepted seq of the same boot is ignored;
//   * "offline" (monitor Last Will or clean shutdown) shows the stale pattern immediately;
//   * no accepted message for > 6 s, Wi-Fi or MQTT down, or not yet confirmed -> stale pattern.
// LEDs: normal -> green; warning -> yellow; alarm -> red; stale -> yellow blinking 2 Hz.
// The hybrid policy and the latches are applied by the monitor (single source of truth): warning =
// topic-rule alert or 2 consecutive z-score/IF alerts on one device; alarm = 3 consecutive.

#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include "config.h"
#if __has_include("secrets.h")
  #include "secrets.h"
#else
  #error "secrets.h missing: copy firmware/secrets.h.example to firmware/node03_alarm/secrets.h and fill it in"
#endif

enum AlarmState { ST_NONE = 0, ST_NORMAL, ST_WARNING, ST_ALARM, ST_OFFLINE };
enum Display { D_STALE = 0, D_GREEN, D_YELLOW, D_RED };
static const char *DISPLAY_NAME[] = {"STALE", "GREEN", "YELLOW", "RED"};

WiFiClient net;
PubSubClient mqtt(net);

static uint32_t nextWifiTry = 0, nextMqttTry = 0, mqttBackoff = RECONNECT_MIN_MS, nextDiag = 0;
static bool wasOnline = false;

// ---- AlarmView state (mirrors the Python reference)
static bool connected = false, confirmed = false, probeValid = false, haveLive = false;
static char probeBoot[40] = "", curBoot[40] = "";
static long probeSeq = -1, curSeq = -1;
static AlarmState curState = ST_NONE;
static uint32_t lastLive = 0;
static char reason[48] = "no live message yet";
static uint32_t nIgnoredOld = 0, nUnconfirmed = 0, nMalformed = 0, nAccepted = 0;
static Display shown = D_STALE;
static bool firstShow = true;

static inline bool due(uint32_t t) { return (int32_t)(millis() - t) >= 0; }

static AlarmState parseState(const char *s) {
  if (!strcmp(s, "normal")) return ST_NORMAL;
  if (!strcmp(s, "warning")) return ST_WARNING;
  if (!strcmp(s, "alarm")) return ST_ALARM;
  if (!strcmp(s, "offline")) return ST_OFFLINE;
  return ST_NONE;
}

static void viewOnConnect() { connected = true; confirmed = false; probeValid = false; }
static void viewOnDisconnect() { connected = false; strlcpy(reason, "disconnected from broker", sizeof(reason)); }

static void viewOnMessage(const byte *payload, unsigned int len) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, len) || !doc["state"].is<const char *>()) { nMalformed++; return; }
  AlarmState st = parseState(doc["state"].as<const char *>());
  if (st == ST_NONE) { nMalformed++; return; }
  if (st == ST_OFFLINE) {
    curState = ST_OFFLINE;
    haveLive = false;
    confirmed = false;
    probeValid = false;
    snprintf(reason, sizeof(reason), "monitor offline (%s)", doc["reason"] | "?");
    return;
  }
  const char *boot = doc["boot"] | "";
  long seq = doc["seq"] | -1L;
  if (!confirmed) {                              // retain flag unknown: require a second, newer heartbeat
    if (probeValid && !strcmp(probeBoot, boot) && seq > probeSeq) {
      confirmed = true;
    } else {
      strlcpy(probeBoot, boot, sizeof(probeBoot));
      probeSeq = seq;
      probeValid = true;
      nUnconfirmed++;
      return;
    }
  }
  if (!strcmp(boot, curBoot) && seq <= curSeq) { nIgnoredOld++; return; }
  strlcpy(curBoot, boot, sizeof(curBoot));
  curSeq = seq;
  curState = st;
  lastLive = millis();
  haveLive = true;
  nAccepted++;
  strlcpy(reason, "live", sizeof(reason));
}

static Display viewDisplay() {
  if (!connected || curState == ST_NONE || curState == ST_OFFLINE || !haveLive) return D_STALE;
  if (millis() - lastLive > STALE_AFTER_MS) { strlcpy(reason, "heartbeat timeout", sizeof(reason)); return D_STALE; }
  return curState == ST_NORMAL ? D_GREEN : curState == ST_WARNING ? D_YELLOW : D_RED;
}

// ---------------------------------------------------------------- LEDs
static void leds(bool g, bool y, bool r) {
  digitalWrite(PIN_GREEN, g ? HIGH : LOW);
  digitalWrite(PIN_YELLOW, y ? HIGH : LOW);
  digitalWrite(PIN_RED, r ? HIGH : LOW);
}

static void render(Display d) {
  switch (d) {
    case D_GREEN: leds(true, false, false); break;
    case D_YELLOW: leds(false, true, false); break;
    case D_RED: leds(false, false, true); break;
    default: leds(false, (millis() / STALE_BLINK_MS) % 2 == 0, false); break;   // 2 Hz blink, non-blocking
  }
  if (d != shown || firstShow) {
    Serial.printf("[alarm] %s (%s)\n", DISPLAY_NAME[d], reason);
    shown = d;
    firstShow = false;
  }
}

// ---------------------------------------------------------------- network
static void onMessage(char *topic, byte *payload, unsigned int len) {
  if (strcmp(topic, ALARM_TOPIC) == 0) viewOnMessage(payload, len);
}

static void networkLoop() {
  if (WiFi.status() != WL_CONNECTED) {
    if (wasOnline) { Serial.println("[wifi] connection lost"); wasOnline = false; }
    if (connected) viewOnDisconnect();
    if (due(nextWifiTry)) {
      Serial.printf("[wifi] connecting to %s ...\n", WIFI_SSID);
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS);
      nextWifiTry = millis() + 10000;
    }
    return;
  }
  if (!wasOnline) {
    wasOnline = true;
    Serial.printf("[wifi] connected, IP %s, RSSI %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    nextMqttTry = millis();
  }
  if (!mqtt.connected()) {
    if (connected) viewOnDisconnect();
    if (due(nextMqttTry)) {
      if (mqtt.connect("iotguard-" DEVICE_ID, MQTT_USER, MQTT_PASS) && mqtt.subscribe(ALARM_TOPIC, 1)) {
        mqttBackoff = RECONNECT_MIN_MS;
        viewOnConnect();
        Serial.printf("[mqtt] connected, subscribed to %s\n", ALARM_TOPIC);
      } else {
        Serial.printf("[mqtt] connect/subscribe failed (state %d), retry in %lu ms\n", mqtt.state(),
                      (unsigned long)mqttBackoff);
        mqtt.disconnect();
        nextMqttTry = millis() + mqttBackoff;
        mqttBackoff = min<uint32_t>(mqttBackoff * 2, RECONNECT_MAX_MS);
      }
    }
    return;
  }
  mqtt.loop();
}

// ---------------------------------------------------------------- setup / loop
void setup() {
  Serial.begin(115200);
  pinMode(PIN_GREEN, OUTPUT);
  pinMode(PIN_YELLOW, OUTPUT);
  pinMode(PIN_RED, OUTPUT);
  leds(true, true, true);                        // self-test: all LEDs on for 1 s
  delay(SELFTEST_MS);                            // setup only
  leds(false, false, false);
  Serial.printf("\n[iotguard] %s %s on %s, LEDs green GPIO %d, yellow GPIO %d, red GPIO %d\n", DEVICE_ID, FW_VERSION,
                BOARD_NAME, PIN_GREEN, PIN_YELLOW, PIN_RED);
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMessage);
  mqtt.setKeepAlive(MQTT_KEEPALIVE_S);
  mqtt.setSocketTimeout(MQTT_SOCKET_TIMEOUT_S);
  mqtt.setBufferSize(MQTT_BUFFER_BYTES);
  nextDiag = millis() + DIAG_INTERVAL_MS;
}

void loop() {
  networkLoop();
  render(viewDisplay());
  if (due(nextDiag)) {
    long age = haveLive ? (long)(millis() - lastLive) : -1;
    Serial.printf("[diag] wifi=%s mqtt=%s(%d) display=%s reason=%s last_live_ms=%ld accepted=%lu unconfirmed=%lu "
                  "old_seq=%lu malformed=%lu\n", WiFi.status() == WL_CONNECTED ? "up" : "down",
                  mqtt.connected() ? "up" : "down", mqtt.state(), DISPLAY_NAME[shown], reason, age,
                  (unsigned long)nAccepted, (unsigned long)nUnconfirmed, (unsigned long)nIgnoredOld,
                  (unsigned long)nMalformed);
    nextDiag = millis() + DIAG_INTERVAL_MS;
  }
}
