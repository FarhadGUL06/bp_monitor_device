import tkinter as tk
from tkinter import ttk
import csv
import os
from datetime import datetime

# --- CONFIGURATION ---
DATA_DIR = "data_200hz"
KEY_FILE = os.path.join(DATA_DIR, "01_participant_key.csv")
OUTPUT_FILE = os.path.join(DATA_DIR, "03_cuff_left_right_log.csv")

class CuffCalibrationApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cuff Calibration (Left vs Right)")
        self.geometry("600x450") # Widened slightly for extra inputs
        self.configure(bg="#f0f2f5")
        
        self.user_map = {}
        self.ensure_directories()
        self.user_list = self.load_users()
        
        self._init_ui()

    def ensure_directories(self):
        if not os.path.exists(DATA_DIR):
            os.makedirs(DATA_DIR)

    def load_users(self):
        """Reads the participant key file to populate dropdown."""
        display_list = []
        if os.path.exists(KEY_FILE):
            try:
                with open(KEY_FILE, 'r') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        uid = row.get("user_id", "Unknown").strip()
                        name = row.get("name_real", "Unknown").strip()
                        display_str = f"{uid}: {name}"
                        display_list.append(display_str)
                        self.user_map[display_str] = uid
            except Exception as e:
                print(f"Error loading users: {e}")
        
        if not display_list:
            display_list = ["No Users Found"]
            self.user_map["No Users Found"] = ""
            
        return display_list

    def _init_ui(self):
        # Header
        header = tk.Frame(self, bg="#37474f", height=60)
        header.pack(fill="x")
        tk.Label(header, text="Bilateral Cuff Calibration", bg="#37474f", fg="white", 
                 font=("Helvetica", 16, "bold")).pack(pady=15)

        container = tk.Frame(self, bg="#f0f2f5")
        container.pack(fill="both", expand=True, padx=20, pady=20)

        # 1. User Selection
        lbl_frame = tk.LabelFrame(container, text="Select Participant", bg="white", font=("Arial", 10, "bold"))
        lbl_frame.pack(fill="x", pady=5)
        
        self.var_user = tk.StringVar(value=self.user_list[0])
        self.combo_user = ttk.Combobox(lbl_frame, textvariable=self.var_user, values=self.user_list, state="readonly")
        self.combo_user.pack(fill="x", padx=10, pady=15)

        # 2. Left Arm Inputs
        left_frame = tk.LabelFrame(container, text="LEFT Arm (Reference)", bg="white", fg="#1565c0", font=("Arial", 10, "bold"))
        left_frame.pack(fill="x", pady=10)

        f_l = tk.Frame(left_frame, bg="white")
        f_l.pack(pady=10)
        
        tk.Label(f_l, text="SYS:", bg="white").pack(side="left", padx=5)
        self.entry_left_sys = tk.Entry(f_l, width=6, bg="#e3f2fd", justify="center")
        self.entry_left_sys.pack(side="left", padx=5)
        
        tk.Label(f_l, text="DIA:", bg="white").pack(side="left", padx=5)
        self.entry_left_dia = tk.Entry(f_l, width=6, bg="#e3f2fd", justify="center")
        self.entry_left_dia.pack(side="left", padx=5)

        tk.Label(f_l, text="HR:", bg="white").pack(side="left", padx=5)
        self.entry_left_hr = tk.Entry(f_l, width=6, bg="#e3f2fd", justify="center")
        self.entry_left_hr.pack(side="left", padx=5)

        # 3. Right Arm Inputs
        right_frame = tk.LabelFrame(container, text="RIGHT Arm (Device Side)", bg="white", fg="#2e7d32", font=("Arial", 10, "bold"))
        right_frame.pack(fill="x", pady=10)

        f_r = tk.Frame(right_frame, bg="white")
        f_r.pack(pady=10)
        
        tk.Label(f_r, text="SYS:", bg="white").pack(side="left", padx=5)
        self.entry_right_sys = tk.Entry(f_r, width=6, bg="#e8f5e9", justify="center")
        self.entry_right_sys.pack(side="left", padx=5)
        
        tk.Label(f_r, text="DIA:", bg="white").pack(side="left", padx=5)
        self.entry_right_dia = tk.Entry(f_r, width=6, bg="#e8f5e9", justify="center")
        self.entry_right_dia.pack(side="left", padx=5)

        tk.Label(f_r, text="HR:", bg="white").pack(side="left", padx=5)
        self.entry_right_hr = tk.Entry(f_r, width=6, bg="#e8f5e9", justify="center")
        self.entry_right_hr.pack(side="left", padx=5)

        # 4. Save Button
        self.btn_save = tk.Button(container, text="SAVE ENTRY", bg="#00838f", fg="white", 
                                  font=("Arial", 12, "bold"), height=2, command=self.save_data)
        self.btn_save.pack(fill="x", pady=20)

        # Status Bar
        self.lbl_status = tk.Label(self, text="Ready. Please take simultaneous measurements.", 
                                   bg="#eceff1", fg="#455a64", anchor="w", padx=10)
        self.lbl_status.pack(side="bottom", fill="x")

    def save_data(self):
        # 1. Get User ID
        user_text = self.var_user.get()
        user_id = self.user_map.get(user_text, "")
        
        if not user_id:
            self.lbl_status.config(text="Error: Please select a valid user.", fg="red")
            return

        # 2. Get & Validate Numbers
        try:
            l_sys = int(self.entry_left_sys.get())
            l_dia = int(self.entry_left_dia.get())
            l_hr  = int(self.entry_left_hr.get())
            r_sys = int(self.entry_right_sys.get())
            r_dia = int(self.entry_right_dia.get())
            r_hr  = int(self.entry_right_hr.get())
        except ValueError:
            self.lbl_status.config(text="Error: Please enter numeric BP and HR values.", fg="red")
            return

        # 3. Write to CSV
        file_exists = os.path.exists(OUTPUT_FILE)
        timestamp = datetime.now().isoformat()
        
        try:
            with open(OUTPUT_FILE, 'a', newline='') as f:
                writer = csv.writer(f)
                
                # Write Header if file is new
                if not file_exists:
                    writer.writerow([
                        "user_id", "cuff_bp_sys_left", "cuff_bp_dia_left", "cuff_hr_left",
                        "cuff_bp_sys_right", "cuff_bp_dia_right", "cuff_hr_right", "timestamp"
                    ])
                
                # Write Data
                writer.writerow([user_id, l_sys, l_dia, l_hr, r_sys, r_dia, r_hr, timestamp])
            
            # 4. Feedback & Reset
            self.lbl_status.config(text=f"Saved: {user_id} | L:{l_sys}/{l_dia} ({l_hr}bpm) R:{r_sys}/{r_dia} ({r_hr}bpm)", fg="green")
            
            # Clear inputs for next reading
            self.entry_left_sys.delete(0, tk.END)
            self.entry_left_dia.delete(0, tk.END)
            self.entry_left_hr.delete(0, tk.END)
            self.entry_right_sys.delete(0, tk.END)
            self.entry_right_dia.delete(0, tk.END)
            self.entry_right_hr.delete(0, tk.END)
            self.entry_left_sys.focus() # Move cursor back to start
            
        except Exception as e:
            self.lbl_status.config(text=f"Write Error: {e}", fg="red")

if __name__ == "__main__":
    app = CuffCalibrationApp()
    app.mainloop()