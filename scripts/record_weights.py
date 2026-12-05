"""
record_weights.py - static dead-weight recorder for force-sensor calibration.

Reads the binary packets streamed by the released firmware (firmware/, 2,000,000 baud,
200 Hz) and saves one CSV per placed reference mass as <mass>g_<timestamp>.csv.
These files are the input of compute_coeffs.ipynb and compute_correction.ipynb.

Packet layout (little endian, 41 bytes, see firmware/src/main.h FullDataPacket and
software/core/variables.py STRUCT_FORMAT):
    0xAA 0xBB | timestamp_us u32 | p1_raw p2_raw p3_raw u32 | p1_temp p2_temp p3_temp f32
    | p1_status p2_status p3_status u8 | ir red u32

Note: the published calibration recordings in weights/dev1 were acquired with an earlier
firmware build that streamed newline-delimited JSON at 115,200 baud and 100 Hz (1,000
samples per mass). The raw channel values (p1_raw..p3_raw) used for fitting are the same
14-bit sensor codes in both formats; this reader targets the released firmware.
"""
import serial
import serial.tools.list_ports
import sys
import csv
import os
import struct
import threading
import time
from datetime import datetime
import tkinter as tk
import math

# =========================
# Configuration
# =========================

import argparse
_ap = argparse.ArgumentParser(description="Record static dead-weight calibration data (200 Hz, 10 s per mass).")
_ap.add_argument("--device", default="new_device",
                 help="output folder under ./weights/ (default: new_device). dev1 holds the published "
                      "recordings of the data-collection device; use a new name for a new device.")
_ap.add_argument("--port", default=None, help="serial port (default: auto-detect)")
ARGS = _ap.parse_args()
CURRENT_DIR = ARGS.device
RECORDS_DIR = f"./weights/{CURRENT_DIR}/"
WEIGHTS = [0, 50, 100, 120, 150, 200, 220, 250, 300, 320, 350, 400]  # include 0 as default
SERIAL_BAUD = 2000000  # must match Serial.begin() in firmware/src/main.cpp

# Binary packet emitted by the firmware (identical to software/core/variables.py)
PACKET_FORMAT = '<2sI III fff BBB II'
PACKET_SIZE = struct.calcsize(PACKET_FORMAT)  # 41 bytes
START_MARKER = b"\xaa\xbb"
PACKET_FIELDS = ["timestamp_us", "p1_raw", "p2_raw", "p3_raw",
                 "p1_temp", "p2_temp", "p3_temp",
                 "p1_status", "p2_status", "p3_status", "ir", "red"]

# Duration settings
SAMPLE_RATE = 200  # Hz, fixed by SAMPLE_RATE_HZ in firmware/src/main.h
DURATION_SEC = 10  # Seconds
TARGET_SAMPLES = SAMPLE_RATE * DURATION_SEC  # 2000 samples

os.makedirs(RECORDS_DIR, exist_ok=True)

# =========================
# Global variables
# =========================
recording = False
data_list = []
stop_program = False
current_weight = 0
start_timestamp = None

# Shared data for GUI
latest_data = {"p1_raw": 0, "p2_raw": 0, "p3_raw": 0}

# =========================
# Serial functions
# =========================
def find_esp32_port():
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        desc = p.description.lower()
        if "esp32" in desc or "usb" in desc or "uart" in desc:
            print(f"[INFO] Found possible ESP32 on {p.device} ({p.description})")
            return p.device
    if ports:
        print(f"[WARN] No ESP32 detected, using first port: {ports[0].device}")
        return ports[0].device
    print("[ERROR] No serial ports found.")
    sys.exit(1)

def connect_serial(port=None, baud=SERIAL_BAUD):
    if port is None:
        port = find_esp32_port()
    print(f"[INFO] Connecting to {port} at {baud} baud...")
    try:
        ser = serial.Serial(port, baud, timeout=0.001)
        print("[INFO] Connected successfully.")
        return ser
    except Exception as e:
        print(f"[ERROR] Could not open serial port: {e}")
        sys.exit(1)

