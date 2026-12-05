import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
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
VIS_SCALE = 45.0
ACTUAL_WEIGHT_G = 200.0

COORD_MAP = {
    "N": (0, 1.2), "NE": (0.8, 0.8), "E": (1.2, 0), "SE": (0.8, -1.2),
    "S": (0, -1.5), "SW": (-0.8, -1.2), "W": (-1.2, 0), "NW": (-0.8, 0.8),
    "Center": (0, 0)
}

def get_folder_metrics(folder_path):
    files = [f for f in glob.glob(os.path.join(folder_path, "*.csv")) 
             if "summary" not in f and "analysis" not in f]
    if not files: return None
    
    all_data = []
    for f in files:
        try:
            df = pd.read_csv(f)
            pos = df['Position'].iloc[0]
            ox_col = 'deviation_ox' if 'deviation_ox' in df.columns else 'center_deviation_ox'
            oy_col = 'deviation_oy' if 'deviation_oy' in df.columns else 'center_deviation_oy'
            all_data.append({
                'pos': pos,
                'ox': df[ox_col].mean(),
                'oy': df[oy_col].mean(),
                'mass': df['predicted_mass'].mean()
            })
        except: continue
    
    if not all_data: return None
    res_df = pd.DataFrame(all_data).groupby('pos').mean().reset_index()
    mae = np.mean(np.abs(res_df['mass'] - ACTUAL_WEIGHT_G))
    return res_df, mae

def plot_best_three_others():
    if not os.path.exists(BASE_RECORDS_DIR):
        print(f"Error: {BASE_RECORDS_DIR} not found.")
        return

    # 1. Identify and Analyze models
    subfolders = [os.path.join(BASE_RECORDS_DIR, d) for d in os.listdir(BASE_RECORDS_DIR) 
                  if os.path.isdir(os.path.join(BASE_RECORDS_DIR, d))]
    
    # Exclude primary models
    candidates = []
    for folder in subfolders:
        name = os.path.basename(folder)
        if name not in ["Hybrid", "Linear_Ridge"]:
            data = get_folder_metrics(folder)
            if data:
                res_df, mae = data
                candidates.append({'name': name, 'folder': folder, 'df': res_df, 'mae': mae})

    # Sort by MAE and pick top 3
    candidates = sorted(candidates, key=lambda x: x['mae'])[:3]
    n_plots = len(candidates)
    
    if n_plots == 0:
        print("No other model data found.")
        return

    # 2. Plotting (One row)
    fig, axes = plt.subplots(1, n_plots, figsize=(n_plots * 8, 8))
    if n_plots == 1: axes = [axes]
    sns.set_style("white")

    for i, model in enumerate(candidates):
        ax = axes[i]
        cal_name = model['name'].replace("_", " ")
        res_df = model['df']
        
        # Draw Rings
        ring_radii = [50/VIS_SCALE, 100/VIS_SCALE, 150/VIS_SCALE]
        for r in ring_radii:
            ax.add_patch(plt.Circle((0, 0), r, color='#f0f0f0', fill=False, linewidth=1.2, zorder=1))

        # Plot Target Grid
        for name, (ox, oy) in COORD_MAP.items():
            ax.scatter(ox, oy, marker='o', s=100, facecolors='none', edgecolors='#bdc3c7', alpha=0.4, zorder=2)
            ax.text(ox, oy - 0.15, name, ha='center', va='top', fontsize=8, color='#7f8c8d')

        # Plot Experimental Data
        palette = sns.color_palette("husl", len(res_df))
        for idx, row in res_df.iterrows():
            ax.scatter(row['ox'], row['oy'], s=250, color=palette[idx], edgecolors='white', linewidth=1.5, zorder=5)
            ax.text(row['ox'] + 0.1, row['oy'] + 0.1, f"{row['mass']:.1f}g", fontsize=9, fontweight='bold', bbox=dict(facecolor='white', alpha=0.7, edgecolor='none', pad=0.5))

        ax.axhline(0, color='#2c3e50', linewidth=1, alpha=0.2, zorder=0)
        ax.axvline(0, color='#2c3e50', linewidth=1, alpha=0.2, zorder=0)
        ax.set_title(f"{cal_name}\n(Overall MAE: {model['mae']:.2f}g)", fontsize=18, fontweight='bold', pad=15)
        ax.axis('equal'); ax.set_xlim(-2.5, 2.5); ax.set_ylim(-3, 2.5)
        ax.set_xlabel("X centering index (normalized)"); ax.set_ylabel("Y centering index (normalized)")

    plt.suptitle("Secondary Calibration Comparison: Top 3 Alternatives", fontsize=22, fontweight='bold', y=1.05)
    plt.tight_layout()
    
    save_path = os.path.join(BASE_RECORDS_DIR, "secondary_models_comparison.png")
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    print(f"\n[SUCCESS] Top 3 comparison plot saved to: {save_path}")

if __name__ == "__main__":
    plot_best_three_others()
