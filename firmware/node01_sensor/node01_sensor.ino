// IoTGuard node01 - environmental sensor (DHT22/DHT11) publishing fixed-length MQTT telemetry.
//
// Topics: iotguard/dev/node01/telemetry (every 1.0 s +/- 0.1 s), iotguard/dev/node01/status (every 30 s).
// Non-blocking: millis() schedules only; Wi-Fi/MQTT reconnect with back-off 1 s -> 5 s.
// Credentials: secrets.h in this folder (copy of firmware/secrets.h.example, git-ignored).

#include <WiFi.h>
#include <PubSubClient.h>
#include "config.h"
#if __has_include("secrets.h")
  #include "secrets.h"
#else
  #error "secrets.h missing: copy firmware/secrets.h.example to firmware/node01_sensor/secrets.h and fill it in"
#endif

static const char *TOPIC_TELEMETRY = "iotguard/dev/" DEVICE_ID "/telemetry";
static const char *TOPIC_STATUS = "iotguard/dev/" DEVICE_ID "/status";

WiFiClient net;
PubSubClient mqtt(net);
DHT dht(PIN_DHT, DHT_TYPE);

static uint32_t nextWifiTry = 0, nextMqttTry = 0, mqttBackoff = RECONNECT_MIN_MS;
static uint32_t nextTelemetry = 0, nextStatus = 0, nextDht = 0, nextDiag = 0;
static uint32_t seqNo = 0, published = 0, publishFailed = 0, mqttConnects = 0, dhtErrors = 0;
static float lastTemp = NAN, lastHum = NAN;
static bool wasOnline = false;

static inline bool due(uint32_t t) { return (int32_t)(millis() - t) >= 0; }   // wrap-safe

static void scheduleTelemetry(uint32_t from) {
  nextTelemetry = from + TELEMETRY_INTERVAL_MS + random(-TELEMETRY_JITTER_MS, TELEMETRY_JITTER_MS + 1);
}

// ---------------------------------------------------------------- network (non-blocking state machine)
static void onMqttConnected() {
  mqttConnects++;
  Serial.printf("[mqtt] connected as iotguard-%s (connect #%lu)\n", DEVICE_ID, (unsigned long)mqttConnects);
  // restart schedules from now: no catch-up burst after an outage (it would look like an anomaly)
  scheduleTelemetry(millis());
  nextStatus = millis() + 1000;
}

static bool networkUp() {
  if (WiFi.status() != WL_CONNECTED) {
    if (wasOnline) { Serial.println("[wifi] connection lost"); wasOnline = false; }
    if (due(nextWifiTry)) {
      Serial.printf("[wifi] connecting to %s ...\n", WIFI_SSID);
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS);
      nextWifiTry = millis() + 10000;          // WiFi.begin is asynchronous; retry every 10 s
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

// ---------------------------------------------------------------- payloads (fixed length)
static void publish(const char *topic, const char *payload) {
  if (mqtt.publish(topic, payload)) published++;
  else publishFailed++;
}

static void sendTelemetry() {
  bool ok = !isnan(lastTemp) && !isnan(lastHum);
  float t = ok ? constrain(lastTemp, -9.99f, 99.99f) : 0.0f;   // keeps "%05.2f" at 5 characters
  float h = ok ? constrain(lastHum, 0.0f, 99.9f) : 0.0f;       // keeps "%04.1f" at 4 characters
  int rssi = constrain(WiFi.RSSI(), -999, 999);
  char buf[160];
  snprintf(buf, sizeof(buf),
           "{\"d\":\"%s\",\"seq\":\"%08lu\",\"temp\":\"%05.2f\",\"hum\":\"%04.1f\",\"rssi\":\"%+04d\",\"up\":\"%08lu\",\"err\":\"%d\"}",
           DEVICE_ID, (unsigned long)(seqNo % 100000000UL), t, h, rssi, (unsigned long)((millis() / 1000UL) % 100000000UL),
           ok ? 0 : 1);
  seqNo++;
  publish(TOPIC_TELEMETRY, buf);
}

static void sendStatus() {
  char buf[128];
  snprintf(buf, sizeof(buf), "{\"d\":\"%s\",\"up\":\"%08lu\",\"heap\":\"%06lu\",\"fw\":\"%s\"}", DEVICE_ID,
           (unsigned long)((millis() / 1000UL) % 100000000UL), (unsigned long)min<uint32_t>(ESP.getFreeHeap(), 999999UL),
           FW_VERSION);
  publish(TOPIC_STATUS, buf);
}

// ---------------------------------------------------------------- setup / loop
void setup() {
  Serial.begin(115200);
  delay(200);                                    // setup only: let the USB serial attach
  Serial.printf("\n[iotguard] %s %s on %s, DHT on GPIO %d\n", DEVICE_ID, FW_VERSION, BOARD_NAME, PIN_DHT);
  randomSeed(esp_random());
  dht.begin();
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setKeepAlive(MQTT_KEEPALIVE_S);
  mqtt.setSocketTimeout(MQTT_SOCKET_TIMEOUT_S);
  nextDht = millis();
  nextDiag = millis() + DIAG_INTERVAL_MS;
}

void loop() {
  if (due(nextDht)) {                            // sensor is read even while offline (cached value)
    float t = dht.readTemperature(), h = dht.readHumidity();
    if (isnan(t) || isnan(h)) {
      dhtErrors++;
      if (dhtErrors % 5 == 1) Serial.println("[dht] read failed - check wiring (DATA -> GPIO, VCC -> 3V3)");
    } else {
      lastTemp = t;
      lastHum = h;
    }
    nextDht = millis() + DHT_READ_INTERVAL_MS;
  }
  if (networkUp()) {
    if (due(nextTelemetry)) {
      sendTelemetry();
      scheduleTelemetry(nextTelemetry);
      if (due(nextTelemetry)) scheduleTelemetry(millis());   // fell behind (e.g. long Wi-Fi stall): no burst
    }
    if (due(nextStatus)) {
      sendStatus();
      nextStatus += STATUS_INTERVAL_MS;
      if (due(nextStatus)) nextStatus = millis() + STATUS_INTERVAL_MS;
    }
  }
  if (due(nextDiag)) {
    Serial.printf("[diag] wifi=%s rssi=%d mqtt=%s(%d) sent=%lu failed=%lu temp=%.2f hum=%.1f dht_err=%lu heap=%lu\n",
                  WiFi.status() == WL_CONNECTED ? "up" : "down", WiFi.RSSI(), mqtt.connected() ? "up" : "down",
                  mqtt.state(), (unsigned long)published, (unsigned long)publishFailed, lastTemp, lastHum,
                  (unsigned long)dhtErrors, (unsigned long)ESP.getFreeHeap());
    nextDiag = millis() + DIAG_INTERVAL_MS;
  }
}
