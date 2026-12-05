#ifndef SRC_MAIN_H_
#define SRC_MAIN_H_

#include <Arduino.h>
#include <Wire.h>
#include "esp_wifi.h"

#define PIN_MISO 2
#define PIN_SCK 6
#define PIN_CS1 0
#define PIN_CS2 1
#define PIN_CS3 5
#define PIN_INT 8
#define PIN_SCL 22
#define PIN_SDA 21

#define ENABLE_TIMESTAMP true
#define ENABLE_P1_RAW true
#define ENABLE_P1_CAL true
#define ENABLE_P2_RAW true
#define ENABLE_P2_CAL true
#define ENABLE_P3_RAW true
#define ENABLE_P3_CAL true
#define ENABLE_P1_TEMP true
#define ENABLE_P2_TEMP true
#define ENABLE_P3_TEMP true
#define ENABLE_P1_STATUS true
#define ENABLE_P2_STATUS true
#define ENABLE_P3_STATUS true
#define ENABLE_IR true
#define ENABLE_RED true


const uint32_t SAMPLE_RATE_HZ = 200;

// Compute frequency_us based on sample rate
const unsigned long frequency_us = 1000000UL / SAMPLE_RATE_HZ;
unsigned long lastMicros = 0;

// Timer variables
esp_timer_handle_t periodic_timer;
portMUX_TYPE timer_mux = portMUX_INITIALIZER_UNLOCKED;
volatile bool flag_sample = false;

// This struct is exactly 41 bytes (packed): 2 marker + 4 timestamp + 3x4 force + 3x4 temperature
// + 3x1 status + 2x4 optical
struct __attribute__((packed)) FullDataPacket {
    uint8_t  start_marker[2] = {0xAA, 0xBB}; 
    uint32_t timestamp_us;   // 4 bytes
    uint32_t p1_raw;         // 4 bytes
    uint32_t p2_raw;         // 4 bytes
    uint32_t p3_raw;         // 4 bytes
    float    p1_temp;        // 4 bytes
    float    p2_temp;        // 4 bytes
    float    p3_temp;        // 4 bytes
    uint8_t  p1_status;      // 1 byte
    uint8_t  p2_status;      // 1 byte
    uint8_t  p3_status;      // 1 byte
    uint32_t ir;             // 4 bytes
    uint32_t red;            // 4 bytes
};

#endif /* SRC_MAIN_H_ */