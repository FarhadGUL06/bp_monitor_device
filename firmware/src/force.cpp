#include "force.h"

SPIClass spi_port(FSPI);

/*
    Read raw data from force sensor via SPI
    @param cs_pin Chip select pin for the sensor
    @return data_raw_t struct containing raw status, force, and temperature
*/
data_raw_t read_force_sensor(uint8_t cs_pin) {
    spi_port.beginTransaction(SPISettings(SPI_CLOCK_HZ, MSBFIRST, SPI_MODE0));
    digitalWrite(cs_pin, LOW);

    uint8_t buf[4] = {0};
    for (int i = 0; i < 4; i++) {
        buf[i] = spi_port.transfer(0x00);
    }

    digitalWrite(cs_pin, HIGH);
    spi_port.endTransaction();

    data_raw_t sensor_data;

    sensor_data.raw_status = buf[0] & 0b11000000;
    sensor_data.raw_status >>= 6;

    // First 6 bits of buf[0] and all of buf[1], 14-bit value
    sensor_data.raw_force = buf[0] & 0b00111111;
    sensor_data.raw_force <<= 8;
    sensor_data.raw_force |= buf[1];

    // First 3 bits of buf[2] and all of buf[3], 11-bit value
    sensor_data.raw_temperature = buf[2];
    sensor_data.raw_temperature <<= 8;
    sensor_data.raw_temperature |= buf[3];
    sensor_data.raw_temperature >>= 5;

    return sensor_data;
}

/*
    Setup SPI and chip select pins for force sensors
    @param pin_sck SCK pin number
    @param pin_miso MISO pin number
    @param pin_cs1 Chip select pin for sensor 1
    @param pin_cs2 Chip select pin for sensor 2
    @param pin_cs3 Chip select pin for sensor 3
*/
void setup_force(uint32_t pin_sck, uint32_t pin_miso, uint32_t pin_cs1,
                 uint32_t pin_cs2, uint32_t pin_cs3) {
    spi_port.begin(pin_sck, pin_miso, -1, pin_cs1);
    pinMode(pin_cs1, OUTPUT);
    pinMode(pin_cs2, OUTPUT);
    pinMode(pin_cs3, OUTPUT);
    digitalWrite(pin_cs1, HIGH);
    digitalWrite(pin_cs2, HIGH);
    digitalWrite(pin_cs3, HIGH);
}
