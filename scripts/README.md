# Calibration, verification and dataset-filtering scripts

Run everything from this folder (`cd scripts`). Install dependencies with
`pip install -r requirements.txt`. Scripts that talk to the device read the binary
stream of the released firmware (`../firmware`, 2,000,000 baud, 200 Hz); close the
desktop GUI first so the serial port is free.

## Force calibration workflow

| Step | File | Needs device | Input | Output |
| --- | --- | --- | --- | --- |
| 1. Record static dead weights | `record_weights.py` | yes | reference masses (0–400 g) placed at the centre | `weights/<device>/<mass>g_<timestamp>.csv` |
| 2. Fit stage-1 channel weights | `compute_coeffs.ipynb` | no | `weights/dev1/` | `FACTORY_OFFSETS` (mean of the 0 g recordings) and `W1_LIN`, `W2_LIN`, `W3_LIN` |
| 3. Fit stage-2 quadratic correction | `compute_correction.ipynb` | no | `weights/dev1/` + stage-1 weights | `CORR_A`, `CORR_B`, `CORR_C` |
| 4. Copy coefficients | – | – | – | `../software/core/variables.py` (`Coeffs`, `FACTORY_OFFSETS`) |
| 5. Position test (9 points, 200 g) | `position_invariance_test.py` | yes | coefficient sets in the script | `weights/dev1_cop_performance/<model>/` |
| 6. Summarise / plot position test | `analyze_invariance_performance.py`, `plot_invariance_results.py`, `plot_multi_model_invariance.py` | no | `weights/dev1_cop_performance/` | `performance_summary.csv`, comparison figures |

`weights/dev1/` holds the recordings of the device used to collect the published
dataset; its coefficients are the ones in `../software/core/variables.py`. These
recordings were made with an earlier firmware build that streamed JSON at 100 Hz
(1,000 samples per mass); `record_weights.py` now reads the released binary firmware
(2,000 samples per mass at 200 Hz) and writes the same raw-code columns.

## Data folders

| Folder | What it contains | Recorded with | Used by |
| --- | --- | --- | --- |
| `weights/dev1/` | 24 static dead-weight recordings (0–400 g, two per mass) with the mass placed at the centre of the sensing plate. File name = reference mass. | `record_weights.py` (earlier JSON firmware, 100 Hz) | `compute_coeffs.ipynb`, `compute_correction.ipynb`: **fitting** the calibration |
| `weights/dev1_cop_performance/<model>/` | Position test: a 200 g reference mass placed at 9 positions (centre, N, NE, E, SE, S, SW, W, NW); one sub-folder per candidate calibration model, one CSV per position. | `position_invariance_test.py` | `analyze_invariance_performance.py`, `plot_*.py`: **evaluating** the fitted models off-centre |

Both folders come from the same device, the one used to collect the published
dataset. `dev1` is used only to fit the coefficients; `dev1_cop_performance` is a
separate set of recordings, made after fitting, used only to compare the models
at off-centre positions (Hybrid: 4.72 g MAE over the 9 positions).

The dataset filtering notebook and the blood-pressure analysis pipeline are in a
separate repository: https://github.com/FarhadGUL06/bp_monitor_ml.
