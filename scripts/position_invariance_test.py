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
from tkinter import ttk
import matplotlib.pyplot as plt
import numpy as np
import argparse
import json

# =========================
# Configuration
# =========================
_ap = argparse.ArgumentParser(description="Nine-position test: a 200 g mass at 9 positions, per calibration model.")
_ap.add_argument("--device", default="dev1",
                 help="device name under ./weights/ (default: dev1, the data-collection device). For another "
                      "device the test uses its own Hybrid coefficients from weights/<device>/coefficients.json.")
ARGS = _ap.parse_args()
DEVICE = ARGS.device
RECORDS_DIR = f"weights/{DEVICE}_cop_performance"
SERIAL_BAUD = 2000000
SAMPLE_RATE = 200
DURATION_SEC = 5
TARGET_SAMPLES = SAMPLE_RATE * DURATION_SEC

PACKET_FORMAT = '<BB I III fff BBB II'
PACKET_SIZE = struct.calcsize(PACKET_FORMAT)

POSITIONS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW", "Center"]

# Calibration Sets from compute_coeffs.ipynb
CALIBRATION_SETS = {
    "Linear (Independent)": {
        "W1L": -0.0216440165, "W2L": 0.2115302805, "W3L": 0.2276690519,
        "USE_CORR": False,
        "OFFSETS": [3683.4, 4381.1, 4078.1]
    },
    "Hybrid": {
        "W1L": 0.1370887994, "W2L": 0.1382372818, "W3L": 0.1377575702,
        "USE_CORR": True,
        "A": 0.0000183484, "B": 1.0026942718, "C": -1.3031081802,
        "OFFSETS": [3683.4, 4381.1, 4078.1]
    },
    "Linear Ridge": {
        "W1L": 0.1370887994, "W2L": 0.1382372818, "W3L": 0.1377575702,
        "USE_CORR": False,
        "OFFSETS": [3683.4, 4381.1, 4078.1]
    },
    "Quadratic": {
        "W1L": 0.3653207936, "W2L": 0.0317035362, "W3L": 0.0002881633,
        "W1S": -0.0000094533, "W2S": 0.0000341265, "W3S": -0.0000067277,
        "USE_CORR": False,
        "OFFSETS": [3683.4, 4381.1, 4078.1]
    },
    "Quadratic Ridge": {
        "W1L": -0.0793953594, "W2L": 0.2024268888, "W3L": 0.2948541986,
        "W1S": 0.0000979137, "W2S": -0.0000089350, "W3S": -0.0000911805,
        "USE_CORR": False,
        "OFFSETS": [3683.4, 4381.1, 4078.1]
    },
    "Cubic": {
        "W1L": 0.3530207781, "W2L": 0.0228419917, "W3L": 0.0018717615,
        "W1S": 0.0000582235, "W2S": 0.0000252730, "W3S": -0.0000010279,
        "W1C": -0.0000000729, "W2C": 0.0000000319, "W3C": -0.0000000061,
        "USE_CORR": False,
        "OFFSETS": [3683.4, 4381.1, 4078.1]
    }
}

if DEVICE != "dev1":
    # The other sets above were fitted for dev1; a new device is tested with its own two-stage model.
    _cal = json.load(open(os.path.join("weights", DEVICE, "coefficients.json")))
    CALIBRATION_SETS = {"Hybrid": {"W1L": _cal["W1_LIN"], "W2L": _cal["W2_LIN"], "W3L": _cal["W3_LIN"],
                                   "USE_CORR": True, "A": _cal["CORR_A"], "B": _cal["CORR_B"], "C": _cal["CORR_C"],
                                   "OFFSETS": _cal["FACTORY_OFFSETS"]}}
print(f"[INIT] Device {DEVICE}: results are saved to {RECORDS_DIR}/<model>/")
os.makedirs(RECORDS_DIR, exist_ok=True)

# =========================
# Global State
# =========================
recording = False
data_list = []
stop_program = False
latest_data = {"p1_raw": 0, "p2_raw": 0, "p3_raw": 0}
offsets = [0, 0, 0]
all_results = []

# =========================
# Serial Thread
# =========================
def find_esp32_port():
    ports = list(serial.tools.list_ports.comports())
    for p in ports:
        if any(keyword in p.description.lower() for keyword in ["esp32", "usb", "uart"]):
            return p.device
    return ports[0].device if ports else None

