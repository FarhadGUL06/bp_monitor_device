#ifndef FORCE_H
#define FORCE_H

#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>

typedef struct data_raw_t {
    uint8_t raw_status;
    uint32_t raw_force;
    uint32_t raw_temperature;
} data_raw_t;

extern SPIClass spi_port;

// Full-scale force for sensor (FMAMSDXX015WCSC3) in Newtons
const uint8_t FORCE_RATED = 15;
// 80% of 14-bit range corresponds to rated force
const uint32_t OUTPUT_MAX = uint32_t(0.8f * 16384.0f);
// 20% of 14-bit range corresponds to zero force
const uint32_t OUTPUT_MIN = uint32_t(0.2f * 16384.0f);

data_raw_t read_force_sensor(uint8_t cs_pin);
void setup_force(uint32_t pin_sck, uint32_t pin_miso, uint32_t pin_cs1,
                 uint32_t pin_cs2, uint32_t pin_cs3);

#endif /* FORCE_H */