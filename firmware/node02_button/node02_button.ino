// IoTGuard node02 - normal telemetry plus bounded anomaly scenarios started with a push button.
//
// Normal: iotguard/dev/node02/telemetry every 1.0 s +/- 0.1 s, iotguard/dev/node02/status every 30 s.
// Button (to GND, INPUT_PULLUP, debounced) starts the next scenario of the fixed cycle
//   high_rate -> large_payload -> unexpected_topic -> irregular_interval
// Serial commands (115200 baud): 1..4 start that scenario, s prints status. Presses/commands are ignored
// while a scenario runs and during the cool-down (no overlapping scenarios).
// Ground truth: {"device":"node02","scenario":..,"event":"start"|"end"} on iotguard/control/node02/scenario
// (for evaluation only; never a detector input). Every scenario is bounded in rate, payload and duration
// (static_assert against the [limits] of configs/testbed.toml) and goes only to our own broker.

#include <WiFi.h>
#include <PubSubClient.h>
#include "config.h"
#if __has_include("secrets.h")
  #include "secrets.h"
#else
  #error "secrets.h missing: copy firmware/secrets.h.example to firmware/node02_button/secrets.h and fill it in"
#endif

static_assert(HIGH_RATE_HZ + 0 <= LIMIT_MAX_RATE_HZ, "high_rate exceeds max rate");
static_assert(UNEXPECTED_TOPIC_HZ + 1000 / TELEMETRY_INTERVAL_MS <= LIMIT_MAX_RATE_HZ, "unexpected_topic exceeds max rate");
static_assert(1000 / IRREGULAR_BURST_GAP_MS <= LIMIT_MAX_RATE_HZ, "irregular burst exceeds max rate");
static_assert(LARGE_PAYLOAD_MAX_BYTES <= LIMIT_MAX_PAYLOAD_BYTES, "payload exceeds max payload");
static_assert(LARGE_PAYLOAD_MIN_BYTES > 0 && LARGE_PAYLOAD_MIN_BYTES <= LARGE_PAYLOAD_MAX_BYTES, "bad payload range");
static_assert(MQTT_BUFFER_BYTES >= LARGE_PAYLOAD_MAX_BYTES + 64, "MQTT buffer too small for large_payload");
static_assert(HIGH_RATE_DURATION_MS <= LIMIT_MAX_SCENARIO_MS && LARGE_PAYLOAD_DURATION_MS <= LIMIT_MAX_SCENARIO_MS &&
              UNEXPECTED_TOPIC_DURATION_MS <= LIMIT_MAX_SCENARIO_MS && IRREGULAR_DURATION_MS <= LIMIT_MAX_SCENARIO_MS,
              "scenario longer than max duration");

static const char *TOPIC_TELEMETRY = "iotguard/dev/" DEVICE_ID "/telemetry";
static const char *TOPIC_STATUS = "iotguard/dev/" DEVICE_ID "/status";
static const char *TOPIC_CONTROL = "iotguard/control/" DEVICE_ID "/scenario";
static const char *UNEXPECTED_SUFFIXES[] = {"cmd/exec", "config/dump", "debug/shell", "ota/upload"};

enum Scenario { NONE = -1, HIGH_RATE = 0, LARGE_PAYLOAD, UNEXPECTED_TOPIC, IRREGULAR, N_SCENARIOS };
static const char *SCENARIO_NAME[] = {"high_rate", "large_payload", "unexpected_topic", "irregular_interval"};
static const uint32_t SCENARIO_MS[] = {HIGH_RATE_DURATION_MS, LARGE_PAYLOAD_DURATION_MS, UNEXPECTED_TOPIC_DURATION_MS,
                                       IRREGULAR_DURATION_MS};

WiFiClient net;
PubSubClient mqtt(net);
#if USE_DHT
DHT dht(PIN_DHT, DHT_TYPE);
#endif

static uint32_t nextWifiTry = 0, nextMqttTry = 0, mqttBackoff = RECONNECT_MIN_MS;
static uint32_t nextTelemetry = 0, nextStatus = 0, nextDiag = 0;
#if USE_DHT
static uint32_t nextDht = 0, dhtErrors = 0;
#endif
static uint32_t seqNo = 0, published = 0, publishFailed = 0, mqttConnects = 0;
static float lastTemp = NAN, lastHum = NAN;
static bool wasOnline = false;

