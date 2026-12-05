# Data Acquisition & Visual Guidance Software

Python desktop application for real-time multi-modal physiological data collection, Center-of-Pressure (CoP) visual guidance, and finger-press oscillometry.

The graphical interface is built with **Tkinter** (Python standard library) and embedded Matplotlib plots. Tkinter is included in the python.org installers for Windows and macOS; on Linux install the `python3-tk` package.

## Setup & Installation

1. Install Python 3.10+ and dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. **Connect Hardware First:**
   * Plug the device into the computer via USB **before launching the application**. The app detects the virtual serial COM port running at 2,000,000 baud.

## Operating Modes

Launch the application in either Ramp-Up or Ramp-Down mode:

* **Ramp-Up (Inflationary Mode):**
  ```bash
  python main.py -i
  ```
* **Ramp-Down (Deflationary Mode):**
  ```bash
  python main.py -d
  ```

## Participants and recordings

1. **Register each participant once:** `python register_user.py` asks for the name, email
   and metadata and assigns a pseudonymous ID (`U001`, `U002`, ...). Names and emails are
   written only to `data_200hz/01_participant_key.csv`; keep that file confidential and
   never share it (it is git-ignored). `python show_users.py` lists the registered IDs.
2. **Serial port:** the application connects automatically to the first serial port whose
   description contains "ESP32" or "USB"; unplug other USB-serial devices if it picks the
   wrong one.
3. **Each recording:** select the participant and the activity, press
   *START MEASUREMENT*, and let the participant follow the pace corridor. When the cuff
   reading is available, type SYS, DIA and HR and press *SAVE REFERENCE*. Without this
   step the recording has no reference file.
4. **Files:** `data_200hz/measurements/device_signals_<mode>/<ID>_<date>_<time>_<activity>_<mode>_<entry>_sig.csv`
   (one row per packet) and the matching `reference_labels_<mode>/..._ref.csv` (cuff
   reading, session tare codes, contact area). Columns are described in
   `sample_data/README.md`, which also contains one example recording.

## Force calibration coefficients

The built-in coefficients in `core/variables.py` belong to the device used to collect the
published dataset. A newly built device must be calibrated with the workflow in
`../scripts/README.md`; copy the resulting `coefficients.json` to `core/coefficients.json`
(or set the environment variable `BP_COEFFS_FILE` to its path). At start-up the
application prints which coefficients it uses (`[CALIBRATION] Using ...`). Startup taring
only removes the zero offset; it does not replace this calibration.

## Startup & Automatic Taring

* **Mandatory 10-Second Taring:** Every time the application starts, a **10-second automatic baseline calibration / taring session** runs.
* **Important:** **Do not touch or apply any force to the device** during these initial 10 seconds. The software measures sensor zero-offsets and ambient tare values.

## Visual Feedback & Biofeedback Guidance

* **Center-of-Pressure (CoP) Bullseye:**  
  A 2D target widget shows a normalised (dimensionless) centering index computed from the 3 force sensors (see `core/PhysicsEngine.py`). The finger counts as centred while both |x| and |y| are below 0.15; keep the tracking dot inside the green target.
* **Pressure Pacing Corridor:**  
  A visual target ramp guides the user to increase or decrease finger force at a controlled rate of **3 mmHg/s**. Maintain the live pressure curve within the shaded corridor for an artifact-free oscillometric envelope.
