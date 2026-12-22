// node01 configuration: identity, timing, board-dependent GPIOs (docs/hardware_plan.md §3).
#pragma once

#define DEVICE_ID "node01"
#define FW_VERSION "hw-1.0"

// ---- sensor
#include <DHT.h>
#define DHT_TYPE DHT22                    // DHT11 also works (change here)
#define DHT_READ_INTERVAL_MS 2000         // DHT22 needs >= 2 s between reads

// ---- timing (identical to the simulator: configs/testbed.toml [simulator])
#define TELEMETRY_INTERVAL_MS 1000
#define TELEMETRY_JITTER_MS 100           // uniform +/- jitter
#define STATUS_INTERVAL_MS 30000
#define DIAG_INTERVAL_MS 10000            // serial status line

// ---- MQTT
#define MQTT_KEEPALIVE_S 30
#define MQTT_SOCKET_TIMEOUT_S 2
#define RECONNECT_MIN_MS 1000
#define RECONNECT_MAX_MS 5000

// ---- GPIOs per board family (override by defining before this block)
#if defined(CONFIG_IDF_TARGET_ESP32S3)
  #define BOARD_NAME "ESP32-S3"
  #ifndef PIN_DHT
    #define PIN_DHT 4
  #endif
#elif defined(CONFIG_IDF_TARGET_ESP32C3)
  #define BOARD_NAME "ESP32-C3"
  #ifndef PIN_DHT
    #define PIN_DHT 4
  #endif
#elif defined(CONFIG_IDF_TARGET_ESP32)
  #define BOARD_NAME "ESP32"
  #ifndef PIN_DHT
    #define PIN_DHT 4
  #endif
#else
  #error "Unsupported board: select an ESP32, ESP32-S3 or ESP32-C3 board"
#endif
