import csv
import os
import uuid
from datetime import datetime

# --- CONFIGURATION ---
DATA_DIR = "data_200hz"
KEY_FILE = os.path.join(DATA_DIR, "01_participant_key.csv")
META_FILE = os.path.join(DATA_DIR, "02_metadata.csv")

def ensure_directories():
    """Creates the data folder structure if it doesn't exist."""
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        print(f"[+] Created directory: {DATA_DIR}")
    
    # Create measurements folders
    meas_path = os.path.join(DATA_DIR, "measurements")
    os.makedirs(os.path.join(meas_path, "reference_labels_inflating"), exist_ok=True)
    os.makedirs(os.path.join(meas_path, "device_signals_inflating"), exist_ok=True)
    os.makedirs(os.path.join(meas_path, "reference_labels_deflating"), exist_ok=True)
    os.makedirs(os.path.join(meas_path, "device_signals_deflating"), exist_ok=True)

    # Initialize Confidential Key File
    if not os.path.exists(KEY_FILE):
        with open(KEY_FILE, 'w', newline='') as f:
            # QUOTE_NONNUMERIC ensures strings are quoted, numbers are not
            writer = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC)
            writer.writerow(["name_real", "email", "user_id", "date_registered"])

    # Initialize Metadata File
    if not os.path.exists(META_FILE):
        with open(META_FILE, 'w', newline='') as f:
            writer = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC)
            writer.writerow([
                "user_id", "age", "gender", "height_cm", "weight_kg", 
                "skin_tone_1_6", "finger_size_mm", 
                "hypertension", "smoker", "notes"
            ])

def generate_next_id():
    """Reads existing IDs and generates U001, U002, etc."""
    if not os.path.exists(KEY_FILE):
        return "U001"
    
    with open(KEY_FILE, 'r') as f:
        # csv.reader handles the quotes automatically when reading back
        reader = csv.reader(f)
        data = list(reader)
        if len(data) <= 1: # Only header exists
            return "U001"
        
        last_entry = data[-1]
        try:
            # Index 2 is user_id
            last_id = last_entry[2] 
            num = int(last_id[1:])
            new_num = num + 1
            return f"U{new_num:03d}"
        except (ValueError, IndexError):
            return f"U{uuid.uuid4().hex[:6]}" # Fallback

def get_input(prompt, type_func=str, valid_range=None, allow_empty=False):
    """Helper to get clean user input."""
    while True:
        val = input(prompt + ": ")
        
        if allow_empty and val.strip() == "":
            return ""

        try:
            val = type_func(val)
            if valid_range and (val < valid_range[0] or val > valid_range[1]):
                print(f"Please enter a value between {valid_range[0]} and {valid_range[1]}")
                continue
            return val
        except ValueError:
            print("Invalid format. Please try again.")

def register():
    ensure_directories()
    
    print("--- NEW PARTICIPANT REGISTRATION ---")
    
    # 1. Confidential Data (Strings)
    name = get_input("Enter Participant Name", allow_empty=True)
    email = get_input("Enter Email", allow_empty=True)
    
    # Generate ID
    new_id = generate_next_id()
    print(f"\nASSIGNED ID: {new_id}")
    print("------------------------------------")
    
    # 2. Physical Data (Numbers)
    age = get_input("Age", int, (10, 100))
    gender = get_input("Gender (0=F, 1=M)", int, (0, 1))
    height = get_input("Height (cm)", float, (100, 250))
    weight = get_input("Weight (kg)", float, (30, 200))
    skin = get_input("Skin Tone (Fitzpatrick 1-6)", int, (1, 6))
    finger = get_input("Finger Thickness (mm)", float, (5, 30))
    
    print("\n--- Medical Context (0=No, 1=Yes) ---")
    hyper = get_input("Hypertension Diagnosis? (0/1)", int, (0, 1))
    smoke = get_input("Smoker? (0/1)", int, (0, 1))
    
    # Notes (String)
    notes = get_input("Any notes (e.g., cold hands)?", allow_empty=True)

    # SAVE TO CONFIDENTIAL KEY FILE
    with open(KEY_FILE, 'a', newline='') as f:
        # QUOTE_NONNUMERIC puts quotes around "Name", "Email", "ID", "Date"
        writer = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC)
        writer.writerow([name, email, new_id, datetime.now().isoformat()])

    # SAVE TO ANONYMIZED METADATA FILE
    with open(META_FILE, 'a', newline='') as f:
        # QUOTE_NONNUMERIC puts quotes around "ID" and "Notes"
        # It leaves Age, Height, Weight as raw numbers (safe for ML)
        writer = csv.writer(f, quoting=csv.QUOTE_NONNUMERIC)
        writer.writerow([
            new_id, age, gender, height, weight, 
            skin, finger, hyper, smoke, notes
        ])

    print(f"\n[SUCCESS] User {name} registered as {new_id}.")
    print(f"Confidential info saved to {KEY_FILE}")
    print(f"Metadata saved to {META_FILE}")

if __name__ == "__main__":
    register()