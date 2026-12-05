# variables.py

# ==========================================
#   CONFIGURATION
# ==========================================
SERIAL_BAUD = 2000000
DATA_FOLDER = "data_200hz"
FREQUENCY = 200.0
TEST_DURATION = 60.0

ACTIVITIES = ["Testing", "Resting_Sitting", "Post_workout"]


STRUCT_FORMAT = '<2sI III fff BBB II'

# --- PROTOCOL SETTINGS (DEFLATING METHOD) ---
OCCLUSION_PRESSURE = 200.0  # mmHg
START_RECORDING_P = 180.0   # mmHg
END_RECORDING_P   = 40.0    # mmHg

# --- INFLATING CONSTANTS ---
INFLATING_START_P = 30.0   # Trigger recording when user touches (30 mmHg)
INFLATING_MAX_P = 180.0    # Auto-stop if they push past this
TARGET_INFLATING_RATE = 3.0  # mmHg/second (How fast they should push)

TARGET_DEFLATION_RATE = 3.0 # mmHg per second (Ideal speed)
GUIDE_TOLERANCE = 10.0      # Width of the corridor (+/- 10 mmHg)

# --- PHYSICS CONSTANTS ---
MMHG_CONVERSION = 0.735559

# VARIABLES FOR COMPUTING BP
# Nominal finger-sensor contact area (cm^2) used to express the calibrated normal force
# as a nominal contact pressure: P[mmHg] = mass[g] / FINGER_AREA_CM2 * MMHG_CONVERSION.
# It is a fixed assumption, not a measured area. 1.10 cm^2 was used for every recording
# in the published dataset (stored as "used_finger_area" in each reference label) and
# for the guidance ramp shown to participants. It can be changed in the GUI settings.
FINGER_AREA_CM2 = 1.1 
RATIO_SYS = 0.55
RATIO_DIA = 0.72

# Force calibration of the device used for data collection (scripts/weights/dev1):
#   stage 1 - Linear Ridge on factory-offset-subtracted codes (scripts/compute_coeffs.ipynb)
#   stage 2 - quadratic correction CORR_A/B/C          (scripts/compute_correction.ipynb)
# A newly built device must be re-calibrated; startup taring only removes the zero offset.
class Coeffs:
    W1_LIN = 0.1370887994
    W2_LIN = 0.1382372818
    W3_LIN = 0.1377575702
    # Quadratic terms not used
    W1_SQ = 0.0
    W2_SQ = 0.0
    W3_SQ = 0.0
    # Cubic terms not used
    W1_CB = 0.0
    W2_CB = 0.0
    W3_CB = 0.0
    # Interaction terms not used
    W12_INT = 0.0
    W13_INT = 0.0
    W23_INT = 0.0
    BIAS    = 0.0000000000
    # Accuracy correction terms
    CORR_A = 0.0000183484
    CORR_B = 1.0026942718
    CORR_C = -1.3031081802

# Zero-load channel codes of the calibrated device, recorded during the dead-weight calibration
FACTORY_OFFSETS = [3683.4, 4381.1, 4078.1]

# Coefficients of another device: copy scripts/weights/<device>/coefficients.json (written by the
# two calibration notebooks) to software/core/coefficients.json, or point BP_COEFFS_FILE to it.
# Without such a file the built-in values above (data-collection device dev1) are used.
import json as _json
import os as _os
_coeff_file = _os.environ.get("BP_COEFFS_FILE") or _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                                                 "coefficients.json")
if _os.path.exists(_coeff_file):
    with open(_coeff_file) as _f:
        _cal = _json.load(_f)
    _missing = [k for k in ("W1_LIN", "W2_LIN", "W3_LIN", "CORR_A", "CORR_B", "CORR_C", "FACTORY_OFFSETS")
                if k not in _cal]
    if _missing:
        raise ValueError(f"{_coeff_file} lacks {_missing}: run compute_coeffs.ipynb, then compute_correction.ipynb")
    for _k in ("W1_LIN", "W2_LIN", "W3_LIN", "CORR_A", "CORR_B", "CORR_C"):
        setattr(Coeffs, _k, float(_cal[_k]))
    FACTORY_OFFSETS = [float(v) for v in _cal["FACTORY_OFFSETS"]]
    COEFFS_SOURCE = f"{_coeff_file} (device {_cal.get('device', '?')})"
else:
    COEFFS_SOURCE = "built-in coefficients of the data-collection device (dev1)"
print(f"[CALIBRATION] Using {COEFFS_SOURCE}")