// scenario state
static Scenario active = NONE;
static int nextInCycle = 0;
static uint32_t scenarioStart = 0, scenarioEnd = 0, cooldownUntil = 0, nextExtra = 0;
static int burstLeft = 0;
static bool endPending = false;                  // ground-truth "end" still to be published (after an outage)
static Scenario endPendingScenario = NONE;
static uint32_t scenariosRun = 0;

// button
static int lastReading = HIGH, stableState = HIGH;
static uint32_t lastChange = 0;

static char big[LARGE_PAYLOAD_MAX_BYTES + 1];

static inline bool due(uint32_t t) { return (int32_t)(millis() - t) >= 0; }

static void scheduleTelemetry(uint32_t from) {
  nextTelemetry = from + TELEMETRY_INTERVAL_MS + random(-TELEMETRY_JITTER_MS, TELEMETRY_JITTER_MS + 1);
}

static void publish(const char *topic, const char *payload) {
  if (mqtt.publish(topic, payload)) published++;
  else publishFailed++;
}

static void publishGroundTruth(Scenario s, const char *event, bool aborted = false) {
  char buf[128];
  snprintf(buf, sizeof(buf), "{\"device\":\"%s\",\"scenario\":\"%s\",\"event\":\"%s\"%s}", DEVICE_ID, SCENARIO_NAME[s],
           event, aborted ? ",\"aborted\":true" : "");
  publish(TOPIC_CONTROL, buf);
}

// ---------------------------------------------------------------- network
static void onMqttConnected() {
  mqttConnects++;
  Serial.printf("[mqtt] connected as iotguard-%s (connect #%lu)\n", DEVICE_ID, (unsigned long)mqttConnects);
  if (endPending) {                              // close the ground-truth interval of an interrupted scenario
    publishGroundTruth(endPendingScenario, "end", true);
    endPending = false;
  }
  scheduleTelemetry(millis());                   // no catch-up burst after an outage
  nextStatus = millis() + 1000;
}

static bool networkUp() {
  if (WiFi.status() != WL_CONNECTED) {
    if (wasOnline) { Serial.println("[wifi] connection lost"); wasOnline = false; }
    if (due(nextWifiTry)) {
      Serial.printf("[wifi] connecting to %s ...\n", WIFI_SSID);
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS);
      nextWifiTry = millis() + 10000;
    }
    return false;
  }
  if (!wasOnline) {
    wasOnline = true;
    Serial.printf("[wifi] connected, IP %s, RSSI %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    nextMqttTry = millis();
  }
  if (!mqtt.connected()) {
    if (due(nextMqttTry)) {
      if (mqtt.connect("iotguard-" DEVICE_ID, MQTT_USER, MQTT_PASS)) {
        mqttBackoff = RECONNECT_MIN_MS;
        onMqttConnected();
      } else {
        Serial.printf("[mqtt] connect failed (state %d), retry in %lu ms\n", mqtt.state(), (unsigned long)mqttBackoff);
        nextMqttTry = millis() + mqttBackoff;
        mqttBackoff = min<uint32_t>(mqttBackoff * 2, RECONNECT_MAX_MS);
      }
    }
    return false;
  }
  mqtt.loop();
  return true;
}

// ---------------------------------------------------------------- payloads (fixed length for normal traffic)
static int telemetryBody(char *buf, size_t n) {
#if USE_DHT
  bool ok = !isnan(lastTemp) && !isnan(lastHum);
  int err = ok ? 0 : 1;
#else
  bool ok = false;
  int err = 2;                                   // no sensor fitted: fixed placeholder values
#endif
  float t = ok ? constrain(lastTemp, -9.99f, 99.99f) : 0.0f;
  float h = ok ? constrain(lastHum, 0.0f, 99.9f) : 0.0f;
  int rssi = constrain(WiFi.RSSI(), -999, 999);
  int len = snprintf(buf, n, "{\"d\":\"%s\",\"seq\":\"%08lu\",\"temp\":\"%05.2f\",\"hum\":\"%04.1f\",\"rssi\":\"%+04d\","
                     "\"up\":\"%08lu\",\"err\":\"%d\"", DEVICE_ID, (unsigned long)(seqNo % 100000000UL), t, h, rssi,
                     (unsigned long)((millis() / 1000UL) % 100000000UL), err);
  seqNo++;
  return len;                                    // caller closes the object (optionally after padding)
}

static void sendTelemetry() {
  char buf[180];
  int len = telemetryBody(buf, sizeof(buf));
  snprintf(buf + len, sizeof(buf) - len, "}");
  publish(TOPIC_TELEMETRY, buf);
}