def read_serial_thread(port):
    global stop_program, latest_data, data_list, recording
    try:
        ser = serial.Serial(port, SERIAL_BAUD, timeout=0.1)
        buffer = bytearray()
        while not stop_program:
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                buffer.extend(chunk)
                while len(buffer) >= PACKET_SIZE:
                    if buffer[0] == 0xAA and buffer[1] == 0xBB:
                        packet_data = buffer[:PACKET_SIZE]
                        try:
                            unpacked = struct.unpack(PACKET_FORMAT, packet_data)
                            latest_data = {"p1_raw": unpacked[3], "p2_raw": unpacked[4], "p3_raw": unpacked[5]}
                            if recording: data_list.append(latest_data)
                        except: pass
                        buffer = buffer[PACKET_SIZE:]
                    else: buffer.pop(0)
            else: time.sleep(0.001)
        ser.close()
    except Exception as e: print(f"[ERROR] Serial: {e}")

# =========================
# Physics Logic
# =========================
def calculate_mass(p1, p2, p3, tare_offsets, coeffs):
    c = coeffs
    
    def get_pred(vals):
        dv = [vals[i] - c["OFFSETS"][i] for i in range(3)]
        # Linear
        res = c["W1L"]*dv[0] + c["W2L"]*dv[1] + c["W3L"]*dv[2]
        # Quadratic
        if "W1S" in c:
            res += c["W1S"]*(dv[0]**2) + c["W2S"]*(dv[1]**2) + c["W3S"]*(dv[2]**2)
        # Cubic
        if "W1C" in c:
            res += c["W1C"]*(dv[0]**3) + c["W2C"]*(dv[1]**3) + c["W3C"]*(dv[2]**3)
        return res

    pred_raw = get_pred([p1, p2, p3])
    tare_raw = get_pred(tare_offsets)
    
    if c.get("USE_CORR"):
        mass_raw = (c["A"] * pred_raw**2) + (c["B"] * pred_raw) + c["C"]
        tare_val = (c["A"] * tare_raw**2) + (c["B"] * tare_raw) + c["C"]
        return mass_raw - tare_val
    else:
        return pred_raw - tare_raw

def calculate_cop(p1, p2, p3, tare_offsets):
    f1, f2, f3 = max(0, p1 - tare_offsets[0]), max(0, p2 - tare_offsets[1]), max(0, p3 - tare_offsets[2])
    total = f1 + f2 + f3
    if total < 50: return 0, 0, total
    y_vec = (f1 * -1.0) + (f2 * 0.5) + (f3 * 0.5)
    x_vec = (f2 * 0.775) + (f3 * -0.775)
    S = 5.0
    return (x_vec/total)*S, (y_vec/total)*S, total