def packet_is_plausible(d):
    """The packet has no checksum, so reject frames that start on a false 0xAA 0xBB."""
    raw_ok = all(0 <= d[k] < 16384 for k in ("p1_raw", "p2_raw", "p3_raw"))      # 14-bit FMA codes
    temp_ok = all(-50.0 <= d[k] <= 150.0 for k in ("p1_temp", "p2_temp", "p3_temp"))
    status_ok = all(d[k] <= 3 for k in ("p1_status", "p2_status", "p3_status"))  # 2-bit FMA status (force.cpp)
    return raw_ok and temp_ok and status_ok

def read_serial_thread(ser):
    """Re-synchronises on the 0xAA 0xBB marker and decodes fixed-size binary packets."""
    global recording, data_list, stop_program, latest_data
    buffer = bytearray()
    while not stop_program:
        try:
            chunk = ser.read(ser.in_waiting or 1)
            if not chunk:
                time.sleep(0.0005)
                continue
            buffer.extend(chunk)
            while len(buffer) >= PACKET_SIZE:
                idx = buffer.find(START_MARKER)
                if idx < 0:
                    del buffer[:-1]  # keep a possible split marker byte
                    break
                if idx > 0:
                    del buffer[:idx]  # drop bytes before the marker
                    continue
                values = struct.unpack(PACKET_FORMAT, bytes(buffer[:PACKET_SIZE]))[1:]
                data = dict(zip(PACKET_FIELDS, values))
                if not packet_is_plausible(data):
                    del buffer[:1]  # false marker inside payload: resynchronise
                    continue
                del buffer[:PACKET_SIZE]
                data["p1_temp"] = round(data["p1_temp"], 2)
                data["p2_temp"] = round(data["p2_temp"], 2)
                data["p3_temp"] = round(data["p3_temp"], 2)
                latest_data = data  # shared with the GUI
                if recording:
                    data_list.append(data)
        except Exception:
            time.sleep(0.001)

