import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os
import glob
import argparse

# =========================
# Configuration
# =========================
import argparse as _argparse
_dev = _argparse.ArgumentParser(add_help=False)
_dev.add_argument("--device", default="dev1", help="device name under ./weights/ (default: dev1)")
DEVICE, _REST = _dev.parse_known_args()
BASE_RECORDS_DIR = f"weights/{DEVICE.device}_cop_performance"
VIS_SCALE = 45.0
ACTUAL_WEIGHT_G = 200.0

COORD_MAP = {
    "N": (0, 1.2), "NE": (0.8, 0.8), "E": (1.2, 0), "SE": (0.8, -1.2),
    "S": (0, -1.5), "SW": (-0.8, -1.2), "W": (-1.2, 0), "NW": (-0.8, 0.8),
    "Center": (0, 0)
}

def get_folder_data(folder_path):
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
    return pd.DataFrame(all_data).groupby('pos').mean().reset_index() if all_data else None

DISPLAY_NAMES = {"Linear_Independent": "Ordinary Least Squares (OLS)", "Hybrid": "Hybrid (Ridge + Quadratic)"}

def plot_primary_comparison(target_models=("Linear_Ridge", "Hybrid"), out_name="primary_model_comparison.png"):
    # Models to compare (sub-folders of BASE_RECORDS_DIR)
    available_folders = []
    for m in target_models:
        path = os.path.join(BASE_RECORDS_DIR, m)
        if os.path.exists(path):
            available_folders.append(path)

    if not available_folders:
        print("Required folders (Linear_Ridge or Hybrid) not found.")
        return

    n_plots = len(available_folders)
    fig, axes = plt.subplots(1, n_plots, figsize=(n_plots * 10, 10))
    if n_plots == 1: axes = [axes]
    sns.set_style("white")

    for i, folder in enumerate(available_folders):
        ax = axes[i]
        cal_name = DISPLAY_NAMES.get(os.path.basename(folder), os.path.basename(folder).replace("_", " "))
        res_df = get_folder_data(folder)
        
        if res_df is None:
            ax.text(0.5, 0.5, f"No Data for {cal_name}", ha='center', fontsize=14)
            continue

        # Calculate Overall MAE for this method
        overall_mae = np.mean(np.abs(res_df['mass'] - ACTUAL_WEIGHT_G))

        # Draw Rings
        ring_radii = [50/VIS_SCALE, 100/VIS_SCALE, 150/VIS_SCALE]
        for r in ring_radii:
            ax.add_patch(plt.Circle((0, 0), r, color='#f0f0f0', fill=False, linewidth=1.5, zorder=1))

        # Plot Target Grid
        for name, (ox, oy) in COORD_MAP.items():
            ax.scatter(ox, oy, marker='o', s=200, facecolors='none', edgecolors='#bdc3c7', alpha=0.5, linewidth=2, zorder=2)
            ax.text(ox, oy - 0.2, name, ha='center', va='top', fontsize=12, color='#7f8c8d', fontweight='bold')

        # Plot Experimental Data
        palette = sns.color_palette("husl", len(res_df))
        for idx, row in res_df.iterrows():
            ax.scatter(row['ox'], row['oy'], s=450, color=palette[idx], edgecolors='white', linewidth=2, zorder=5)
            # Annotate mass values on plot
            ax.text(row['ox'] + 0.12, row['oy'] + 0.12, f"{row['mass']:.1f}g", fontsize=11, fontweight='bold', 
                     bbox=dict(facecolor='white', alpha=0.8, edgecolor='none', pad=1))

        ax.axhline(0, color='#2c3e50', linewidth=1.2, alpha=0.3, zorder=0)
        ax.axvline(0, color='#2c3e50', linewidth=1.2, alpha=0.3, zorder=0)
        ax.set_title(f"{cal_name}\n(Mean MAE: {overall_mae:.2f}g)", fontsize=22, fontweight='bold', pad=20)
        ax.axis('equal'); ax.set_xlim(-3.0, 3.0); ax.set_ylim(-3.5, 3.0)
        # Points are the measured centering index (dimensionless, see software/core/PhysicsEngine.py), not millimetres
        ax.set_xlabel("X centering index (normalized)", fontsize=14); ax.set_ylabel("Y centering index (normalized)", fontsize=14)
        
        # Legend removed as requested

    titles = [DISPLAY_NAMES.get(m, m.replace("_", " ")) for m in target_models]
    plt.suptitle(f"200 g at nine positions: {' vs '.join(titles)}", fontsize=24, fontweight='bold', y=1.08)
    plt.tight_layout()
    
    save_path = os.path.join(BASE_RECORDS_DIR, out_name)
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    print(f"\n[SUCCESS] Primary comparison plot saved to: {save_path}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Nine-position test: compare calibration models.")
    ap.add_argument("--device", default="dev1", help="device name under ./weights/ (default: dev1)")
    ap.add_argument("--models", nargs="+", default=["Linear_Ridge", "Hybrid"],
                    help="sub-folders of weights/<device>_cop_performance; the article figure uses: Linear_Independent Hybrid")
    ap.add_argument("--out", default="primary_model_comparison.png")
    args = ap.parse_args()
    plot_primary_comparison(args.models, args.out)
