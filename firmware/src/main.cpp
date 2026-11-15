#include "main.h"

#include "esp_timer.h"
#include "force.h"
#include "ppg.h"

/*
 * Convert raw force sensor code to force in Newtons
 * @param code_raw Raw force code from sensor
 * @return Force in Newtons
 */
float raw_to_force(uint32_t code_raw)
{
    float force_applied = ((float)(code_raw - OUTPUT_MIN)) /
                          (float)((OUTPUT_MAX - OUTPUT_MIN)) *
                          (float)(FORCE_RATED);
    return force_applied;
}

/*
 * Convert raw temperature code to temperature in Celsius
 * @param code_raw Raw temperature code from sensor
 * @return Temperature in Celsius
 */
float raw_to_temperature(uint32_t code_raw)
{
    float temperature = ((float)code_raw * 200.0 / 2047.0) - 50.0;
    return temperature;
}

void IRAM_ATTR onTimer(void *arg) { flag_sample = true; }

void setup()
{
    Serial.begin(2000000);
    Wire.begin(PIN_SDA, PIN_SCL);
    // I2C runs at 1 MHz, above the MAX30102 datasheet maximum of 400 kHz. This is the
    // configuration used for all published recordings: reads were reliable on the tested
    // hardware and the 200 Hz timer-paced packet rate is unaffected. Builders seeing I2C
    // errors can use 400000; one FIFO sample (6 bytes) still fits in the 5 ms period.
    Wire.setClock(1000000);
    delay(2000);

    setup_force(PIN_SCK, PIN_MISO, PIN_CS1, PIN_CS2, PIN_CS3);
    setup_ppg(SAMPLE_RATE_HZ);

    const esp_timer_create_args_t periodic_timer_args = {
        .callback = &onTimer, .arg = NULL, .name = "sample_timer"};

    esp_timer_create(&periodic_timer_args, &periodic_timer);
    esp_timer_start_periodic(periodic_timer, frequency_us);
    esp_wifi_stop();
}

void loop()
{
    if (flag_sample)
    {
        portENTER_CRITICAL(&timer_mux);
        flag_sample = false;
        portEXIT_CRITICAL(&timer_mux);

        data_raw_t s1 = read_force_sensor(PIN_CS1);
        data_raw_t s2 = read_force_sensor(PIN_CS2);
        data_raw_t s3 = read_force_sensor(PIN_CS3);

        uint32_t red_buf[1], ir_buf[1];
        if (ENABLE_IR || ENABLE_RED)
        {
            read_ppg_fifo(1, red_buf, ir_buf);
        }

        FullDataPacket packet;
        packet.timestamp_us = micros();

        packet.p1_raw = s1.raw_force;
        packet.p2_raw = s2.raw_force;
        packet.p3_raw = s3.raw_force;

        packet.p1_temp = raw_to_temperature(s1.raw_temperature);
        packet.p2_temp = raw_to_temperature(s2.raw_temperature);
        packet.p3_temp = raw_to_temperature(s3.raw_temperature);

        packet.p1_status = (uint8_t)s1.raw_status;
        packet.p2_status = (uint8_t)s2.raw_status;
        packet.p3_status = (uint8_t)s3.raw_status;

        packet.ir = ir_buf[0];
        packet.red = red_buf[0];

        Serial.write((uint8_t *)&packet, sizeof(packet));
    }
}