static void sendLargeTelemetry() {               // large_payload: same fields + "blob" padding to a random size
  uint32_t target = random(LARGE_PAYLOAD_MIN_BYTES, LARGE_PAYLOAD_MAX_BYTES + 1);
  int len = telemetryBody(big, sizeof(big));
  const char *open = ",\"blob\":\"";
  int fixed = len + strlen(open) + 2;            // + closing quote and brace
  int pad = max<int>(0, (int)target - fixed);
  len += snprintf(big + len, sizeof(big) - len, "%s", open);
  for (int i = 0; i < pad && len < (int)sizeof(big) - 3; i++) big[len++] = 'A';
  big[len++] = '"';
  big[len++] = '}';
  big[len] = '\0';
  publish(TOPIC_TELEMETRY, big);
}

static void sendStatus() {
  char buf[128];
  snprintf(buf, sizeof(buf), "{\"d\":\"%s\",\"up\":\"%08lu\",\"heap\":\"%06lu\",\"fw\":\"%s\"}", DEVICE_ID,
           (unsigned long)((millis() / 1000UL) % 100000000UL), (unsigned long)min<uint32_t>(ESP.getFreeHeap(), 999999UL),
           FW_VERSION);
  publish(TOPIC_STATUS, buf);
}

static void sendUnexpected() {
  static int k = 0;
  char topic[64], buf[96];
  const char *suffix = UNEXPECTED_SUFFIXES[k++ % 4];
  snprintf(topic, sizeof(topic), "iotguard/dev/%s/%s", DEVICE_ID, suffix);
  snprintf(buf, sizeof(buf), "{\"d\":\"%s\",\"op\":\"%s\",\"arg\":\"%06lu\"}", DEVICE_ID, suffix,
           (unsigned long)random(0, 1000000));
  publish(topic, buf);
}

// ---------------------------------------------------------------- scenarios
static bool startScenario(Scenario s) {
  if (active != NONE) { Serial.println("[scenario] ignored: a scenario is running"); return false; }
  if (!due(cooldownUntil)) {
    Serial.printf("[scenario] ignored: cool-down, %lu s left\n", (unsigned long)((cooldownUntil - millis()) / 1000));
    return false;
  }
  if (!mqtt.connected()) { Serial.println("[scenario] ignored: MQTT not connected"); return false; }
  publishGroundTruth(s, "start");
  active = s;
  scenarioStart = millis();
  scenarioEnd = scenarioStart + SCENARIO_MS[s];
  nextExtra = scenarioStart;
  burstLeft = 0;
  scenariosRun++;
  digitalWrite(PIN_SCENARIO_LED, HIGH);
  Serial.printf("[scenario] START %s for %lu s\n", SCENARIO_NAME[s], (unsigned long)(SCENARIO_MS[s] / 1000));
  if (s == UNEXPECTED_TOPIC) nextExtra = scenarioStart + 500;     // half a period after the start, like the simulator
  return true;
}

static void finishScenario(bool connected) {
  Scenario s = active;
  active = NONE;
  cooldownUntil = millis() + SCENARIO_COOLDOWN_MS;
  digitalWrite(PIN_SCENARIO_LED, LOW);
  if (connected) publishGroundTruth(s, "end");
  else { endPending = true; endPendingScenario = s; }
  scheduleTelemetry(millis());                   // back to the normal schedule
  Serial.printf("[scenario] END %s%s; next button press accepted in %d s\n", SCENARIO_NAME[s],
                connected ? "" : " (aborted: offline, end marker sent after reconnect)", SCENARIO_COOLDOWN_MS / 1000);
}

// returns true if the scenario replaces normal telemetry this loop
static bool runScenario() {
  if (active == NONE) return false;
  if (due(scenarioEnd)) { finishScenario(true); return false; }
  switch (active) {
    case HIGH_RATE:
      if (due(nextExtra)) {
        sendTelemetry();
        const uint32_t period = 1000 / HIGH_RATE_HZ;
        nextExtra += period + random(-(int)period / 10, (int)period / 10 + 1);
        if (due(nextExtra)) nextExtra = millis() + period;       // never exceed the rate cap by catching up
      }
      return true;
    case IRREGULAR:
      if (due(nextExtra)) {
        sendTelemetry();
        if (burstLeft == 0) burstLeft = IRREGULAR_BURST_SIZE;
        burstLeft--;
        nextExtra = millis() + (burstLeft > 0 ? IRREGULAR_BURST_GAP_MS
                                              : (uint32_t)random(IRREGULAR_PAUSE_MIN_MS, IRREGULAR_PAUSE_MAX_MS + 1));
      }
      return true;
    case LARGE_PAYLOAD:
      if (due(nextTelemetry)) {
        sendLargeTelemetry();
        scheduleTelemetry(nextTelemetry);
        if (due(nextTelemetry)) scheduleTelemetry(millis());
      }
      return true;
    case UNEXPECTED_TOPIC:
      if (due(nextExtra)) {
        sendUnexpected();
        nextExtra += 1000 / UNEXPECTED_TOPIC_HZ;
        if (due(nextExtra)) nextExtra = millis() + 1000 / UNEXPECTED_TOPIC_HZ;
      }
      return false;                              // normal telemetry continues
    default:
      return false;
  }
}

