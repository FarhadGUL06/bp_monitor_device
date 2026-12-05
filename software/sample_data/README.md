# Sample recording and data dictionary

One ramp-down recording (participant U001) from the published dataset
(https://doi.org/10.5281/zenodo.21490890, CC BY 4.0), in the format written by this
software. Every recording consists of two files sharing the same name stem:

* `device_signals_<protocol>/<stem>_sig.csv` – one row per firmware packet (200 Hz)
* `reference_labels_<protocol>/<stem>_ref.csv` – one row with the reference cuff reading

File name stem: `<participant>_<date>_<time>_<activity>_<protocol>_<entry_id>`.

## `_sig.csv` (one row per packet)

| Column | Unit | Description |
| --- | --- | --- |
| `entry_id` | – | Recording identifier (same in both files) |
| `timestamp` | s | Microcontroller clock (`micros()` / 1e6) when the packet was assembled; 1 ms resolution in this sample and in the published dataset, 1 µs in files saved by the released software |
| `p1_raw`, `p2_raw`, `p3_raw` | code (14-bit) | Raw force sensor outputs (sensors U5, U3, U4 = chip selects CS1, CS2, CS3) |
| `p1_temp`, `p2_temp`, `p3_temp` | °C | Temperatures reported by the force sensors |
| `ir`, `red` | ADC count | MAX30102 infrared (880 nm) and red (660 nm) samples |
| `computed_pressure` | mmHg | Nominal contact pressure: calibrated mass / contact area (1.10 cm²) × 0.7356; not arterial pressure |
| `is_centered` | 0/1 | 1 if the centering index was inside the target window (\|x\| < 0.15 and \|y\| < 0.15). In the published recordings it is also 1 for samples without finger contact, where the index is set to 0 (rows with `center_deviation_ox` = `center_deviation_oy` = 0, about 3 % of samples, at the start and end of a recording); use those two columns to exclude them. The released software records 0 without contact. |
| `center_deviation_ox`, `center_deviation_oy` | – | Normalized centering index x, y (dimensionless, see `core/PhysicsEngine.py`) |
| `pressure_deviation_target` | mmHg | `computed_pressure` minus the pacing-corridor target at that time |
| `analysis_started` | 0/1 | 1 during the active part of the press used for analysis (inside the protocol pressure range) |

## `_ref.csv` (one row per recording)

| Column | Unit | Description |
| --- | --- | --- |
| `user_id` | – | Pseudonymous participant code |
| `entry_id` | – | Recording identifier |
| `activity_type` | – | Posture/condition label (`Resting_Sitting`) |
| `cuff_bp_sys`, `cuff_bp_dia`, `cuff_hr` | mmHg, mmHg, bpm | Reference upper-arm cuff reading entered by the operator |
| `finger_bp_sys`, `finger_bp_dia` | mmHg | Live estimate shown by the acquisition software (fixed amplitude ratios); not used in any reported result |
| `used_ratio_sys`, `used_ratio_dia` | – | Amplitude ratios used by that live estimate |
| `used_finger_area` | cm² | Contact area used for `computed_pressure` |
| `p1_zero`, `p2_zero`, `p3_zero` | code | Zero-load codes from the 10 s startup taring of this software session |
| `measure_file_name` | – | Name of the matching `_sig.csv` file |
| `timestamp` | ISO 8601 | Host date and time when the reference was saved |
