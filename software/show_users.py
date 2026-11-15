import csv
import os

# --- CONFIGURATION ---
DATA_DIR = "data"
KEY_FILE = os.path.join(DATA_DIR, "01_participant_key.csv")
META_FILE = os.path.join(DATA_DIR, "02_metadata.csv")
SIGNALS_DIR = os.path.join(DATA_DIR, "measurements", "device_signals")

def get_record_counts():
    """
    Scans the device_signals folder.
    Filenames are formatted like: U001_20260122_a1b2_sig.csv
    We split by '_' and take the first part (U001) to count.
    """
    counts = {}
    
    if not os.path.exists(SIGNALS_DIR):
        return counts
        
    for filename in os.listdir(SIGNALS_DIR):
        # Filter only for signal files
        if filename.endswith("_sig.csv"):
            try:
                # Extract user_id (everything before the first underscore)
                user_id = filename.split('_')[0]
                counts[user_id] = counts.get(user_id, 0) + 1
            except IndexError:
                continue # Skip files that don't match pattern
                
    return counts

def load_metadata():
    """Loads age, gender, etc. into a dictionary keyed by user_id."""
    meta_data = {}
    if not os.path.exists(META_FILE):
        return meta_data

    with open(META_FILE, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Store the whole row dict, keyed by user_id
            # DictReader automatically handles the quotes we added earlier
            meta_data[row['user_id']] = row
    return meta_data

def show_all():
    if not os.path.exists(KEY_FILE):
        print(f"[!] No user database found at {KEY_FILE}")
        return

    # 1. Load helper data (Counts + Physical Stats)
    counts = get_record_counts()
    metadata = load_metadata()

    print("\n" + "="*145)
    print(f"{'REGISTERED PARTICIPANTS & DATA STATUS':^145}")
    print("="*145)
    
    # Define Column Widths
    # ID(6) | Recs(6)| Name(22) | Email(25) | Age(4) | Gen(3) | Ht(5) | Wt(5) | Skin(4) | Fing(4) | Hyp(3) | Smk(3) | Notes(15)
    header_fmt = "{:<6} | {:<6} | {:<22} | {:<25} | {:<4} | {:<3} | {:<5} | {:<5} | {:<4} | {:<4} | {:<3} | {:<3} | {:<15}"
    
    print(header_fmt.format(
        "ID", "Recs", "Name", "Email", "Age", "Gen", "Ht", "Wt", "Skin", "Fing", "Hyp", "Smk", "Notes"
    ))
    print("-" * 145)

    # 2. Read Confidential Key File
    with open(KEY_FILE, 'r') as f:
        reader = csv.DictReader(f)
        
        for key_row in reader:
            uid = key_row.get('user_id', '???')
            name = key_row.get('name_real', '')
            email = key_row.get('email', '')
            
            # GET THE COUNT (The key part you asked for)
            num_records = counts.get(uid, 0)
            
            # Get physical data (default to '-' if missing)
            user_meta = metadata.get(uid, {})
            
            # Format row safely
            print(header_fmt.format(
                uid,
                str(num_records),  # <--- THIS IS THE COUNT
                name[:22],         # Truncate strictly for display
                email[:25],
                user_meta.get('age', '-'),
                "M" if user_meta.get('gender') == '1' else "F" if user_meta.get('gender') == '0' else '-',
                user_meta.get('height_cm', '-'),
                user_meta.get('weight_kg', '-'),
                user_meta.get('skin_tone_1_6', '-'),
                user_meta.get('finger_size_mm', '-'),
                user_meta.get('hypertension', '-'),
                user_meta.get('smoker', '-'),
                user_meta.get('notes', '')[:15]
            ))

    print("-" * 145)
    print(f"Total Users: {len(metadata)}")
    print(f"Total Recordings: {sum(counts.values())}")
    print("=" * 145 + "\n")

if __name__ == "__main__":
    show_all()