static void pollButton() {
  int r = digitalRead(PIN_BUTTON);
  if (r != lastReading) { lastReading = r; lastChange = millis(); }
  if (millis() - lastChange >= DEBOUNCE_MS && r != stableState) {
    stableState = r;
    if (stableState == LOW) {                    // pressed (active low)
      Serial.println("[button] pressed");
      if (startScenario((Scenario)nextInCycle)) nextInCycle = (nextInCycle + 1) % N_SCENARIOS;
    }
  }
}

static void pollSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c >= '1' && c <= '4') startScenario((Scenario)(c - '1'));
    else if (c == 's') {
      Serial.printf("[status] active=%s next_button=%s scenarios_run=%lu cooldown_left=%ld s\n",
                    active == NONE ? "none" : SCENARIO_NAME[active], SCENARIO_NAME[nextInCycle],
                    (unsigned long)scenariosRun, due(cooldownUntil) ? 0L : (long)((cooldownUntil - millis()) / 1000));
    }
  }
}

// ---------------------------------------------------------------- setup / loop
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.printf("\n[iotguard] %s %s on %s, button GPIO %d, scenario LED GPIO %d, DHT %s\n", DEVICE_ID, FW_VERSION,
                BOARD_NAME, PIN_BUTTON, PIN_SCENARIO_LED, USE_DHT ? "on" : "off");
  Serial.println("[iotguard] serial commands: 1=high_rate 2=large_payload 3=unexpected_topic 4=irregular_interval s=status");
  randomSeed(esp_random());
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_SCENARIO_LED, OUTPUT);
  digitalWrite(PIN_SCENARIO_LED, LOW);
#if USE_DHT
  dht.begin();
#endif
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setKeepAlive(MQTT_KEEPALIVE_S);
  mqtt.setSocketTimeout(MQTT_SOCKET_TIMEOUT_S);
  if (!mqtt.setBufferSize(MQTT_BUFFER_BYTES)) Serial.println("[mqtt] WARNING: could not allocate the MQTT buffer");
  nextDiag = millis() + DIAG_INTERVAL_MS;
}

void loop() {
#if USE_DHT
  if (due(nextDht)) {
    float t = dht.readTemperature(), h = dht.readHumidity();
    if (!isnan(t) && !isnan(h)) {
      lastTemp = t; lastHum = h;
    } else if (++dhtErrors % 5 == 1) {
      Serial.println("[dht] read failed - check wiring (DATA -> GPIO, VCC -> 3V3) and DHT_TYPE");
    }
    nextDht = millis() + DHT_READ_INTERVAL_MS;
  }
#endif
  pollButton();
  pollSerial();
  bool up = networkUp();
  if (!up && active != NONE) finishScenario(false);          // never keep a scenario running blind
  if (up) {
    bool replaced = runScenario();
    if (!replaced && due(nextTelemetry)) {
      sendTelemetry();
      scheduleTelemetry(nextTelemetry);
      if (due(nextTelemetry)) scheduleTelemetry(millis());
    }
    if (due(nextStatus)) {
      sendStatus();
      nextStatus += STATUS_INTERVAL_MS;
      if (due(nextStatus)) nextStatus = millis() + STATUS_INTERVAL_MS;
    }
  }
  if (due(nextDiag)) {
    Serial.printf("[diag] wifi=%s rssi=%d mqtt=%s(%d) sent=%lu failed=%lu scenario=%s heap=%lu\n",
                  WiFi.status() == WL_CONNECTED ? "up" : "down", WiFi.RSSI(), mqtt.connected() ? "up" : "down",
                  mqtt.state(), (unsigned long)published, (unsigned long)publishFailed,
                  active == NONE ? "none" : SCENARIO_NAME[active], (unsigned long)ESP.getFreeHeap());
    nextDiag = millis() + DIAG_INTERVAL_MS;
  }
}
