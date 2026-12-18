# BPApp.py
from datetime import datetime
import tkinter as tk
from tkinter import ttk
import uuid
import serial
import serial.tools.list_ports
import threading
import json
import time
import statistics
import csv
import os
import struct
import numpy as np
from collections import deque
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Import Logic Modules
import core.variables as variables
from core.PhysicsEngine import PhysicsEngine
from core.HeartRateEngine import HeartRateEngine
from core.BPAcquisitionEngine import BPAcquisitionEngine

class BPApp(tk.Tk):
    def __init__(self, collection_mode="deflating"):
        super().__init__()
        self.collection_mode = collection_mode
        self.folder_sig = f"device_signals_{self.collection_mode}"
        self.folder_ref = f"reference_labels_{self.collection_mode}"
        self._ensure_mode_directories()
        
        self.title(f"Smart BP - Blood Pressure Monitor ({self.collection_mode.capitalize()})")
        self.geometry("1200x850")
        self.configure(bg="#f0f2f5")

        self.physics = PhysicsEngine()
        self.bp_algo = BPAcquisitionEngine(mode=self.collection_mode)
        self.hr_engine = HeartRateEngine()

        self.serial_port = None
        self.running = True
        self.recording_mode = False
        
        self.data_queue = deque()

        self.display_window_s = 2.0 
        self.buffer_maxlen = int(variables.FREQUENCY * self.display_window_s)
        self.ppg_buffer_red = deque([0] * self.buffer_maxlen, maxlen=self.buffer_maxlen) 
        self.ppg_buffer_ir = deque([0] * self.buffer_maxlen, maxlen=self.buffer_maxlen)

        self.buffers = {'mass': [], 'press': []}
        self.last_avg_update = time.time()
        
        # Tare State
        self.is_taring = False
        self.tare_end_time = 0
        self.tare_buffer = []

        # --- SESSION STATE VARIABLES ---
        self.current_session_uuid = ""
        self.current_signal_filename = ""
        self.last_computed_bp = {"SP": 0, "DP": 0}

        # Initialize Variables (Prevents Crash)
        self.curr_cop = {'x': 0, 'y': 0, 'total': 0} 
        self.curr_mass = 0.0
        self.curr_press = 0.0

        self.plot_divider = 10 # Plot every 10th sample for performance (200Hz / 10 = 20 FPS)
        self.display_window_s = 2.0
        # Recalculate buffer length based on decimation
        self.buffer_maxlen = int((variables.FREQUENCY / self.plot_divider) * self.display_window_s)

        self.ppg_buffer_red = deque([0]*self.buffer_maxlen, maxlen=self.buffer_maxlen) 
        self.ppg_buffer_ir = deque([0]*self.buffer_maxlen, maxlen=self.buffer_maxlen)

        self._init_ui()
        self._start_serial()
        self._start_gui_loop()

    def _init_ui(self):
        # Header
        header = tk.Frame(self, bg="#1a237e", height=70)
        header.pack(fill="x")
        tk.Label(header, text=f"BLOOD PRESSURE MONITOR ({self.collection_mode.capitalize()})", bg="#1a237e", fg="white", 
                 font=("Helvetica", 20, "bold")).pack(pady=15)
        
        container = tk.Frame(self, bg="#f0f2f5")
        container.pack(fill="both", expand=True, padx=20, pady=20)
        
        # --- LEFT COLUMN ---
        left_col = tk.Frame(container, bg="#f0f2f5", width=350)
        left_col.pack(side="left", fill="y", padx=10)
        
        # Build Left Column
        self.gui_live_data(left_col)
        self.gui_hr_spo2(left_col)
        self.gui_tare_button(left_col)
        self.gui_start_measurement_button(left_col)
        self.gui_status(left_col)
        self.gui_session_settings(left_col)
        # --- RIGHT COLUMN ---
        right_col = tk.Frame(container, bg="#f0f2f5")
        right_col.pack(side="right", fill="both", expand=True)
        
        # 1. TOP ROW: Centering (Alone & Centered)
        top_viz = tk.Frame(right_col, bg="#f0f2f5")
        top_viz.pack(fill="x", pady=5)
        self.gui_red_graph(top_viz)
        self.gui_center_pressure(top_viz)
        self.gui_ir_graph(top_viz)
        # 2. MIDDLE ROW: Graph + Gauge
        mid_viz = tk.Frame(right_col, bg="#f0f2f5")
        mid_viz.pack(fill="both", expand=True, pady=5)
        
        # Pack Gauge to the RIGHT first
        self.gui_pressure_target(mid_viz)
        # Pack Graph to the LEFT (fill remaining)
        self.gui_graph_pressure(mid_viz)
        
        # 3. Footer
        self.gui_display_bp(right_col)

    # ==========================================
    #   UI COMPONENTS
    # ==========================================

    def gui_status(self, parent):
        self.lbl_instr = tk.Label(parent, text="Ready.", justify="left", wraplength=300, 
                                  bg="#e3f2fd", fg="#0d47a1", font=("Arial", 11), 
                                  relief="flat", padx=10, pady=10)
        self.lbl_instr.pack(fill="x", pady=20)
    
    def gui_live_data(self, parent):
        f = tk.LabelFrame(parent, text="Live Sensor Data", bg="white", font=("Arial", 11, "bold"))
        f.pack(fill="x", pady=2)
        
        self.lbl_press = tk.Label(f, text="0", font=("Helvetica", 40, "bold"), fg="#1a237e", bg="white")
        self.lbl_press.pack(pady=(10,0))
        tk.Label(f, text="mmHg", bg="white", fg="#666").pack()
        
        self.lbl_mass = tk.Label(f, text="0 g", font=("Arial", 12), fg="#666", bg="white")
        self.lbl_mass.pack(pady=10)

    def gui_hr_spo2(self, parent):
        f = tk.LabelFrame(parent, text="Vitals (Live)", bg="white", font=("Arial", 11, "bold"))
        f.pack(fill="x", pady=5)
        
        # Grid layout for vitals
        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        
        self.lbl_hr = tk.Label(f, text="--", font=("Helvetica", 24, "bold"), fg="#d32f2f", bg="white")
        self.lbl_hr.grid(row=0, column=0, pady=5)
        tk.Label(f, text="BPM", bg="white", fg="#666").grid(row=1, column=0, pady=(0,10))
        
        self.lbl_spo2 = tk.Label(f, text="--%", font=("Helvetica", 24, "bold"), fg="#0288d1", bg="white")
        self.lbl_spo2.grid(row=0, column=1, pady=5)
        tk.Label(f, text="SpO2", bg="white", fg="#666").grid(row=1, column=1, pady=(0,10))

    def gui_tare_button(self, parent):
        self.btn_tare = tk.Button(parent, text="Tare / Zero (10s)", bg="#546e7a", fg="white", 
                                  font=("Arial", 10), command=self.start_tare_sequence, height=2)
        self.btn_tare.pack(fill="x", pady=10)

    def gui_start_measurement_button(self, parent):
        self.btn_record = tk.Button(parent, text="START MEASUREMENT", bg="#2e7d32", fg="white",
                                    font=("Arial", 10, "bold"), command=self.toggle_recording, height=3)
        self.btn_record.pack(fill="x", pady=5)

    def gui_center_pressure(self, parent):
        f = tk.LabelFrame(parent, text="Centering", bg="white")
        f.pack(side="left", pady=5)
        
        self.cv_size = 200
        self.cv_center = self.cv_size // 2
        self.cv = tk.Canvas(f, width=self.cv_size, height=self.cv_size, bg="white")
        self.cv.pack(pady=10, padx=10)
        
        c = self.cv_center
        # Draw Visuals (Scaled up)
        out_ring = 85
        self.cv.create_oval(c-out_ring, c-out_ring, c+out_ring, c+out_ring, outline="#eee", width=2)
        target_ring = 35
        self.cv.create_oval(c-target_ring, c-target_ring, c+target_ring, c+target_ring, fill="#e8f5e9", outline="#4caf50")
        
        self.cv.create_line(0, c, self.cv_size, c, fill="#e0e0e0", dash=(4, 4))
        self.cv.create_line(c, 0, c, self.cv_size, fill="#e0e0e0", dash=(4, 4))
        central_cross = 10
        self.cv.create_line(c-central_cross, c, c+central_cross, c, fill="#555", width=2)
        self.cv.create_line(c, c-central_cross, c, c+central_cross, fill="#555", width=2)

        cursor_dot_size = 6
        self.cursor = self.cv.create_oval(c-cursor_dot_size, c-cursor_dot_size, c+cursor_dot_size, c+cursor_dot_size, fill="red")

    def gui_ir_graph(self, parent):
        f = tk.LabelFrame(parent, text="PPG (IR)", bg="white")
        # Pack to LEFT so it sits after Centering
        f.pack(side="left", fill="both", expand=True, padx=(5, 0))

        self.fig_ir = Figure(figsize=(3, 2), dpi=100)
        self.fig_ir.subplots_adjust(bottom=0.1, top=0.95, left=0.15, right=0.95)
        
        self.ax_ir = self.fig_ir.add_subplot(111)
        # Blue line for IR to distinguish from Red
        self.line_ir, = self.ax_ir.plot([], [], 'b-', linewidth=1) 
        
        self.ax_ir.set_xticks([])
        self.ax_ir.set_ylabel("Raw IR")
        self.ax_ir.grid(True, alpha=0.2)

        self.chart_ir = FigureCanvasTkAgg(self.fig_ir, master=f)
        self.chart_ir.get_tk_widget().pack(fill="both", expand=True)

    def gui_red_graph(self, parent):
        f = tk.LabelFrame(parent, text="PPG (Red)", bg="white")
        f.pack(side="left", fill="both", expand=True, padx=(0, 5))

        self.fig_ppg = Figure(figsize=(3, 2), dpi=100)
        self.fig_ppg.subplots_adjust(bottom=0.1, top=0.95, left=0.15, right=0.95)
        
        self.ax_ppg = self.fig_ppg.add_subplot(111)
        self.line_ppg, = self.ax_ppg.plot([], [], 'r-', linewidth=1)
        
        self.ax_ppg.set_xticks([])
        self.ax_ppg.set_ylabel("Raw Value")
        self.ax_ppg.grid(True, alpha=0.2)

        self.chart_ppg = FigureCanvasTkAgg(self.fig_ppg, master=f)
        self.chart_ppg.get_tk_widget().pack(fill="both", expand=True)
    
    def gui_pressure_target(self, parent):
        f = tk.LabelFrame(parent, text="Target", bg="white")
        f.pack(side="right", fill="y", padx=(5, 0))
        
        # Canvas dimensions
        self.cv_gauge = tk.Canvas(f, width=180, height=300, bg="white")
        
        # CHANGE: Added expand=True to center the canvas vertically in the frame
        self.cv_gauge.pack(padx=10, pady=10, expand=True)

    def gui_graph_pressure(self, parent):
        f = tk.LabelFrame(parent, text="Pacing & Analysis", bg="white")
        # CHANGE: Pack LEFT and FILL remaining space
        f.pack(side="left", fill="both", expand=True)
        
        self.fig = Figure(figsize=(5, 1.5), dpi=100)
        self.fig.subplots_adjust(bottom=0.15, top=0.95, left=0.15, right=0.95)
        self.ax = self.fig.add_subplot(111)
        
        self.line_actual, = self.ax.plot([], [], 'r-', linewidth=2, label='You')

        self.line_target, = self.ax.plot([], [], 'g:', linewidth=1.5, label='Target', alpha=0.8)

        self.line_guide_hi, = self.ax.plot([], [], '--', alpha=0.5, label='Guide')
        self.line_guide_lo, = self.ax.plot([], [], '--', alpha=0.5)
        
        self.ax.set_xlabel("Time (s)")
        self.ax.set_ylabel("Pressure (mmHg)")
        self.ax.grid(True, alpha=0.3)
        
        self.chart = FigureCanvasTkAgg(self.fig, master=f)
        self.chart.get_tk_widget().pack(fill="both", expand=True)

        if self.collection_mode == "deflating":
            self.dev_text = self.ax.text(0.98, 0.95, '', 
                                     transform=self.ax.transAxes, 
                                     verticalalignment='top', 
                                     horizontalalignment='right',
                                     fontsize=10, 
                                     fontfamily='monospace',
                                     bbox=dict(facecolor='white', alpha=0.7, edgecolor='none'))
        else:
            # CHANGED: 0.95 to 0.05 to push it to the bottom
            self.dev_text = self.ax.text(0.98, 0.05, '', 
                                     transform=self.ax.transAxes, 
                                     verticalalignment='bottom', 
                                     horizontalalignment='right',
                                     fontsize=10, 
                                     fontfamily='monospace',
                                     bbox=dict(facecolor='white', alpha=0.7, edgecolor='none'))
            


    def gui_display_bp(self, parent):
        self.lbl_result = tk.Label(parent, text="-- / --", font=("Arial", 32, "bold"), bg="#f0f2f5", fg="#333")
        self.lbl_result.pack(side="bottom", pady=5)

    def gui_session_settings(self, parent):
        f = tk.LabelFrame(parent, text="Session & Reference", bg="white", font=("Arial", 11, "bold"))
        f.pack(fill="x", pady=10)

        # --- 1. User & Activity (Existing) ---
        tk.Label(f, text="Participant:", bg="white", anchor="w").pack(fill="x", padx=10, pady=(5,0))
        self.user_list = self._load_user_list()
        self.var_selected_user = tk.StringVar(value=self.user_list[-1])
        self.combo_users = ttk.Combobox(f, textvariable=self.var_selected_user, values=self.user_list, state="readonly")
        self.combo_users.pack(fill="x", padx=10, pady=5)

        # Activity Context (using new list from variables)
        tk.Label(f, text="Activity:", bg="white").pack(padx=10, anchor="w")
        self.var_selected_activity = tk.StringVar(value=variables.ACTIVITIES[0])
        self.combo_activity = ttk.Combobox(f, textvariable=self.var_selected_activity, 
                                        values=variables.ACTIVITIES, state="readonly")
        self.combo_activity.pack(fill="x", padx=10, pady=5)

        # --- NEW: Algorithm Tuning Section ---
        tk.Frame(f, height=2, bg="#eee").pack(fill="x", pady=10)
        tk.Label(f, text="Algorithm Tuning:", bg="white", font=("Arial", 10, "bold"), anchor="w").pack(fill="x", padx=10)

        tuning_frame = tk.Frame(f, bg="white")
        tuning_frame.pack(fill="x", padx=10, pady=5)

        # Finger Area
        tk.Label(tuning_frame, text="Area (cm2):", bg="white").grid(row=0, column=0, sticky="w")
        self.ent_area = tk.Entry(tuning_frame, width=7)
        self.ent_area.insert(0, str(variables.FINGER_AREA_CM2))
        self.ent_area.grid(row=0, column=1, padx=5, pady=2)

        # Sys Ratio
        tk.Label(tuning_frame, text="Sys Ratio:", bg="white").grid(row=1, column=0, sticky="w")
        self.ent_sys_r = tk.Entry(tuning_frame, width=7)
        self.ent_sys_r.insert(0, str(variables.RATIO_SYS))
        self.ent_sys_r.grid(row=1, column=1, padx=5, pady=2)

        # Dia Ratio
        tk.Label(tuning_frame, text="Dia Ratio:", bg="white").grid(row=2, column=0, sticky="w")
        self.ent_dia_r = tk.Entry(tuning_frame, width=7)
        self.ent_dia_r.insert(0, str(variables.RATIO_DIA))
        self.ent_dia_r.grid(row=2, column=1, padx=5, pady=2)
        

        # --- 2. REFERENCE CUFF INPUTS ---
        tk.Frame(f, height=2, bg="#eee").pack(fill="x", pady=10) # Divider
        tk.Label(f, text="Reference Cuff (Truth):", bg="white", font=("Arial", 10, "bold"), anchor="w").pack(fill="x", padx=10)

        # Container for Sys/Dia side-by-side
        ref_frame = tk.Frame(f, bg="white")
        ref_frame.pack(fill="x", padx=10, pady=5)

        # Systolic Entry
        tk.Label(ref_frame, text="SYS:", bg="white").pack(side="left")
        self.entry_ref_sys = tk.Entry(ref_frame, width=5, bg="#fff3e0") # Orange tint to highlight importance
        self.entry_ref_sys.pack(side="left", padx=(5, 15))

        # Diastolic Entry
        tk.Label(ref_frame, text="DIA:", bg="white").pack(side="left")
        self.entry_ref_dia = tk.Entry(ref_frame, width=5, bg="#fff3e0")
        self.entry_ref_dia.pack(side="left", padx=5)

        # --- ADD HEART RATE ENTRY ---
        tk.Label(ref_frame, text="HR:", bg="white").pack(side="left", padx=(10, 0))
        self.entry_ref_hr = tk.Entry(ref_frame, width=5, bg="#fff3e0")
        self.entry_ref_hr.pack(side="left", padx=5)

        # --- 3. SAVE BUTTON ---
        self.btn_save_ref = tk.Button(f, text="SAVE REFERENCE", bg="#1976d2", fg="white", 
                                      font=("Arial", 10, "bold"), command=self._save_reference_data)
        self.btn_save_ref.pack(fill="x", padx=10, pady=10)
        
        self.lbl_save_status = tk.Label(f, text="", bg="white", fg="green", font=("Arial", 9))
        self.lbl_save_status.pack(pady=(0,5))

    # ==========================
    # LOGIC LOOPS
    # ==========================
    def _start_serial(self):
        t = threading.Thread(target=self._read_serial_loop, daemon=True)
        t.start()
        
    def _read_serial_loop(self):
        # Packet size logic: 2 (marker) + 4 (ts) + 12 (raws) + 12 (temps) + 3 (status) + 8 (ppg) = 41 bytes
        # IMPORTANT: Based on your hex dump, we need to ensure this matches your struct exactly.
        # Format: < (little-endian), 2s (marker), I (uint32), III (3x uint32), fff (3x float), BBB (3x uint8), II (2x uint32)
        PACKET_SIZE = struct.calcsize(variables.STRUCT_FORMAT) # This will be around 41 bytes

        port = None
        while port is None and self.running:
            ports = list(serial.tools.list_ports.comports())
            for p in ports:
                if "esp32" in p.description.lower() or "usb" in p.description.lower():
                    port = p.device
            if not port: time.sleep(1)
            
        if port:
            try:
                # High baud rate for 200Hz binary
                self.serial_port = serial.Serial(port, variables.SERIAL_BAUD, timeout=0.01)
                time.sleep(2) # Allow ESP32 to boot and start sending
                self.serial_port.reset_input_buffer() 
                
                self.after(0, self.start_tare_sequence)
                print(f"[SERIAL] Connected to {port}. Listening for binary packets...")

                while self.running:
                    # 1. Check if we have enough bytes for at least one packet
                    if self.serial_port.in_waiting >= PACKET_SIZE:
                        # 2. Peek at the first two bytes to find the marker 0xAA 0xBB
                        marker = self.serial_port.read(2)
                        
                        if marker == b'\xaa\xbb':
                            # 3. Read the remaining payload
                            payload = self.serial_port.read(PACKET_SIZE - 2)
                            
                            if len(payload) == (PACKET_SIZE - 2):
                                # 4. Unpack binary to tuple (Prepend marker back for struct format)
                                unpacked = struct.unpack(variables.STRUCT_FORMAT, marker + payload)
                                
                                # 5. Map to dictionary (matching your JSON keys exactly)
                                data = {
                                    "timestamp_us": unpacked[1],
                                    "p1_raw":       unpacked[2],
                                    "p2_raw":       unpacked[3],
                                    "p3_raw":       unpacked[4],
                                    "p1_temp":      unpacked[5],
                                    "p2_temp":      unpacked[6],
                                    "p3_temp":      unpacked[7],
                                    "p1_status":    unpacked[8],
                                    "p2_status":    unpacked[9],
                                    "p3_status":    unpacked[10],
                                    "ir":           unpacked[11],
                                    "red":          unpacked[12]
                                }
                                
                                self.data_queue.append(data)
                        else:
                            # 6. Out of sync? Skip one byte and try again to find the marker
                            # This prevents the app from hanging if it starts mid-packet
                            continue
                            
            except Exception as e:
                print(f"[SERIAL ERROR] {e}")

    def _start_gui_loop(self):
        self._process_data()
        self._update_gauge()
        # --- UPDATE RED GRAPH ---
        if hasattr(self, 'line_ppg'):
            data_red = list(self.ppg_buffer_red)
            if data_red:
                # Create X-axis in seconds: [0, 1/freq, 2/freq, ...]
                times_x = np.arange(len(data_red)) / variables.FREQUENCY
                self.line_ppg.set_data(times_x, data_red)
                
                if len(data_red) > (variables.FREQUENCY * 0.1): # Scale after 0.1s of data
                    mn, mx = min(data_red), max(data_red)
                    margin = (mx - mn) * 0.1 if mx != mn else 1
                    self.ax_ppg.set_ylim(mn - margin, mx + margin)
                    self.ax_ppg.set_xlim(0, self.display_window_s) # Always show 'N' seconds
                    self.chart_ppg.draw_idle()

        # --- UPDATE IR GRAPH ---
        if hasattr(self, 'line_ir'):
            data_ir = list(self.ppg_buffer_ir)
            if data_ir:
                # Create X-axis in seconds: [0, 1/freq, 2/freq, ...]
                times_x = np.arange(len(data_ir)) / variables.FREQUENCY
                self.line_ir.set_data(times_x, data_ir)
                # Auto-scale IR
                if len(data_ir) > (variables.FREQUENCY * 0.1): # Scale after 0.1s of data
                    mn, mx = min(data_ir), max(data_ir)
                    margin = (mx - mn) * 0.1 if mx != mn else 1
                    self.ax_ir.set_ylim(mn - margin, mx + margin)
                    self.ax_ir.set_xlim(0, self.display_window_s) # Always show 'N' seconds
                    self.chart_ir.draw_idle()

        self.after(66, self._start_gui_loop)

    def _process_data(self):
        # 1. Tare logic (unchanged, but moved for efficiency)
        if self.is_taring:
            remaining = self.tare_end_time - time.time()
            if remaining > 0:
                self.btn_tare.config(text=f"Taring... {remaining:.1f}s | Do not press!")
            else:
                self._finalize_tare()

        if not self.data_queue:
            return
        
        # 2. Latency Protection
        max_samples_to_process = len(self.data_queue) 
        samples_processed = 0
        
        # Define plotting divider (e.g., 2 means plot at 100Hz while sampling at 200Hz)
        # You should define self.plot_divider = 2 in your __init__
        plot_divider = getattr(self, 'plot_divider', 2)

        while self.data_queue and samples_processed < max_samples_to_process:
            data = self.data_queue.popleft()
            samples_processed += 1
            
            # Extract Raw Values
            p1 = data.get('p1_raw', 0)
            p2 = data.get('p2_raw', 0)
            p3 = data.get('p3_raw', 0)
            ppg_ir = data.get('ir', 0)
            ppg_red = data.get('red', 0)

            # --- A. HIGH FREQUENCY ENGINE UPDATES (Full 200Hz) ---
            # Vitals engine needs full resolution for accurate pulse detection
            t_hw = data.get('timestamp_us', 0) / 1e6  # Convert microseconds to seconds
            self.hr_engine.update_data(ppg_ir, ppg_red, t_hw)
            
            if self.is_taring:
                self.tare_buffer.append((p1, p2, p3))
                continue
            
            # Physics calculations (Mass, Pressure, Centering)
            self.curr_mass = self.physics.compute_mass(p1, p2, p3)
            self.curr_press = self.physics.compute_pressure_mmhg(self.curr_mass)
            self.curr_cop = self.physics.compute_center_cop(p1, p2, p3)
            
            cx, cy = self.curr_cop['x'], self.curr_cop['y']

            # Square centering window on the normalised CoP index (see PhysicsEngine.compute_center_cop).
            # Below the contact threshold the index is (0, 0) by definition, so require contact first.
            has_contact = self.curr_cop['total'] > 0
            is_centered_bool = has_contact and (abs(cx) < 0.15 and abs(cy) < 0.15)

            if self.recording_mode and self.bp_algo.triggered and len(self.bp_algo.buffer_pressure) > 0:
                elapsed = t_hw - self.rec_start_time
                start_p = self.bp_algo.buffer_pressure[0]
                
                # Calculate target
                if self.collection_mode == "deflating":
                    target_p = start_p - (variables.TARGET_DEFLATION_RATE * elapsed)
                else:
                    target_p = start_p + (variables.TARGET_INFLATING_RATE * elapsed)
                
                p_err = self.curr_press - target_p
                
                # Format the combined string for the overlay
                info_str = (f"Pacing: {p_err:+.1f} mmHg\n"
                            f"L/R (X): {cx:+.2f}\n"
                            f"U/D (Y): {cy:+.2f}")
                
                # Update color based on pacing error
                text_color = "#2e7d32" if abs(p_err) < variables.GUIDE_TOLERANCE else "#d32f2f"
                
                self.dev_text.set_text(info_str)
                self.dev_text.set_color(text_color)
            else:
                # Use hasattr to prevent errors if the display was just cleared
                if hasattr(self, 'dev_text'):
                    self.dev_text.set_text("")
            
            # Data Recording (Saves every sample to CSV)
            if self.recording_mode:
                was_recording = self.bp_algo.triggered 
                status = self.bp_algo.add_sample(
                    t_hw, 
                    self.curr_press, 
                    ppg_ir, 
                    is_centered_bool,
                    cx,
                    cy,
                    raw_data=data
                )
                self._update_instructions(status)
                
                if self.bp_algo.triggered and not was_recording:
                    self._generate_guide_lines(t_hw, self.curr_press)
                if self.bp_algo.triggered: 
                    self._update_realtime_graph()
                if status == "STOP": 
                    self.finish_recording()
            
            # --- B. UI BUFFER UPDATES (Decimated for Performance) ---
            if not hasattr(self, 'plot_counter'): self.plot_counter = 0
            self.plot_counter += 1
            
            if self.plot_counter >= plot_divider:
                self.ppg_buffer_red.append(ppg_red)
                self.ppg_buffer_ir.append(ppg_ir)
                self.plot_counter = 0

            self.buffers['press'].append(self.curr_press)

        # 3. Queue Maintenance
        if len(self.data_queue) > (variables.FREQUENCY * 0.5):
            self.data_queue.clear()
            print("[WARN] Data queue cleared to maintain real-time sync.")

        # 4. Slow UI Updates (1 Second Interval)
        if time.time() - self.last_avg_update > 1.0:
            if self.buffers['press']:
                avg_p = statistics.mean(self.buffers['press'])
                self.lbl_press.config(text=f"{avg_p:.0f}")
                self.lbl_mass.config(text=f"{self.curr_mass:.0f} g")
                self.buffers['press'] = []
            
            # Finger Detection & Vitals Display
            if self.curr_mass > 50:
                hr = self.hr_engine.compute_heart_rate()
                spo2 = self.hr_engine.compute_spo2()
                hr_text = f"{hr}" if hr > 0 else "--"
                spo2_text = f"{spo2}%" if spo2 > 0 else "--%"
                self.lbl_hr.config(text=hr_text, fg="#d32f2f")
                self.lbl_spo2.config(text=spo2_text, fg="#0288d1")
            else:
                self.lbl_hr.config(text="--", fg="#ccc")
                self.lbl_spo2.config(text="--%", fg="#ccc")
            
            self.last_avg_update = time.time()
        
        # 5. Centering Visual (Always use the latest calculated COP)
        cx, cy = self.curr_cop['x'], self.curr_cop['y']
        has_contact = self.curr_cop['total'] > 0
        is_centered_safe = has_contact and (abs(cx) < 0.15 and abs(cy) < 0.15)
        scale_factor = 45
        px = self.cv_center + (cx * scale_factor)
        py = self.cv_center - (cy * scale_factor)
        color = "#9e9e9e" if not has_contact else ("#4caf50" if is_centered_safe else "red")  # grey = no contact
        cursor_dot_size = 6
        self.cv.coords(self.cursor, px-cursor_dot_size, py-cursor_dot_size, px+cursor_dot_size, py+cursor_dot_size)
        self.cv.itemconfig(self.cursor, fill=color)

    def _generate_guide_lines(self, start_time, start_press):
        DURATION = getattr(variables, 'TEST_DURATION', 50.0)
        
        t_proj = np.linspace(0, DURATION, 200)
        
        if self.collection_mode == "deflating":
            # DOWNWARD SLOPE (Existing)
            RATE = variables.TARGET_DEFLATION_RATE # e.g., 3-5 mmHg/sec
            p_ideal = start_press - (RATE * t_proj)
            
            # Limits for graph
            self.ax.set_ylim(0, start_press + 20)
            
        else: # INFLATING
            # UPWARD SLOPE
            RATE = variables.TARGET_INFLATING_RATE
            # In inflating, start_press is low (~20), so we add to it
            p_ideal = variables.INFLATING_START_P + (RATE * t_proj)
            
            # Limits for graph (Expect high pressure)
            self.ax.set_ylim(0, 220) 

        self.guide_x = t_proj 
        self.guide_y_hi = p_ideal + variables.GUIDE_TOLERANCE
        self.guide_y_lo = p_ideal - variables.GUIDE_TOLERANCE
        
        self.line_target.set_data(t_proj, p_ideal)
        self.line_guide_hi.set_data(self.guide_x, self.guide_y_hi)
        self.line_guide_lo.set_data(self.guide_x, self.guide_y_lo)

        self.rec_start_time = start_time
        self.ax.set_xlim(0, DURATION)
        self.chart.draw_idle()

    def _load_user_list(self):
        """
        Reads data/01_participant_key.csv to create a list of users.
        Returns: A list of strings ["U001: John", "U002: Alice"]
        """
        user_display_list = []
        self.user_map = {} # Helper to get ID back from Name
        
        # We read the KEY file because it has the Names
        path = os.path.join(variables.DATA_FOLDER, "01_participant_key.csv")
        
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        # Get ID and Name (strip quotes if any)
                        uid = row.get("user_id", "Unknown").strip()
                        name = row.get("name_real", "Unknown").strip()
                        
                        # Create the display string
                        display_str = f"{uid}: {name}"
                        
                        user_display_list.append(display_str)
                        self.user_map[display_str] = uid
            except Exception as e:
                print(f"Error loading users: {e}")
        
        # Fallback if file is empty or missing
        if not user_display_list:
            display_str = "GUEST: Anonymous"
            user_display_list = [display_str]
            self.user_map[display_str] = "GUEST"
            
        return user_display_list
    
    def _save_reference_data(self):
        """Writes the manual cuff entry to a specific _ref.csv file matching the signal file."""
        # 1. Validate Inputs
        try:
            cuff_sys = int(self.entry_ref_sys.get())
            cuff_dia = int(self.entry_ref_dia.get())
            cuff_hr = int(self.entry_ref_hr.get() or 0)  # Default to 0 if empty

        except ValueError:
            self.lbl_save_status.config(text="Error: Enter numeric BP!", fg="red")
            return

        if not self.current_signal_filename:
            self.lbl_save_status.config(text="Error: No recording found!", fg="red")
            return

        # 2. Construct the Reference Filename
        # Signal Path: data/measurements/device_signals/U001_..._sig.csv
        # Target Path: data/measurements/reference_labels/U001_..._ref.csv
        
        # Get the base filename (e.g. U001_..._sig.csv)
        base_name = os.path.basename(self.current_signal_filename)
        
        # Replace _sig.csv with _ref.csv
        ref_name = base_name.replace("_sig.csv", "_ref.csv")
        
        # Build the full path
        ref_path = os.path.join(variables.DATA_FOLDER, "measurements", self.folder_ref, ref_name)

        # 3. Prepare Data
        user_text = self.var_selected_user.get()
        user_id = self.user_map.get(user_text, "UNKNOWN")
        activity = self.var_selected_activity.get()
        
        finger_sys = self.last_computed_bp.get("SP", 0)
        finger_dia = self.last_computed_bp.get("DP", 0)

        p1_z = self.physics.sensor_offsets[0]
        p2_z = self.physics.sensor_offsets[1]
        p3_z = self.physics.sensor_offsets[2]

        # 4. Write to the specific _ref.csv file
        try:
            with open(ref_path, 'w', newline='') as f:
                writer = csv.writer(f)
                
                # Header
                writer.writerow([
                    "user_id", "entry_id", "activity_type", 
                    "cuff_bp_sys", "cuff_bp_dia", "cuff_hr",
                    "finger_bp_sys", "finger_bp_dia",
                    "used_ratio_sys", "used_ratio_dia", "used_finger_area",
                    "p1_zero", "p2_zero", "p3_zero",
                    "measure_file_name", "timestamp"
                ])
                
                # Data Row
                writer.writerow([
                    user_id,
                    self.current_session_uuid,
                    activity,
                    cuff_sys,
                    cuff_dia,
                    cuff_hr,
                    f"{finger_sys:.1f}",
                    f"{finger_dia:.1f}",
                    f"{self.bp_algo.RATIO_SYS:.2f}",
                    f"{self.bp_algo.RATIO_DIA:.2f}",
                    f"{variables.FINGER_AREA_CM2:.2f}",
                    f"{p1_z:.1f}",
                    f"{p2_z:.1f}",
                    f"{p3_z:.1f}",
                    base_name,
                    datetime.now().isoformat()
                ])
                
            self.lbl_save_status.config(text="[✔] Ref Saved!", fg="green")
            print(f"[DATA] Reference saved to: {ref_path}")
            
            # Clear inputs
            self.entry_ref_sys.delete(0, tk.END)
            self.entry_ref_dia.delete(0, tk.END)
            self.entry_ref_hr.delete(0, tk.END)
            
        except Exception as e:
            self.lbl_save_status.config(text=f"Save Error: {e}", fg="red")
            print(f"Save Ref Error: {e}")

    def _ensure_mode_directories(self):
        """Creates the specific folders for the current mode."""
        base = os.path.join(variables.DATA_FOLDER, "measurements")
        
        path_sig = os.path.join(base, self.folder_sig)
        path_ref = os.path.join(base, self.folder_ref)
        
        os.makedirs(path_sig, exist_ok=True)
        os.makedirs(path_ref, exist_ok=True)
        print(f"[INIT] Using folders: {self.folder_sig} & {self.folder_ref}")

    def _update_realtime_graph(self):
        if not hasattr(self, 'last_plot_time'): self.last_plot_time = 0

        if time.time() - self.last_plot_time < 0.1: return
        self.last_plot_time = time.time()

        if not self.bp_algo.buffer_time: return

        t_rel = np.array(self.bp_algo.buffer_time) - self.rec_start_time
        p_val = self.bp_algo.buffer_pressure

        step = 5
        self.line_actual.set_data(t_rel[::step], p_val[::step])

        self.chart.draw_idle()

    def _update_gauge(self):
        self.cv_gauge.delete("all")
        w = self.cv_gauge.winfo_width()
        h = self.cv_gauge.winfo_height()
        if w < 10: return
        
        val = getattr(self, 'curr_press', 0.0)
        
        # CHANGE: Set Max Pressure to 280 so that 140 is exactly in the Middle (50%)
        max_p = 280 
        
        # Calculate bar height
        bar_h = (val / max_p) * h
        
        # --- DYNAMIC TARGET LOGIC ---
        if self.collection_mode == "inflating":
            target_p = variables.INFLATING_MAX_P
            # Color logic for Inflating: Blue (low) -> Yellow (close) -> Green (Good) -> Red (Too high)
            if val < target_p - 30: color = "#2196f3"     # Blue (Keep pushing)
            elif val < target_p: color = "#4caf50"        # Green (Good zone)
            else: color = "#f44336"                       # Red (Stop!)
            
            label_text = f"TARGET: {int(target_p)}"
            
        else: # DEFLATING
            target_p = variables.OCCLUSION_PRESSURE
            # Color logic for Deflating: Blue -> Yellow -> Red (You want to be ABOVE target to start)
            if val < variables.START_RECORDING_P: color = "#2196f3"
            elif val < target_p: color = "#ffeb3b"
            else: color = "#f44336"
            
            label_text = f"PRESS > {int(target_p)}"

        # Draw Bar (Bottom up)
        self.cv_gauge.create_rectangle(0, h - bar_h, w, h, fill=color, outline="")
        
        # Draw Target Line
        # (1 - ratio) because canvas Y=0 is at the top
        y_target = h - ((target_p / max_p) * h)
        
        self.cv_gauge.create_line(0, y_target, w, y_target, fill="#333", dash=(4,2), width=2)
        
        # Draw Text (Centered Horizontally on the line)
        self.cv_gauge.create_text(w/2, y_target - 15, text=label_text, fill="#333", font=("Arial", 10, "bold"))

    def _update_instructions(self, status):
        # 1. DEFLATING MESSAGES
        if self.collection_mode == "deflating":
            if status == "WAITING_FOR_PRESSURE":
                self.lbl_instr.config(text=f"1. PRESS HARD (>{variables.OCCLUSION_PRESSURE:g} mmHg).\nThen HOLD.", bg="#fff9c4", fg="#fbc02d")
            elif status == "ARMED_HOLD":
                self.lbl_instr.config(text="2. HOLD STEADY...\nNow SLOWLY relax your finger.", bg="#ffebee", fg="#d32f2f")
            elif status == "RECORDING":
                self.lbl_instr.config(text="3. RECORDING...\nKeep your RED line inside the BLUE dashed lines!", bg="#e8f5e9", fg="#2e7d32")

        # 2. INFLATING MESSAGES
        else:
            if status == "WAITING_FOR_PRESSURE":
                self.lbl_instr.config(text=f"1. READY.\nTouch lightly to start (Wait for >{variables.INFLATING_START_P:g} mmHg).", bg="#e3f2fd", fg="#0d47a1")
            elif status == "RECORDING":
                 self.lbl_instr.config(text="2. RAMP UP!\nSlowly INCREASE pressure following the guide.", bg="#e8f5e9", fg="#2e7d32")

    def start_tare_sequence(self):
        self.is_taring = True
        self.tare_buffer = []
        self.tare_end_time = time.time() + 10
        # Set initial text
        self.btn_tare.config(text="Taring... 10.0s", bg="#f57c00")
        
    def _finalize_tare(self):
        self.is_taring = False
        if self.tare_buffer:
            p1 = statistics.mean([x[0] for x in self.tare_buffer])
            p2 = statistics.mean([x[1] for x in self.tare_buffer])
            p3 = statistics.mean([x[2] for x in self.tare_buffer])
            self.physics.set_tare(p1, p2, p3)
        self.btn_tare.config(text="Tare / Zero (10s)", bg="#546e7a")

    def toggle_recording(self):
        if not self.recording_mode:
            self.data_queue.clear() # Clear any old data before starting
            self.bp_algo.reset() # Reset algorithm state

            # --- FULL GRAPH RESET (Replaces the partial reset) ---
            self.ax.clear()
            self.ax.set_xlabel("Time (s)")
            self.ax.set_ylabel("Pressure (mmHg)")
            self.ax.grid(True, alpha=0.3)
            
            self.line_actual, = self.ax.plot([], [], 'r-', linewidth=2, label='You')
            self.line_target, = self.ax.plot([], [], 'g:', linewidth=1.5, label='Target', alpha=0.8)
            self.line_guide_hi, = self.ax.plot([], [], '--', color='#8888ff', label='Guide')
            self.line_guide_lo, = self.ax.plot([], [], '--', color='#8888ff')
            
            
            if self.collection_mode == "deflating":
                self.dev_text = self.ax.text(0.98, 0.95, '', 
                                        transform=self.ax.transAxes, 
                                        verticalalignment='top', 
                                        horizontalalignment='right',
                                        fontsize=10, 
                                        fontfamily='monospace',
                                        bbox=dict(facecolor='white', alpha=0.7, edgecolor='none'))
            else:
                # CHANGED: 0.95 to 0.05
                self.dev_text = self.ax.text(0.98, 0.05, '', 
                                        transform=self.ax.transAxes, 
                                        verticalalignment='bottom', 
                                        horizontalalignment='right',
                                        fontsize=10, 
                                        fontfamily='monospace',
                                        bbox=dict(facecolor='white', alpha=0.7, edgecolor='none'))
            self.chart.draw()
            # -----------------------------------------------------
            # --- START RECORDING ---
            try:
                new_area = float(self.ent_area.get())
                new_sys = float(self.ent_sys_r.get())
                new_dia = float(self.ent_dia_r.get())
                # Apply to Engines
                variables.FINGER_AREA_CM2 = new_area # PhysicsEngine reads this global
                self.bp_algo.update_ratios(new_sys, new_dia)
                print(f"[SETTINGS] Updated Area: {new_area}, Sys: {new_sys}, Dia: {new_dia}")
            except ValueError:
                print("[ERROR] Invalid Tuning Parameters. Using defaults.")
            self.ax.legend_ = None
            self.line_actual.set_data([], []) 
            self.line_target.set_data([], []) 
            self.chart.draw()
            
            

            # Get User & Activity
            selected_text = self.var_selected_user.get()
            user_id = self.user_map.get(selected_text, "GUEST")
            activity_clean = self.var_selected_activity.get()
            
            # Generate ID & Filename
            self.current_session_uuid = uuid.uuid4().hex[:8] # <--- STORE THIS
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            filename = os.path.join(
                variables.DATA_FOLDER, "measurements", self.folder_sig, 
                f"{user_id}_{timestamp}_{activity_clean}_{self.collection_mode}_{self.current_session_uuid}_sig.csv"
            )
            self.current_signal_filename = filename
            
            # Reset UI Status
            self.lbl_save_status.config(text="") 
            self.last_computed_bp = {"SP": 0, "DP": 0}

            # Start Engine
            self.bp_algo.start_saving(filename, self.current_session_uuid)
            self.bp_algo.recording = True
            self.recording_mode = True
            
            # Update Buttons
            self.btn_record.config(text="STOP", bg="#d32f2f")
            
            # Reset Graphs
            self.line_actual.set_data([], []) 
            self.chart.draw()
            
        else:
            # --- STOP RECORDING ---
            self.finish_recording()

    def finish_recording(self):
        self.recording_mode = False
        self.bp_algo.recording = False
        
        # 1. Compute BP
        res = self.bp_algo.compute_bp()
        
        # 2. Check Errors
        if "error" in res:
            print(f"[APP] Measurement Failed: {res['error']}")
            self.bp_algo.stop_saving(discard=True) 
        else:
            self.bp_algo.stop_saving(discard=False)
            
            # --- STORE RESULTS FOR REFERENCE SAVE ---
            self.last_computed_bp["SP"] = res.get("SP", 0)
            self.last_computed_bp["DP"] = res.get("DP", 0)
            
            # Auto-focus the Systolic Entry box for quick typing
            self.entry_ref_sys.focus_set() 
        
        self.btn_record.config(text="START MEASUREMENT", bg="#2e7d32")
        self.lbl_instr.config(text="Measurement Done. Enter Cuff BP ->", bg="#e3f2fd", fg="#0d47a1")
        
        self._display_results(res)

    def _display_results(self, res):
        self.ax.clear()
        self.ax.legend_=None
        if "error" in res:
            self.lbl_result.config(text="Error")
            self.lbl_instr.config(text=f"Failed: {res['error']}", bg="#ffcdd2", fg="#c62828")
        else:
            sp, dp, map_val = int(res['SP']), int(res['DP']), int(res['MAP'])
            self.lbl_result.config(text=f"{sp} / {dp}")
            self.lbl_instr.config(text=f"MAP: {map_val} mmHg", bg="#e8f5e9", fg="#2e7d32")
            self.ax.scatter(res['raw_x'], res['raw_y'], color='gray', alpha=0.5, label='Beats')
            self.ax.plot(res['x_plot'], res['y_plot'], color='blue', linewidth=2, label='Fit')
            self.ax.axvline(map_val, color='green', linestyle='--', label='MAP')
            self.ax.axvline(sp, color='red', linestyle=':', label='SYS')
            self.ax.axvline(dp, color='orange', linestyle=':', label='DIA')
            self.ax.set_title("Oscillometric Envelope")
            self.ax.legend()
            self.ax.grid(True, alpha=0.3)
            self.ax.set_xlim(0, max(res['x_plot']) + 20)
        
        self.line_actual, = self.ax.plot([], [], 'r-', linewidth=2, label='You')
        self.line_target, = self.ax.plot([], [], 'g:', linewidth=1.5, label='Target', alpha=0.8)
        self.line_guide_hi, = self.ax.plot([], [], '--', color='#8888ff', label='Guide')
        self.line_guide_lo, = self.ax.plot([], [], '--', color='#8888ff')

        # RE-INITIALIZE the overlay text
        # RE-INITIALIZE the overlay text
        if self.collection_mode == "deflating":
            self.dev_text = self.ax.text(0.98, 0.95, '', 
                                     transform=self.ax.transAxes, 
                                     verticalalignment='top', 
                                     horizontalalignment='right',
                                     fontsize=10, 
                                     fontfamily='monospace',
                                     bbox=dict(facecolor='white', alpha=0.7, edgecolor='none'))
        else:
            # CHANGED: 0.95 to 0.05, and 'top' to 'bottom'
            self.dev_text = self.ax.text(0.98, 0.05, '', 
                                     transform=self.ax.transAxes, 
                                     verticalalignment='bottom', 
                                     horizontalalignment='right',
                                     fontsize=10, 
                                     fontfamily='monospace',
                                     bbox=dict(facecolor='white', alpha=0.7, edgecolor='none'))
        
        self.chart.draw()

    def on_close(self):
        self.running = False
        if self.serial_port: self.serial_port.close()
        self.destroy()