# Firmware - Center-of-Pressure Guided Finger-Press BP Estimator

This folder contains the embedded firmware for the research prototype, implemented as a standard **PlatformIO** project using the Arduino framework for the ESP32-C6 microcontroller.

## Hardware Platform
* **Tested Board:** Validated on the [ESP32-C6 Sparrow](https://github.com/FarhadGUL06/esp32-c6-sparrow) open-source development board.
* **Compatibility:** Compatible with any standard commercial ESP32-C6 board (such as the `ESP32-C6-DevKitC-1`) with hardware SPI, I2C, and native USB-CDC support.

## Pinout Configuration

| Signal Name | ESP32-C6 GPIO | Target Device | Description |
| :--- | :---: | :--- | :--- |
| **`PIN_SCK`** | **GPIO 6** | Base PCB (Honeywell FMA 1, 2, 3) | SPI Clock |
| **`PIN_MISO`** | **GPIO 2** | Base PCB (Honeywell FMA 1, 2, 3) | SPI Master In / Slave Out |
| **`PIN_CS1`** | **GPIO 0** | Base PCB (Sensor 1) | SPI Chip Select 1 |
| **`PIN_CS2`** | **GPIO 1** | Base PCB (Sensor 2) | SPI Chip Select 2 |
| **`PIN_CS3`** | **GPIO 5** | Base PCB (Sensor 3) | SPI Chip Select 3 |
| **`PIN_SDA`** | **GPIO 21** | Aux PCB (MAX30102) | I2C Data line |
| **`PIN_SCL`** | **GPIO 22** | Aux PCB (MAX30102) | I2C Clock line |
| **`PIN_INT`** | **GPIO 8** | Aux PCB (MAX30102) | Data ready interrupt |

## Build & Flash (PlatformIO)

Connect the ESP32-C6 via USB and run:
```bash
pio run -t upload
```
The firmware streams one 41-byte binary packet every 5 ms (**200 Hz**, paced by a hardware timer) at **2,000,000 baud** over native USB CDC. In each period the three force sensors are read sequentially over SPI, one sample is read from the MAX30102 FIFO over I2C, and the packet is time-stamped with `micros()`. The packet layout is `FullDataPacket` in `src/main.h` (start marker `0xAA 0xBB`).

I2C is clocked at 1 MHz (`Wire.setClock` in `src/main.cpp`), above the 400 kHz maximum in the MAX30102 datasheet; this is the configuration used for all published recordings. Use 400 kHz if you see I2C errors on your build.