# =========================
# CSV saving
# =========================
def save_csv(final_data, weight, timestamp):
    if not final_data:
        print("\n[WARN] No data to save.")
        return
    
    filename = os.path.join(RECORDS_DIR, f"{weight}g_{timestamp}.csv")
    keys = final_data[0].keys()
    
    try:
        with open(filename, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(final_data)
        print(f"\n[SUCCESS] Saved {len(final_data)} records to {filename}")
    except Exception as e:
        print(f"\n[ERROR] Failed to save CSV: {e}")

# =========================
# Menu functions
# =========================
def select_weight():
    global current_weight
    print("\n--- Select Weight ---")
    for i, w in enumerate(WEIGHTS):
        print(f"{i+1}) {w}g")
    try:
        user_input = input("Weight number: ")
        idx = int(user_input) - 1
        current_weight = WEIGHTS[idx] if 0 <= idx < len(WEIGHTS) else 0
    except:
        current_weight = 0
    print(f"[INFO] Current weight set to {current_weight}g")

def record_fixed_session():
    global recording, data_list, start_timestamp
    
    if recording:
        print("[WARN] Already recording.")
        return

    data_list = []
    start_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    print(f"\n[INFO] Starting {DURATION_SEC}s recording ({TARGET_SAMPLES} samples)...")
    recording = True
    
    try:
        while len(data_list) < TARGET_SAMPLES:
            count = len(data_list)
            percent = (count / TARGET_SAMPLES) * 100
            sys.stdout.write(f"\r[RECORDING] {count}/{TARGET_SAMPLES} samples ({percent:.1f}%)")
            sys.stdout.flush()
            time.sleep(0.02)
            if stop_program:
                break
    except KeyboardInterrupt:
        print("\n[INFO] Recording interrupted manually.")
    
    recording = False
    print("\n[INFO] Target reached. Stopping.")
    save_csv(data_list[:TARGET_SAMPLES], current_weight, start_timestamp)

# =========================
# GUI Visualization Class
# =========================
class CenteringApp(tk.Tk):
    def __init__(self):
        super().__init__()
        
        self.title("Data Collection Assistant")
        self.geometry("600x550")
        self.configure(bg="#f0f0f0")
        self.attributes("-topmost", True) # Keep window on top
        
        self._init_ui()
        self._update_loop()

    def _init_ui(self):
        # --- HEADER ---
        header_frame = tk.Frame(self, bg="#333", height=50)
        header_frame.pack(fill="x")
        title_lbl = tk.Label(header_frame, text="RAW DATA CENTERING", 
                             fg="white", bg="#333", font=("Arial", 14, "bold"))
        title_lbl.pack(pady=10)

        # --- MAIN CONTAINER ---
        main_container = tk.Frame(self, bg="#f0f0f0")
        main_container.pack(expand=True, fill="both", padx=20, pady=20)

        # --- CENTERING FRAME ---
        center_frame = tk.LabelFrame(main_container, text="Centering Assistant (Raw Mode)", 
                                     bg="white", font=("Arial", 12, "bold"))
        center_frame.pack(expand=True, fill="both", padx=10)

        # The "Helper Guy" Text
        self.lbl_guidance = tk.Label(center_frame, text="Waiting for weight...", 
                                     font=("Arial", 14, "bold"), bg="#eee", width=30, height=2)
        self.lbl_guidance.pack(pady=15)

        # The Visual Target (Canvas)
        self.canvas_size = 250
        self.center_x = self.canvas_size // 2
        self.center_y = self.canvas_size // 2
        
        self.canvas = tk.Canvas(center_frame, width=self.canvas_size, height=self.canvas_size, bg="#fff")
        self.canvas.pack(pady=10)
        
        # Draw static target rings
        self.canvas.create_oval(20, 20, 230, 230, outline="#ddd", width=2) # Outer
        self.canvas.create_oval(80, 80, 170, 170, outline="#ccc", width=2) # Mid
        self.canvas.create_oval(110, 110, 140, 140, fill="#e8f5e9", outline="#4caf50", width=2) # Bullseye (Green)
        self.canvas.create_line(125, 20, 125, 230, fill="#eee") # Vertical Crosshair
        self.canvas.create_line(20, 125, 230, 125, fill="#eee") # Horizontal Crosshair
        
        # The Moving Dot (Cursor)
        self.cursor = self.canvas.create_oval(120, 120, 130, 130, fill="red")
        
        # Raw Sum Label
        self.lbl_raw_sum = tk.Label(center_frame, text="Total Raw Sum: 0", bg="white", font=("Arial", 10))
        self.lbl_raw_sum.pack(pady=10)

    def _update_loop(self):
        global stop_program, latest_data
        
        if stop_program:
            self.destroy()
            return

        # 1. Get Data
        p1 = latest_data.get('p1_raw', 0)
        p2 = latest_data.get('p2_raw', 0)
        p3 = latest_data.get('p3_raw', 0)
        
        # --- AUTO-TARE ON STARTUP ---
        # We must subtract the initial "empty" raw values to see the true balance.
        if not hasattr(self, 'offsets'):
            if p1 > 0 and p2 > 0 and p3 > 0:
                self.offsets = (p1, p2, p3)
                print(f"[GUI] Auto-Tared Centering: {self.offsets}")
            else:
                # Wait for valid data before starting logic
                self.after(20, self._update_loop)
                return

        # Subtract offsets to get "Active Force"
        # We use max(0, ...) to clip tiny negative noise
        f1 = max(0, p1 - self.offsets[0])
        f2 = max(0, p2 - self.offsets[1])
        f3 = max(0, p3 - self.offsets[2])

        total = f1 + f2 + f3
        
        # 2. Vector Math (Raw Mode -> Weights = 1.0)
        # Based on 40x40mm Plate Geometry
        # Center = (0, 0)
        # S1 (Bottom): 20mm down -> (0, -20) -> Norm Y: -1.0 (Base)
        # S2 (Top Right): 10mm up -> (15.5, 10) -> Norm Y: 10/20 = 0.5
        # S3 (Top Left): 10mm up -> (-15.5, 10) -> Norm Y: 10/20 = 0.5
        # X Scale: 15.5mm / 20mm = 0.775
        
        NOISE_THRESHOLD = 5
        
        if total < NOISE_THRESHOLD:
            cx, cy = 0, 0
            guidance_text = "Place Weight on Sensor"
            bg_color = "#eee"
            dot_color = "#ccc"
        else:
            # Weighted Average
            y_pull = (f1 * -1.0) + (f2 * 0.5) + (f3 * 0.5)
            x_pull = (f2 * 0.775) + (f3 * -0.775)
            
            # Normalize (-1 to 1 range)
            SENSITIVITY = 15.0
            cx = (x_pull / total) * SENSITIVITY
            cy = (y_pull / total) * SENSITIVITY
            
            # 3. Guidance Logic
            if abs(cx) < 0.15 and abs(cy) < 0.15:
                guidance_text = "PERFECT! Hold Steady."
                bg_color = "#4caf50" # Green
                dot_color = "#388e3c" # Dark Green
            else:
                v_dir = ""
                h_dir = ""
                
                # Invert logic: If dot is LOW (S1 strong), move UP.
                if cy < -0.15: v_dir = "Move UP"    
                elif cy > 0.15: v_dir = "Move DOWN" 
                
                if cx < -0.15: h_dir = "Move RIGHT" 
                elif cx > 0.15: h_dir = "Move LEFT"
                
                guidance_text = f"{v_dir} {h_dir}".strip()
                bg_color = "#ffeb3b" # Yellow
                dot_color = "red"

        # 4. Update UI
        # Map to Canvas Pixels
        scale = 80
        px = self.center_x + (cx * scale)
        py = self.center_y - (cy * scale) # Invert Y for Canvas
        
        self.canvas.coords(self.cursor, px-5, py-5, px+5, py+5)
        self.canvas.itemconfig(self.cursor, fill=dot_color)
        self.lbl_guidance.config(text=guidance_text, bg=bg_color)
        self.lbl_raw_sum.config(text=f"Total Raw Sum: {total}")

        # Schedule next update
        self.after(20, self._update_loop)

def run_gui_loop():
    app = CenteringApp()
    app.mainloop()

# =========================
# Main loop
# =========================
def main():
    global stop_program
    
    ser = connect_serial(ARGS.port)
    print(f"[INIT] Recordings are saved to {RECORDS_DIR}")
    
    # 1. Start Serial Reader (Background)
    serial_thread = threading.Thread(target=read_serial_thread, args=(ser,), daemon=True)
    serial_thread.start()

    # 2. Start GUI (Background)
    gui_thread = threading.Thread(target=run_gui_loop, daemon=True)
    gui_thread.start()

    # 3. CLI Main Loop
    print(f"[INIT] System ready. Target: {TARGET_SAMPLES} samples ({DURATION_SEC}s @ {SAMPLE_RATE}Hz)")
    print("[INFO] GUI Window opened in background.")

    while True:
        print("\n=========================")
        print(f" Current Weight: {current_weight}g")
        print("=========================")
        print("1) Select weight")
        print(f"2) Record 10s Session (Auto-Save)")
        print("3) Quit")
        
        choice = input("Select: ").strip()

        if choice == '1':
            select_weight()
        elif choice == '2':
            record_fixed_session()
        elif choice == '3':
            stop_program = True
            time.sleep(0.5) # Give thread time to exit
            ser.close()
            print("[INFO] Program terminated.")
            break
        else:
            print("[WARN] Invalid choice.")

if __name__ == "__main__":
    main()