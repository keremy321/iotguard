// node03 configuration: identity, alarm-view timing, board-dependent LED GPIOs (docs/hardware_plan.md §3).
#pragma once

#define DEVICE_ID "node03"
#define FW_VERSION "hw-1.0"

#define ALARM_TOPIC "iotguard/alarm/state"
#define STALE_AFTER_MS 6000               // = configs/testbed.toml [alarm] stale_after_s
#define STALE_BLINK_MS 250                // yellow blinking at 2 Hz while stale
#define SELFTEST_MS 1000                  // all LEDs on at power-up
#define DIAG_INTERVAL_MS 10000

#define MQTT_KEEPALIVE_S 30
#define MQTT_SOCKET_TIMEOUT_S 2
#define MQTT_BUFFER_BYTES 512             // alarm state JSON is ~150-250 bytes
#define RECONNECT_MIN_MS 1000
#define RECONNECT_MAX_MS 5000

// LEDs are active HIGH (GPIO -> 220R -> LED anode, cathode -> GND)
#if defined(CONFIG_IDF_TARGET_ESP32S3)
  #define BOARD_NAME "ESP32-S3"
  #ifndef PIN_GREEN
    #define PIN_GREEN 5
  #endif
  #ifndef PIN_YELLOW
    #define PIN_YELLOW 6
  #endif
  #ifndef PIN_RED
    #define PIN_RED 7
  #endif
#elif defined(CONFIG_IDF_TARGET_ESP32C3)
  #define BOARD_NAME "ESP32-C3"
  #ifndef PIN_GREEN
    #define PIN_GREEN 7
  #endif
  #ifndef PIN_YELLOW
    #define PIN_YELLOW 10
  #endif
  #ifndef PIN_RED
    #define PIN_RED 3
  #endif
#elif defined(CONFIG_IDF_TARGET_ESP32)
  #define BOARD_NAME "ESP32"
  #ifndef PIN_GREEN
    #define PIN_GREEN 25
  #endif
  #ifndef PIN_YELLOW
    #define PIN_YELLOW 26
  #endif
  #ifndef PIN_RED
    #define PIN_RED 33
  #endif
#else
  #error "Unsupported board: select an ESP32, ESP32-S3 or ESP32-C3 board"
#endif
