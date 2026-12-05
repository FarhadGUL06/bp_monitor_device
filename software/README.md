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
