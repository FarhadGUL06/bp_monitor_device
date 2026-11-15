#include "ppg.h"

/*
 * Write an 8-bit value to a MAX30102 register
 * @param reg Register address
 * @param value 8-bit value to write
 */
void write_register_8bits(uint8_t reg, uint8_t value)
{
    Wire.beginTransmission(MAX30102_ADDRESS);
    Wire.write(reg);
    Wire.write(value);
    Wire.endTransmission();
}

/*
 * Read multiple samples from MAX30102 FIFO
 * @param n_samples Number of samples to read
 * @param red_buf Buffer to store red LED readings
 * @param ir_buf Buffer to store IR LED readings
 */
void read_ppg_fifo(uint8_t n_samples, uint32_t *red_buf, uint32_t *ir_buf)
{
    uint8_t bytesToRead = n_samples * 6;
    Wire.beginTransmission(MAX30102_ADDRESS);
    Wire.write(REG_FIFO_DATA);
    Wire.endTransmission(false);
    Wire.requestFrom(MAX30102_ADDRESS, bytesToRead);

    for (uint8_t i = 0; i < n_samples; i++)
    {
        uint32_t red_raw = ((uint32_t)Wire.read() << 16) |
                           ((uint32_t)Wire.read() << 8) | Wire.read();
        uint32_t ir_raw = ((uint32_t)Wire.read() << 16) |
                          ((uint32_t)Wire.read() << 8) | Wire.read();
        red_buf[i] = red_raw & 0x3FFFF;
        ir_buf[i] = ir_raw & 0x3FFFF;
    }
}

/*
 * Initialize MAX30102 with given sample rate
 * @param sample_rate_hz Desired sample rate in Hz
 */
void setup_ppg(uint32_t sample_rate_hz)
{
    // Reset
    write_register_8bits(REG_MODE_CONFIG, 0x40);
    delay(100);

    // SPO2 mode (RED + IR)
    write_register_8bits(REG_MODE_CONFIG, 0x03);

    // Build SPO2 configuration byte
    uint8_t spo2cfg = 0;
    uint8_t sample_rate_bits = 0;

    switch (sample_rate_hz)
    {
    case 50:
        sample_rate_bits = 0b000;
        break;
    case 100:
        sample_rate_bits = 0b001;
        break;
    case 200:
        sample_rate_bits = 0b010;
        break;
    case 400:
        sample_rate_bits = 0b011;
        break;
    case 500:
        sample_rate_bits = 0b101;
        break;
    case 800:
        sample_rate_bits = 0b100;
        break;
    case 1000:
        sample_rate_bits = 0b101;
        break;
    case 1600:
        sample_rate_bits = 0b110;
        break;
    case 3200:
        sample_rate_bits = 0b111;
        break;
    default:
        // fallback to 100Hz
        sample_rate_bits = 0b001;
        break;
    }
    // ADC range = 4096 nA
    spo2cfg |= (0b010 << 5);
    // Sample rate bits
    spo2cfg |= (sample_rate_bits << 2);
    // Pulse width = 411 µs
    spo2cfg |= (0b11);

    write_register_8bits(REG_SPO2_CONFIG, spo2cfg);

    // LED currents
    write_register_8bits(REG_LED1_PA, 0x3C);
    write_register_8bits(REG_LED2_PA, 0x3C);

    // FIFO config
    write_register_8bits(REG_FIFO_CONFIG, 0x00); // - for no averaging, just the latest sample in FIFO

    // Reset FIFO pointers
    write_register_8bits(REG_FIFO_WR_PTR, 0x00);
    write_register_8bits(REG_OVF_COUNTER, 0x00);
    write_register_8bits(REG_FIFO_RD_PTR, 0x00);

    // 5. Reset FIFO pointers (Clears stale data)
    write_register_8bits(REG_FIFO_WR_PTR, 0x00);
    write_register_8bits(REG_OVF_COUNTER, 0x00);
    write_register_8bits(REG_FIFO_RD_PTR, 0x00);
}
