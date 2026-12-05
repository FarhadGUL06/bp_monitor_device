# Calibration, verification and dataset-filtering scripts

Run everything from this folder (`cd scripts`). Install dependencies with
`pip install -r requirements.txt`. Scripts that talk to the device read the binary
stream of the released firmware (`../firmware`, 2,000,000 baud, 200 Hz); close the
desktop GUI first so the serial port is free.

## Force calibration workflow

Every device is calibrated under its own name (`mydevice` below); nothing is edited by hand.

| Step | Command / file | Needs device | Output |
| --- | --- | --- | --- |
| 1. Record static dead weights (0–400 g, centre) | `python record_weights.py --device mydevice` | yes | `weights/mydevice/<mass>g_<timestamp>.csv` |
| 2. Fit stage 1 (Linear Ridge + zero-load offsets) | `compute_coeffs.ipynb`, set `DEVICE = 'mydevice'` in the configuration cell, run all | no | `weights/mydevice/coefficients.json` (`FACTORY_OFFSETS`, `W1_LIN`, `W2_LIN`, `W3_LIN`) |
| 3. Fit stage 2 (quadratic correction) | `compute_correction.ipynb`, same `DEVICE`, run all | no | adds `CORR_A`, `CORR_B`, `CORR_C` to the same file |
| 4. Use the coefficients | copy `weights/mydevice/coefficients.json` to `../software/core/coefficients.json` (or set `BP_COEFFS_FILE` to its path) | – | the software prints `[CALIBRATION] Using …` at start-up |
| 5. Position test (9 points, 200 g) | `python position_invariance_test.py --device mydevice` | yes | `weights/mydevice_cop_performance/Hybrid/` |
| 6. Summarise / plot the position test | `python analyze_invariance_performance.py --device mydevice`, `plot_invariance_results.py --device mydevice --models Hybrid`, `plot_multi_model_invariance.py --device mydevice` | no | `performance_summary.csv`, figures |

Without `software/core/coefficients.json` the software uses its built-in coefficients of
the data-collection device `dev1`, which are identical to `weights/dev1/coefficients.json`.
All scripts default to `--device dev1` except `record_weights.py` (default `new_device`, so
new recordings never mix with the published ones), and with the defaults they reproduce
the published coefficients and position-test results.

`weights/dev1/` holds the recordings of the device used to collect the published
dataset; its coefficients are in `weights/dev1/coefficients.json` and built into
`../software/core/variables.py`. These
recordings were made with an earlier firmware build that streamed JSON at 100 Hz
(1,000 samples per mass); `record_weights.py` now reads the released binary firmware
(2,000 samples per mass at 200 Hz) and writes the same raw-code columns.

## Data folders

| Folder | What it contains | Recorded with | Used by |
| --- | --- | --- | --- |
| `weights/dev1/` | 24 static dead-weight recordings (0–400 g, two per mass) with the mass placed at the centre of the sensing plate. File name = reference mass. | `record_weights.py` (earlier JSON firmware, 100 Hz) | `compute_coeffs.ipynb`, `compute_correction.ipynb`: **fitting** the calibration |
| `weights/dev1_cop_performance/<model>/` | Position test: a 200 g reference mass placed at 9 positions (centre, N, NE, E, SE, S, SW, W, NW); one sub-folder per candidate calibration model, one CSV per position. | `position_invariance_test.py` | `analyze_invariance_performance.py`, `plot_*.py`: **evaluating** the fitted models off-centre |
| `weights/check_2026/` | Drift check of the same device after about seven months of storage (December 2026): 0, 100, 200 and 300 g at the centre, one placement each. Compared with `weights/dev1/` in the article's long-term drift table. | `record_weights.py --device check_2026` (released binary firmware, 200 Hz) | the long-term drift table of the article |
| `weights/bus_new/` | Bus-clock check (December 2026): the same masses recorded with the released firmware (I2C 400 kHz, SPI 500 kHz), plus a second 0 g and 200 g placement. Compared with `weights/check_2026/` (dataset firmware, I2C 1 MHz, SPI 1 MHz). | `record_weights.py --device bus_new` (released binary firmware, 200 Hz) | the bus-clock limitation of the article |

All four folders come from the same device, the one used to collect the published
dataset. `dev1` is used only to fit the coefficients; `dev1_cop_performance` is a
separate set of recordings, made after fitting, used only to compare the models
at off-centre positions (Hybrid: 4.72 g MAE over the 9 positions).

The dataset filtering notebook and the blood-pressure analysis pipeline are in a
separate repository: https://github.com/FarhadGUL06/bp_monitor_ml.