# =========================
# GUI
# =========================
class InvarianceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Positional Invariance Test Assistant")
        self.geometry("750x850")
        self.configure(bg="#f0f0f0")
        self.attributes("-topmost", True)
        self._init_ui()
        self._update_loop()

    def _init_ui(self):
        header = tk.Frame(self, bg="#2c3e50", height=60)
        header.pack(fill="x")
        tk.Label(header, text="POSITIONAL INVARIANCE TEST", fg="white", bg="#2c3e50", font=("Arial", 16, "bold")).pack(pady=15)

        main = tk.Frame(self, bg="#f0f0f0", padx=20, pady=10)
        main.pack(expand=True, fill="both")

        cfg = tk.LabelFrame(main, text="Configuration", bg="white", font=("Arial", 11, "bold"), padx=10, pady=10)
        cfg.pack(fill="x", pady=5)
        
        tk.Label(cfg, text="Calibration:", bg="white").grid(row=0, column=0, sticky="w")
        self.cal_var = tk.StringVar(value="Linear Ridge")
        self.cal_dropdown = ttk.Combobox(cfg, textvariable=self.cal_var, values=list(CALIBRATION_SETS.keys()), state="readonly", width=25)
        self.cal_dropdown.grid(row=0, column=1, padx=5, sticky="w")

        tk.Label(cfg, text="Target Position:", bg="white").grid(row=1, column=0, sticky="w", pady=5)
        self.pos_var = tk.StringVar(value=POSITIONS[0])
        self.pos_dropdown = ttk.Combobox(cfg, textvariable=self.pos_var, values=POSITIONS, state="readonly", width=25)
        self.pos_dropdown.grid(row=1, column=1, padx=5, sticky="w")

        self.btn_tare = tk.Button(cfg, text="TARE (10s)", bg="#95a5a6", fg="white", command=self.do_tare, font=("Arial", 10, "bold"), width=15)
        self.btn_tare.grid(row=0, column=2, rowspan=2, padx=10, sticky="nsew")

        self.btn_record = tk.Button(main, text="START 5s RECORDING", bg="#27ae60", fg="white", command=self.do_record, font=("Arial", 12, "bold"), height=2, state="disabled")
        self.btn_record.pack(fill="x", pady=10)

        self.lbl_status = tk.Label(main, text="Step 1: Select Calibration and Tare", bg="#ecf0f1", height=2)
        self.lbl_status.pack(fill="x")

        vis = tk.LabelFrame(main, text="COP Grid", bg="white", font=("Arial", 11, "bold"), padx=10, pady=10)
        vis.pack(expand=True, fill="both", pady=5)
        self.cx, self.cy, self.scale = 175, 175, 45
        self.canvas = tk.Canvas(vis, width=350, height=350, bg="white")
        self.canvas.pack(pady=5)
        self.canvas.create_oval(self.cx-50, self.cy-50, self.cx+50, self.cy+50, outline="#eee")
        self.canvas.create_oval(self.cx-100, self.cy-100, self.cx+100, self.cy+100, outline="#f5f5f5")
        
        self.coord_map = {"N": (0, 1.2), "NE": (0.8, 0.8), "E": (1.2, 0), "SE": (0.8, -1.2), "S": (0, -1.5), "SW": (-0.8, -1.2), "W": (-1.2, 0), "NW": (-0.8, 0.8), "Center": (0, 0)}
        for name, (ox, oy) in self.coord_map.items():
            px, py = self.cx + (ox * self.scale), self.cy - (oy * self.scale)
            self.canvas.create_oval(px-8, py-8, px+8, py+8, outline="#bdc3c7")
            self.canvas.create_text(px, py+20, text=name, fill="#7f8c8d", font=("Arial", 8, "bold"))
        self.cursor = self.canvas.create_oval(self.cx-6, self.cy-6, self.cx+6, self.cy+6, fill="#e74c3c")
        
        self.lbl_metrics = tk.Label(vis, text="...", bg="white", font=("Courier", 11, "bold"))
        self.lbl_metrics.pack(pady=5)
        self.lbl_raw = tk.Label(vis, text="Waiting for data...", bg="white", font=("Courier", 10))
        self.lbl_raw.pack(pady=5)

    def do_tare(self):
        global offsets
        self.btn_record.config(state="disabled"); self.cal_dropdown.config(state="disabled")
        self.tare_buffer = []; self.is_taring = True; self.tare_end_time = time.time() + 10.0
        threading.Thread(target=self._tare_watcher).start()

    def _tare_watcher(self):
        global offsets
        while time.time() < self.tare_end_time:
            self.lbl_status.config(text=f"Taring... {self.tare_end_time - time.time():.1f}s remaining"); time.sleep(0.1)
        self.is_taring = False
        if len(self.tare_buffer) > 100:
            offsets = [np.mean(sorted([x[i] for x in self.tare_buffer])[int(len(self.tare_buffer)*0.05):int(len(self.tare_buffer)*0.95)]) for i in range(3)]
            self.lbl_status.config(text=f"Tared! Offsets: {[int(o) for o in offsets]}", fg="#27ae60")
            self.btn_record.config(state="normal", bg="#2ecc71")
        else: self.lbl_status.config(text="Tare Failed!", fg="#e74c3c")

    def do_record(self):
        global recording, data_list
        data_list = []; recording = True; self.btn_record.config(state="disabled"); self.pos_dropdown.config(state="disabled"); self.btn_tare.config(state="disabled")
        self.lbl_status.config(text=f"RECORDING {self.pos_var.get()}...", fg="#e67e22")
        threading.Thread(target=self._recording_watcher).start()

    def _recording_watcher(self):
        global recording, data_list, all_results
        while len(data_list) < TARGET_SAMPLES: time.sleep(0.05)
        recording = False; pos_name = self.pos_var.get(); cal_name = self.cal_var.get().replace(" ", "_").replace("(", "").replace(")", "")
        coeffs = CALIBRATION_SETS[self.cal_var.get()]
        target_dir = os.path.join(RECORDS_DIR, cal_name)
        os.makedirs(target_dir, exist_ok=True)
        filename = f"{target_dir}/{pos_name}_{datetime.now().strftime('%H%M%S')}.csv"
        processed = []
        for d in data_list:
            ox, oy, _ = calculate_cop(d['p1_raw'], d['p2_raw'], d['p3_raw'], offsets)
            m = calculate_mass(d['p1_raw'], d['p2_raw'], d['p3_raw'], offsets, coeffs)
            processed.append({
                'Position': pos_name, 'p1_raw': d['p1_raw'], 'p2_raw': d['p2_raw'], 'p3_raw': d['p3_raw'],
                'p1_zero': offsets[0], 'p2_zero': offsets[1], 'p3_zero': offsets[2],
                'deviation_ox': ox, 'deviation_oy': oy, 'predicted_mass': m
            })
        with open(filename, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=processed[0].keys()); writer.writeheader(); writer.writerows(processed)
        all_results.append({'pos': pos_name, 'ox': np.mean([p['deviation_ox'] for p in processed]), 'oy': np.mean([p['deviation_oy'] for p in processed]), 'mass': np.mean([p['predicted_mass'] for p in processed])})
        try:
            next_idx = POSITIONS.index(pos_name) + 1
            if next_idx < len(POSITIONS): self.pos_var.set(POSITIONS[next_idx]); self.lbl_status.config(text=f"Saved! Move to {POSITIONS[next_idx]}", fg="#2980b9")
            else: self.lbl_status.config(text="COMPLETE!", fg="#8e44ad"); self.generate_final_plot()
        except: pass
        self.btn_record.config(state="normal"); self.pos_dropdown.config(state="readonly"); self.btn_tare.config(state="normal")

    def _update_loop(self):
        global latest_data, stop_program
        if stop_program: self.destroy(); return
        if hasattr(self, 'is_taring') and self.is_taring: self.tare_buffer.append((latest_data['p1_raw'], latest_data['p2_raw'], latest_data['p3_raw']))
        coeffs = CALIBRATION_SETS[self.cal_var.get()]
        ox, oy, _ = calculate_cop(latest_data['p1_raw'], latest_data['p2_raw'], latest_data['p3_raw'], offsets)
        m = calculate_mass(latest_data['p1_raw'], latest_data['p2_raw'], latest_data['p3_raw'], offsets, coeffs)
        px, py = self.cx + (ox * self.scale), self.cy - (oy * self.scale)
        self.canvas.coords(self.cursor, px-6, py-6, px+6, py+6)
        self.lbl_metrics.config(text=f"Mass: {m:.1f}g | OX index: {ox:.2f} | OY index: {oy:.2f}")
        self.lbl_raw.config(text=f"P1: {latest_data['p1_raw']} | P2: {latest_data['p2_raw']} | P3: {latest_data['p3_raw']}")
        self.after(20, self._update_loop)

    def generate_final_plot(self):
        cal_name = self.cal_var.get().replace(" ", "_").replace("(", "").replace(")", "")
        target_dir = os.path.join(RECORDS_DIR, cal_name)
        plt.figure(figsize=(8, 8))
        for name, (ox, oy) in self.coord_map.items(): plt.scatter(ox*10, oy*10, marker='+', color='black', alpha=0.1)
        for res in all_results: plt.scatter(res['ox'], res['oy'], s=200, label=f"{res['pos']}: {res['mass']:.1f}g", alpha=0.9)
        plt.title(f"Positional Invariance Grid ({self.cal_var.get()})"); plt.xlabel("X centering index (normalized)"); plt.ylabel("Y centering index (normalized)")
        plt.legend(bbox_to_anchor=(1.05, 1)); plt.grid(True, alpha=0.3); plt.axis('equal'); plt.xlim(-15, 15); plt.ylim(-15, 15)
        plt.savefig(f"{target_dir}/invariance_grid_plot.png", dpi=300, bbox_inches='tight')

if __name__ == "__main__":
    port = find_esp32_port()
    if not port: print("[ERROR] No ESP32"); sys.exit(1)
    threading.Thread(target=read_serial_thread, args=(port,), daemon=True).start()
    app = InvarianceApp(); app.mainloop(); stop_program = True
