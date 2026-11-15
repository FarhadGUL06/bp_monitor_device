# Center-of-Pressure guided finger-press sensor (HardwareX release)

Open-source research prototype for finger-press oscillometry: three Honeywell FMA
force sensors (15 N, SPI) in a triangular layout around a MAX30102 dual-wavelength
PPG sensor (I2C), read by an ESP32-C6 at 200 Hz, with a desktop application that
shows a normalised centre-of-pressure index and a pressing-rate guide.

This is a pre-clinical research instrument, not a medical device.

## Repository layout

| Folder | Content |
| --- | --- |
| `hardware/base_pcb`, `hardware/aux_pcb` | Fusion 360 projects (`.f3z`), EAGLE schematics/layouts (`.sch`, `.brd`), BOMs, JLCPCB design rules, schematic PDFs; `manufacturing/` with Gerber, drill and pick-and-place files |
| `hardware/README.md` | What each design file is and how to order the boards and plates |
| `hardware/3d_models` | STEP/STL/3MF models of the boards, CNC aluminium plates and full assembly (with stifts and fasteners) |
| `firmware/` | PlatformIO project for the ESP32-C6 (see `firmware/README.md`) |
| `software/` | Tkinter acquisition and guidance application (see `software/README.md`) |
| `scripts/` | Force calibration recorder, calibration fitting and 9-position test, with the calibration recordings (see `scripts/README.md`) |

## Quick start

1. Fabricate and assemble the boards and plates (`hardware/`).
2. Flash the firmware: `cd firmware && pio run -t upload`.
3. Calibrate the force sensors and copy the coefficients into
   `software/core/variables.py` (`scripts/README.md`).
4. Run the application: `cd software && pip install -r requirements.txt`, then
   `python main.py -i` (ramp-up) or `python main.py -d` (ramp-down).

## Related resources

- Companion article: Gul & Tudose, *Sensors* 26(17):5563, 2026, https://doi.org/10.3390/s26175563
- Participant dataset: https://doi.org/10.5281/zenodo.21490890
- Dataset filtering and blood-pressure analysis pipeline: https://github.com/FarhadGUL06/bp_monitor_ml

## Licence

Hardware CERN-OHL-P-2.0; firmware, software and scripts MIT; documentation,
calibration recordings and the sample recording CC-BY-4.0. See [`LICENSE.md`](LICENSE.md).
