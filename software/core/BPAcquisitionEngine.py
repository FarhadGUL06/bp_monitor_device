# BPAcquisitionEngine.py
import os
import numpy as np
import csv
from scipy.signal import find_peaks, butter, filtfilt, medfilt
from scipy.optimize import curve_fit
from scipy.special import erf

import core.variables as variables

def gaussian_func(x, amp, mean, stddev):
    """The shape of the Oscillometric Envelope"""
    return amp * np.exp(-((x - mean) ** 2) / (2 * stddev ** 2))

def skewed_gaussian(x, amp, center, width, alpha):
    """
    Fits an asymmetric bell curve.
    alpha: Controls the skew. 
           0 = Normal Gaussian
           >0 = Skewed Right (Tail points to high pressure)
           <0 = Skewed Left (Tail points to low pressure)
    """
    t = (x - center) / width
    # PDF: The standard bell curve part
    pdf = (1 / np.sqrt(2 * np.pi)) * np.exp(-0.5 * t**2)
    # CDF: The skew adjustment
    cdf = 0.5 * (1 + erf(alpha * t / np.sqrt(2)))
    
    return 2 * (amp / width) * pdf * cdf

class BPAcquisitionEngine:
    def __init__(self, mode="deflating"):
        self.mode = mode
        self.reset()
        self.RATIO_SYS = variables.RATIO_SYS
        self.RATIO_DIA = variables.RATIO_DIA

        self.csv_file = None
        self.csv_writer = None
        self.is_saving = False
        self.current_entry_id = ""

    def reset(self):
        self.buffer_time = []
        self.buffer_pressure = []
        self.buffer_ppg = []
        self.recording = False
        self.armed = False      
        self.triggered = False
        self.inflating_started = False

    def update_ratios(self, sys_ratio, dia_ratio):
        """Allows the GUI to update algorithm parameters on the fly."""
        self.RATIO_SYS = sys_ratio
        self.RATIO_DIA = dia_ratio
        
    def add_sample(self, timestamp, pressure_mmhg, ppg_value, is_centered, dev_x, dev_y, raw_data=None):
        # Determine if the internal state machine has started recording buffers
        is_recording_now = (self.mode == "deflating" and self.triggered) or \
                          (self.mode == "inflating" and self.inflating_started)

        # 1. ALWAYS SAVE TO CSV (IF SAVING IS ENABLED)
        # This now happens immediately when you click 'Start', even at 0 mmHg.
        if self.is_saving and raw_data is not None:
            offset_limit = int(2 * variables.FREQUENCY) + 50
            analysis_active = 0
            p_deviation = 0.0

            # Calculate Pacing Deviation and Analysis Active ONLY if recording has triggered
            if is_recording_now and len(self.buffer_pressure) > 0:
                # 1. Calculate elapsed time since the trigger occurred
                elapsed = timestamp - self.start_time
                
                # 2. Reference the VERY FIRST pressure captured at the trigger point
                start_p = self.buffer_pressure[0]
                
                # 3. Calculate target pressure based on mode
                if self.mode == "deflating":
                    target_p = start_p - (variables.TARGET_DEFLATION_RATE * elapsed)
                else:
                    target_p = start_p + (variables.TARGET_INFLATING_RATE * elapsed)

                p_deviation = pressure_mmhg - target_p
                
                # 4. Set Analysis Flag (2s + 50 sample offset + pressure range check)
                if len(self.buffer_pressure) > offset_limit:
                    if variables.END_RECORDING_P <= pressure_mmhg <= variables.OCCLUSION_PRESSURE:
                        analysis_active = 1

            try:
                # Format temperatures to 2 decimals
                t1 = f"{raw_data.get('p1_temp', 0):.2f}"
                t2 = f"{raw_data.get('p2_temp', 0):.2f}"
                t3 = f"{raw_data.get('p3_temp', 0):.2f}" 

                self.csv_writer.writerow([
                    self.current_entry_id, f"{timestamp:.6f}",
                    raw_data.get('p1_raw',0), raw_data.get('p2_raw',0), raw_data.get('p3_raw',0),
                    t1, t2, t3,
                    raw_data.get('ir',0), raw_data.get('red',0),
                    f"{pressure_mmhg:.2f}", 
                    1 if is_centered else 0,
                    f"{dev_x:.4f}", f"{dev_y:.4f}",
                    f"{p_deviation:.2f}",
                    analysis_active
                ])
            except: pass

        # 2. INTERNAL STATE MACHINE (Logic for filling buffers)
        # This part remains gated by the pressure thresholds (200mmHg -> 180mmHg)
        if (self.recording or self.armed) and pressure_mmhg < 2.0:
             return "ERROR_FINGER_REMOVED"

        if self.mode == "deflating":
            if not self.recording: return "IDLE"
            if not self.armed:
                if pressure_mmhg > variables.OCCLUSION_PRESSURE:
                    self.armed = True
                    return "ARMED_HOLD"
                return "WAITING_FOR_PRESSURE"
            if self.armed and not self.triggered:
                if pressure_mmhg < variables.START_RECORDING_P:
                    self.triggered = True
                    self.start_time = timestamp
                    return "RECORDING"
                return "ARMED_HOLD" 
            if self.triggered:
                self.buffer_time.append(timestamp)
                self.buffer_pressure.append(pressure_mmhg)
                self.buffer_ppg.append(ppg_value)
                if pressure_mmhg < variables.END_RECORDING_P:
                    return "STOP"
                return "RECORDING"

        elif self.mode == "inflating":
            if not self.recording: return "IDLE"
            if not self.inflating_started:
                if pressure_mmhg > variables.INFLATING_START_P:
                    self.inflating_started = True
                    self.triggered = True 
                    self.start_time = timestamp
                    return "RECORDING"
                return "WAITING_FOR_PRESSURE"
            if self.inflating_started:
                self.buffer_time.append(timestamp)
                self.buffer_pressure.append(pressure_mmhg)
                self.buffer_ppg.append(ppg_value)
                if pressure_mmhg > variables.INFLATING_MAX_P:
                    return "STOP"
                return "RECORDING"

        return "IDLE"
    
    def start_saving(self, filepath, entry_id):
        """
        Opens a CSV file and writes the header.
        entry_id: The UUID for this specific session.
        """
        try:
            self.csv_file = open(filepath, 'w', newline='')
            self.csv_writer = csv.writer(self.csv_file)
            self.current_entry_id = entry_id
            
            # Write Header
            header = [
                "entry_id", "timestamp", 
                "p1_raw", "p2_raw", "p3_raw", 
                "p1_temp", "p2_temp", "p3_temp", 
                "ir", "red", 
                "computed_pressure", "is_centered", "center_deviation_ox", "center_deviation_oy",
                "pressure_deviation_target",
                "analysis_started"
            ]
            self.csv_writer.writerow(header)
            
            self.is_saving = True
            print(f"[DATA] Saving started: {filepath}")
            
        except Exception as e:
            print(f"[ERROR] Could not start saving: {e}")

    def stop_saving(self, discard=False):
        """
        Closes the CSV file.
        If discard=True, deletes the file (used for errors/short recordings).
        """
        if self.csv_file:
            fname = self.csv_file.name # Get filename before closing
            self.csv_file.close()
            self.csv_file = None
            self.is_saving = False
            
            if discard:
                try:
                    os.remove(fname)
                    print(f"[DATA] Recording Discarded (Deleted): {fname}")
                except Exception as e:
                    print(f"[ERROR] Could not delete file: {e}")
            else:
                print("[DATA] Saving stopped. File saved.")
    
    def compute_bp(self):
        # 1. Validation & Setup
        if len(self.buffer_pressure) < 50:
            return {"error": "Recording too short"}
        IGNORE_SAMPLES = int(2 * variables.FREQUENCY) + 50
        
        t = np.array(self.buffer_time)[IGNORE_SAMPLES:]
        p = np.array(self.buffer_pressure)[IGNORE_SAMPLES:]
        ppg = np.array(self.buffer_ppg)[IGNORE_SAMPLES:]

        fs = variables.FREQUENCY
        nyq = 0.5 * fs

        # 2. Signal Processing (AC/DC Separation)
        try:
            # A. DC Component (Baseline) -> Lowpass 0.5Hz
            #    Represents sensor contact pressure / tissue thickness
            b_low, a_low = butter(2, 0.5/nyq, btype='low')
            ppg_dc = filtfilt(b_low, a_low, ppg)

            # B. AC Component (Pulsatile) -> Bandpass 0.5Hz - 5.0Hz
            #    Represents blood volume change
            b_band, a_band = butter(2, [0.5/nyq, 5.0/nyq], btype='band')
            ppg_ac = filtfilt(b_band, a_band, ppg)
        except:
            return {"error": "Signal filtering failed"}

        # 3. Dynamic Peak Detection
        #    Calculate noise floor (std dev) to set dynamic prominence
        #    (Fixes issue where cold fingers/low perfusion were ignored)
        signal_std = np.std(ppg_ac)
        peaks, _ = find_peaks(ppg_ac, distance=fs/3.0, prominence=signal_std * 0.15)
        
        if len(peaks) < 5:
            return {"error": "Too few heartbeats detected"}

        # 4. Feature Extraction (Normalized Amplitude)
        osc_amp = []
        osc_p = []

        print("\n" + "="*40)
        print(f"{'BEAT':<6} | {'MEAN P':<10} | {'AC':<8} | {'DC':<8} | {'NORM AMP'}")
        print("-" * 55)

        for i in range(len(peaks)-1):
            start = peaks[i]
            end = peaks[i+1]
            
            # Segment Analysis
            seg_ac = ppg_ac[start:end]
            seg_dc = ppg_dc[start:end]
            seg_p  = p[start:end]

            # Calculate Mean Pressure for this beat
            mean_p = np.mean(seg_p)

            # [NEW] Monotonic Check: Stop if pressure rises significantly (End of recording noise)
            if len(osc_p) > 0:
                prev_p = osc_p[-1]
                if self.mode == "deflating":
                    # DEFLATING: Pressure should DROP. 
                    # Stop if it rises significantly (e.g. user squeezed again or finished)
                    if mean_p > prev_p + 5.0:
                        print(f"[FILTER] Deflating ended: Pressure rose ({prev_p:.1f} -> {mean_p:.1f})")
                        continue # Skip this beat but keep going in case there are more valid beats after
                        
                elif self.mode == "inflating":
                    # INFLATING: Pressure should RISE.
                    # Stop if it drops significantly (e.g. user let go)
                    if mean_p < prev_p - 5.0:
                        print(f"[FILTER] Inflating ended: Pressure dropped ({prev_p:.1f} -> {mean_p:.1f})")
                        continue # Skip this beat but keep going in case there are more valid beats after

            # [FILTER] Ignore beats outside reasonable BP range (e.g. <50 or >200)
            # This prevents fitting noise at the extreme start/end of recording
            if mean_p < 40 or mean_p > 200:
                continue

            # Calculate Amplitudes
            ac_val = np.ptp(seg_ac)      # Peak-to-Peak
            dc_val = np.mean(seg_dc)     # Average Baseline
            
            if abs(dc_val) < 1.0: dc_val = 1.0 # Protect division by zero

            # [CRITICAL] Normalize: (AC / DC) * ScalingFactor
            # This removes artifacts caused by pressing harder (better contact)
            norm_amp = (ac_val / dc_val) * 1000 
            
            osc_amp.append(norm_amp)
            osc_p.append(mean_p)
            
            # Debug Print
            print(f"{i:<6} | {mean_p:<10.1f} | {ac_val:<8.1f} | {dc_val:<8.1f} | {norm_amp:.2f}")

        print("="*55 + "\n")

        # Convert lists to arrays
        osc_amp = np.array(osc_amp)
        osc_p = np.array(osc_p)

        if len(osc_amp) < 5:
            return {"error": "Not enough valid beats after filtering"}
        
        raw_median = np.median(osc_amp)
        print(f"[FILTER] Raw Median: {raw_median:.2f}")
        
        # Aggressively crush first 4 beats if they are artifacts
        for k in range(min(4, len(osc_amp))):
            if osc_amp[k] > 2.0 * raw_median:
                print(f"[FILTER] CRUSHING START SPIKE at index {k}: {osc_amp[k]:.2f} -> {raw_median:.2f}")
                osc_amp[k] = raw_median

        if len(osc_amp) > 5:
            tail_mean = np.mean(osc_amp[-3:])
            if tail_mean > 2.0 * raw_median:
                print("[FILTER] CRUSHING END SPIKE")
                osc_amp[-3:] = raw_median

        if len(osc_amp) > 7:
            osc_amp_clean = medfilt(osc_amp, kernel_size=5)
        else:
            osc_amp_clean = medfilt(osc_amp, kernel_size=3)

        # 6. Curve Fitting (Skewed Gaussian)
        try:
            # Initial Guesses
            max_idx = np.argmax(osc_amp_clean)
            guess_amp = osc_amp_clean[max_idx]
            guess_mean = osc_p[max_idx]
            
            # Parameters: [Amp, Center, Width, Skew(Alpha)]
            p0 = [guess_amp, guess_mean, 15.0, 0.0]
            
            # Bounds: 
            # Mean: 40-180 mmHg
            # Width: 5-60 
            # Skew: -10 to +10 (Typical physiological range)
            # Real oscillometric curves aren't 120mmHg wide.
            bounds = ([0, 40, 5, -5], [np.inf, 200, 25, 5])
            
            coeffs, _ = curve_fit(skewed_gaussian, osc_p, osc_amp_clean, p0=p0, bounds=bounds, maxfev=10000)
            fit_amp, fit_center, fit_width, fit_alpha = coeffs

            print(f"[DEBUG] Fit Params -> Center: {fit_center:.1f}, Width: {fit_width:.1f}, Skew: {fit_alpha:.2f}")

            # Generate Smooth Curve
            x_range = np.linspace(min(osc_p), max(osc_p), 200)
            y_smooth = skewed_gaussian(x_range, *coeffs)

            # Find MAP (Peak of the Skewed Curve)
            # Note: In skewed distributions, 'center' param != peak location
            map_idx = np.argmax(y_smooth)
            map_val = x_range[map_idx]
            max_amp_val = y_smooth[map_idx]

        except Exception as e:
            print(f"[WARN] Skewed Fit Failed ({e}). Falling back to raw peak.")
            # Fallback: Simple Max
            idx = np.argmax(osc_amp_clean)
            map_val = osc_p[idx]
            max_amp_val = osc_amp_clean[idx]
            x_range = osc_p
            y_smooth = osc_amp_clean

        # 7. Calculate SBP / DBP (Ratio Method)
        #    Using the fitted curve intersections
        target_sp = self.RATIO_SYS * max_amp_val
        target_dp = self.RATIO_DIA * max_amp_val

        # Create interpolated lookup
        # Split curve at MAP
        left_mask = x_range < map_val   # Diastolic side (Lower P)
        right_mask = x_range >= map_val # Systolic side (Higher P)
        
        x_left, y_left = x_range[left_mask], y_smooth[left_mask]
        x_right, y_right = x_range[right_mask], y_smooth[right_mask]

        # Find DBP (Intersection on Left)
        if len(y_left) > 0:
            idx_dp = (np.abs(y_left - target_dp)).argmin()
            dp_val = x_left[idx_dp]
        else:
            dp_val = map_val - 20 # Fallback

        # Find SBP (Intersection on Right)
        if len(y_right) > 0:
            idx_sp = (np.abs(y_right - target_sp)).argmin()
            sp_val = x_right[idx_sp]
        else:
            sp_val = map_val + 20 # Fallback

        print(f"[RESULT] SBP: {sp_val:.1f} | MAP: {map_val:.1f} | DBP: {dp_val:.1f}")

        return {
            "SP": sp_val, 
            "DP": dp_val, 
            "MAP": map_val,
            "x_plot": x_range, 
            "y_plot": y_smooth,
            "raw_x": osc_p, 
            "raw_y": osc_amp_clean, # Return the cleaned/filtered data
            "sp_amp": target_sp, 
            "dp_amp": target_dp
        }
    

    