#ifndef PPG_H
#define PPG_H

#include <Arduino.h>
#include <Wire.h>

// MAX30102 I2C address
#define MAX30102_ADDRESS 0x57

// MAX30102 registers
#define REG_INTR_STATUS_1   0x00
#define REG_INTR_ENABLE_1   0x02
#define REG_FIFO_WR_PTR     0x04
#define REG_OVF_COUNTER     0x05
#define REG_FIFO_RD_PTR     0x06
#define REG_FIFO_DATA       0x07
#define REG_FIFO_CONFIG     0x08
#define REG_MODE_CONFIG     0x09
#define REG_SPO2_CONFIG     0x0A
#define REG_LED1_PA         0x0C
#define REG_LED2_PA         0x0D

// Function prototypes
void write_register_8bits(uint8_t reg, uint8_t value);
void read_ppg_fifo(uint8_t n_samples, uint32_t *red_buf, uint32_t *ir_buf);
void setup_ppg(uint32_t sample_rate_hz);

#endif // PPG_H