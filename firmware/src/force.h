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

// Bus clocks, within the datasheet limits. The published dataset (tag v1.0.0-collection)
// was recorded with I2C at 1 MHz and the default SPI clock (1 MHz); a bench check with
// 0-300 g showed the same packet rate, timing and force response with these values.
const uint32_t SPI_CLOCK_HZ = 500000;   // FMA series: max 800 kHz
const uint32_t I2C_CLOCK_HZ = 400000;   // MAX30102: max 400 kHz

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