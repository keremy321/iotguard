// node02 configuration: identity, timing, bounded scenario parameters, board-dependent GPIOs.
// Scenario parameters are identical to configs/testbed.toml [scenarios.*]; the hard caps are those of
// [limits] and are enforced at compile time (static_assert in node02_button.ino).
#pragma once

#define DEVICE_ID "node02"
#define FW_VERSION "hw-1.0"

// ---- DHT sensor on node02 (single-ESP32 setup: node02 is also the environmental sensor).
//      0 = no sensor: telemetry carries fixed placeholder values, err "2". Set DHT_TYPE to DHT11 if needed.
#define USE_DHT 1
#include <DHT.h>
#define DHT_TYPE DHT22
#define DHT_READ_INTERVAL_MS 2000

// ---- normal timing (identical to the simulator and node01)
#define TELEMETRY_INTERVAL_MS 1000
#define TELEMETRY_JITTER_MS 100
#define STATUS_INTERVAL_MS 30000
#define DIAG_INTERVAL_MS 10000

// ---- hard safety limits (configs/testbed.toml [limits])
#define LIMIT_MAX_RATE_HZ 50
#define LIMIT_MAX_PAYLOAD_BYTES 4096
#define LIMIT_MAX_SCENARIO_MS 60000

// ---- scenarios (configs/testbed.toml [scenarios.*])
#define HIGH_RATE_DURATION_MS 20000
#define HIGH_RATE_HZ 20
#define LARGE_PAYLOAD_DURATION_MS 20000
#define LARGE_PAYLOAD_MIN_BYTES 1500
#define LARGE_PAYLOAD_MAX_BYTES 3000
#define UNEXPECTED_TOPIC_DURATION_MS 20000
#define UNEXPECTED_TOPIC_HZ 1
#define IRREGULAR_DURATION_MS 30000
#define IRREGULAR_BURST_SIZE 5
#define IRREGULAR_BURST_GAP_MS 50
#define IRREGULAR_PAUSE_MIN_MS 4000
#define IRREGULAR_PAUSE_MAX_MS 7000
#define SCENARIO_COOLDOWN_MS 30000        // normal-only time after a scenario before the button is accepted again

// ---- button
#define DEBOUNCE_MS 50

// ---- MQTT
#define MQTT_KEEPALIVE_S 30
#define MQTT_SOCKET_TIMEOUT_S 2
#define MQTT_BUFFER_BYTES 3328            // >= LARGE_PAYLOAD_MAX_BYTES + topic + MQTT header
#define RECONNECT_MIN_MS 1000
#define RECONNECT_MAX_MS 5000

// ---- GPIOs per board family (docs/hardware_plan.md §3)
#if defined(CONFIG_IDF_TARGET_ESP32S3)
  #define BOARD_NAME "ESP32-S3"
  #ifndef PIN_BUTTON
    #define PIN_BUTTON 15
  #endif
  #ifndef PIN_SCENARIO_LED
    #define PIN_SCENARIO_LED 16             // external LED + 220R (the on-board RGB LED is addressable)
  #endif
#elif defined(CONFIG_IDF_TARGET_ESP32C3)
  #define BOARD_NAME "ESP32-C3"
  #ifndef PIN_BUTTON
    #define PIN_BUTTON 5
  #endif
  #ifndef PIN_SCENARIO_LED
    #define PIN_SCENARIO_LED 6
  #endif
#elif defined(CONFIG_IDF_TARGET_ESP32)
  #define BOARD_NAME "ESP32"
  #ifndef PIN_BUTTON
    #define PIN_BUTTON 27
  #endif
  #ifndef PIN_SCENARIO_LED
    #define PIN_SCENARIO_LED 2              // on-board LED of most DevKits (or GPIO 23 + resistor)
  #endif
#else
  #error "Unsupported board: select an ESP32, ESP32-S3 or ESP32-C3 board"
#endif
#ifndef PIN_DHT
  #define PIN_DHT 4
#endif
