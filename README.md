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

## From parts to measurements

| Step | What to do | Where it is described |
| --- | --- | --- |
| 1. Order | PCBs (Gerber ZIPs), components (BOMs), CNC plates (STEP), stifts and screws | `hardware/README.md`; article, bill of materials |
| 2. Build | Stencil and reflow, hand soldering, plate cleaning, tape pads, wiring, final assembly | article, build instructions (phases 1-6) |
| 3. First power-up | Check the supply rails and the sensor readings before mounting the floating sub-assembly | article, first power-up checks and JP1 wiring tables |
| 4. Flash | `cd firmware && pio run -t upload` (PlatformIO; platform version pinned) | `firmware/README.md` |
| 5. Calibrate | Record dead weights, fit the coefficients, copy `coefficients.json` to `software/core/` | `scripts/README.md`, steps 1-4 |
| 6. Verify | 200 g at nine positions with the new coefficients; compare with the reference device (4.72 g MAE) | `scripts/README.md`, steps 5-6 |
| 7. Measure | `cd software && pip install -r requirements.txt`, register participants, then `python main.py -d` (ramp-down) or `python main.py -i` (ramp-up) | `software/README.md` |

The published dataset was recorded with the firmware and software at tag
`v1.0.0-collection`; later versions keep the same packet format and files.

## Related resources

- Companion article: Gul & Tudose, *Sensors* 26(17):5563, 2026, https://doi.org/10.3390/s26175563
- Participant dataset: https://doi.org/10.5281/zenodo.21490890
- Dataset filtering and blood-pressure analysis pipeline: https://github.com/FarhadGUL06/bp_monitor_ml

## Licence

Hardware CERN-OHL-P-2.0; firmware, software and scripts MIT; documentation,
calibration recordings and the sample recording CC-BY-4.0. See [`LICENSE.md`](LICENSE.md).
