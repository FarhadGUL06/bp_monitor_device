# HeartRateEngine.py
import numpy as np
from collections import deque
from scipy.signal import find_peaks, butter, filtfilt
from core.variables import FREQUENCY

class HeartRateEngine:
    def __init__(self):
        self.buffer_len = int(FREQUENCY * 5)  # Store last 10 seconds of data at 200Hz
        
        # Buffers for storing raw data
        self.ir_buffer = deque(maxlen=self.buffer_len)
        self.red_buffer = deque(maxlen=self.buffer_len)
        self.time_buffer = deque(maxlen=self.buffer_len)
        
        # State variables
        self.last_hr = 0
        self.last_spo2 = 0

    def update_data(self, ir_val, red_val, timestamp):
        """
        Call this ONCE per loop to save the raw sensor data.
        """
        self.ir_buffer.append(ir_val)
        self.red_buffer.append(red_val)
        self.time_buffer.append(timestamp)

    def compute_heart_rate(self):
        """
        Calculates HR based on the current data in self.ir_buffer.
        No arguments needed (uses class state).
        """
        # Need enough data
        if len(self.ir_buffer) < 200:
            return self.last_hr

        # 1. Get Data from Class State
        ir_raw = np.array(self.ir_buffer)
        t = np.array(self.time_buffer)
        
        # 2. Dynamic Sampling Rate
        if len(t) > 1: fs = 1.0 / np.mean(np.diff(t))
        else: fs = FREQUENCY
            
        # 3. Bandpass Filter (IR Signal)
        nyq = 0.5 * fs
        b, a = butter(2, [0.5/nyq, 4.0/nyq], btype='band')
        try:
            ir_ac = filtfilt(b, a, ir_raw)
        except:
            return self.last_hr

        # 4. Peak Detection
        signal_range = np.ptp(ir_ac)
        if signal_range < 50: return 0  # Flatline/Noise check
        
        peaks, _ = find_peaks(ir_ac, distance=fs/4.0, height=np.max(ir_ac)*0.4)
        
        # 5. Calculate BPM
        if len(peaks) > 2:
            peak_times = t[peaks]
            rr_intervals = np.diff(peak_times)
            avg_rr = np.mean(rr_intervals)
            if avg_rr > 0:
                bpm = 60.0 / avg_rr
                if 40 < bpm < 220:
                    # Smooth update
                    if self.last_hr == 0: self.last_hr = int(bpm)
                    else: self.last_hr = int((self.last_hr * 0.8) + (bpm * 0.2))
        
        return self.last_hr
    
    def compute_spo2(self):
        """
        Calculates SpO2 using Custom Calibration (110 - 12R) for Sensor Hardware
        that reads R=1.0 at baseline. Includes Correlation Check.
        """
        if len(self.ir_buffer) < 200: return self.last_spo2
        
        ir_raw = np.array(self.ir_buffer)
        red_raw = np.array(self.red_buffer)
        t = np.array(self.time_buffer)
        
        if len(t) > 1: fs = 1.0 / np.mean(np.diff(t))
        else: fs = FREQUENCY

        ir_dc = np.mean(ir_raw)
        red_dc = np.mean(red_raw)
        
        nyq = 0.5 * fs
        b, a = butter(2, [0.5/nyq, 4.0/nyq], btype='band')
        
        try:
            ir_ac_sig = filtfilt(b, a, ir_raw)
            red_ac_sig = filtfilt(b, a, red_raw)
        except: return self.last_spo2

        # --- CORRELATION CHECK ---
        corr = np.corrcoef(ir_ac_sig, red_ac_sig)[0, 1]
        if corr < 0.8: return self.last_spo2 # Reject noise

        # --- ROBUST AMPLITUDE ---
        ir_ac_amp = np.percentile(ir_ac_sig, 95) - np.percentile(ir_ac_sig, 5)
        red_ac_amp = np.percentile(red_ac_sig, 95) - np.percentile(red_ac_sig, 5)

        if ir_dc > 0 and red_dc > 0 and ir_ac_amp > 0:
            R = (red_ac_amp / red_dc) / (ir_ac_amp / ir_dc)
            
            # --- CUSTOM CALIBRATION (R=1.0 -> 98%) ---
            current_spo2 = 110 - (12 * R)
            current_spo2 = max(0, min(100, current_spo2))
            #print(f"[SpO2] R={R:.3f} -> SpO2={current_spo2:.1f}%")
            if 80 <= current_spo2 <= 100:
                if self.last_spo2 == 0: self.last_spo2 = int(current_spo2)
                else: self.last_spo2 = int((self.last_spo2 * 0.90) + (current_spo2 * 0.10))
                
        return self.last_spo2