import pandas as pd
import numpy as np
import os
import glob

# =========================
# Configuration
# =========================
import argparse as _argparse
_dev = _argparse.ArgumentParser(add_help=False)
_dev.add_argument("--device", default="dev1", help="device name under ./weights/ (default: dev1)")
DEVICE, _REST = _dev.parse_known_args()
if _REST:
    _dev.error(f"unknown arguments {_REST}; usage: python %s [--device NAME]" % __file__.split("/")[-1].split("\\")[-1])
BASE_RECORDS_DIR = f"weights/{DEVICE.device}_cop_performance"
ACTUAL_WEIGHT_G = 200.0

def analyze_folder(folder_path):
    cal_name = os.path.basename(folder_path).replace("_", " ")
    # Filter: Only take files that are actual recordings (exclude summary/analysis)
    files = [f for f in glob.glob(os.path.join(folder_path, "*.csv")) 
             if "summary" not in f and "analysis" not in f]
    
    if not files: return None

    all_data = []
    for f in files:
        try:
            df = pd.read_csv(f)
            pos = df['Position'].iloc[0]

            # Robust Column Detection
            ox_col = 'deviation_ox' if 'deviation_ox' in df.columns else 'center_deviation_ox'
            oy_col = 'deviation_oy' if 'deviation_oy' in df.columns else 'center_deviation_oy'

            all_data.append({
                'Position': pos, 
                # Normalised (dimensionless) centering index, as in software/core/PhysicsEngine.py
                'OX_index': df[ox_col].mean(), 
                'OY_index': df[oy_col].mean(), 
                'Predicted_Mass_g': df['predicted_mass'].mean()
            })
        except: continue

    
    if not all_data: return None
    
    summary_df = pd.DataFrame(all_data).groupby('Position').mean().reset_index()
    summary_df['MAE_g'] = np.abs(summary_df['Predicted_Mass_g'] - ACTUAL_WEIGHT_G)

    order = ["N", "NE", "E", "SE", "S", "SW", "W", "NW", "Center"]
    summary_df['Sort_Order'] = summary_df['Position'].apply(lambda x: order.index(x) if x in order else 99)
    summary_df = summary_df.sort_values('Sort_Order').drop('Sort_Order', axis=1)

    # Print Table
    print(f"\n" + "="*64)
    print(f"{'PERFORMANCE REPORT: ' + cal_name:^64}")
    print(f"{'(Reference mass: ' + str(ACTUAL_WEIGHT_G) + ' g)':^64}")
    print("="*64)
    print(f"{'Pos':<8} | {'OX index':>9} | {'OY index':>9} | {'Mass (g)':>10} | {'MAE (g)':>8}")
    print("-" * 64)
    for _, row in summary_df.iterrows():
        print(f"{row['Position']:<8} | {row['OX_index']:>9.3f} | {row['OY_index']:>9.3f} | {row['Predicted_Mass_g']:>10.2f} | {row['MAE_g']:>8.2f}")
    
    avg_mae_g = summary_df['MAE_g'].mean()
    print("-" * 64)
    print(f"{'OVERALL AVERAGE':<30} | {'MAE: ' + f'{avg_mae_g:.2f} g':>12}")
    
    save_path = os.path.join(folder_path, "performance_summary.csv")
    summary_df.to_csv(save_path, index=False)
    
    return {'Method': cal_name, 'MAE_g': avg_mae_g}

def main():
    if not os.path.exists(BASE_RECORDS_DIR):
        print(f"Directory {BASE_RECORDS_DIR} not found.")
        return
        
    subfolders = [os.path.join(BASE_RECORDS_DIR, d) for d in os.listdir(BASE_RECORDS_DIR) if os.path.isdir(os.path.join(BASE_RECORDS_DIR, d))]
    
    master_summary = []
    if not subfolders:
        res = analyze_folder(BASE_RECORDS_DIR)
        if res: master_summary.append(res)
    else:
        for folder in sorted(subfolders):
            res = analyze_folder(folder)
            if res: master_summary.append(res)

    if master_summary:
        print("\n\n" + "#"*60)
        print(f"{'FINAL MODEL RANKING (POS. INVARIANCE)':^60}")
        print("#"*60)
        df_rank = pd.DataFrame(master_summary).sort_values('MAE_g')
        print(df_rank.to_string(index=False))
        print("#"*60)

if __name__ == "__main__":
    main()
