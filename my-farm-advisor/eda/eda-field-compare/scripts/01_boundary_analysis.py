#!/usr/bin/env python3
"""
01_boundary_analysis.py - Field boundary EDA

Analyzes field size distributions and shape complexity across growers.

Outputs:
  - boundary_size_distribution.png  (Histogram + KDE of field sizes)
  - boundary_shape_complexity.png   (Box plot of perimeter/area ratio)
  - boundary_stats.csv              (Per-field area and complexity stats)
"""

import json
import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# Consistent styling
plt.rcParams['figure.dpi'] = 150
plt.rcParams['savefig.dpi'] = 150
sns.set_style('whitegrid')

# Color scheme
GROWER_COLORS = {
    'il-grower': '#1f77b4',   # blue
    'ia-grower': '#ff7f0e',   # orange
    'ne-grower': '#2ca02c',   # green
}

GROWER_LABELS = {
    'il-grower': 'Illinois',
    'ia-grower': 'Iowa',
    'ne-grower': 'Nebraska',
}

DATA_ROOT = Path(os.environ.get('DATA_PIPELINE_DATA_ROOT',
                                 '/home/coder/my-farm-advisor-runtime/data-pipeline'))
OUTPUT_DIR = DATA_ROOT / 'eda' / 'eda-field-compare' / 'output'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_boundaries(grower_slug: str, farm_slug: str) -> pd.DataFrame:
    """Load field boundaries and compute geometry stats."""
    boundary_path = (DATA_ROOT / 'growers' / grower_slug / 'farms' / farm_slug /
                     'boundary' / 'field_boundaries.geojson')

    with open(boundary_path) as f:
        geojson = json.load(f)

    records = []
    for feat in geojson.get('features', []):
        props = feat['properties']
        geom = feat['geometry']

        area = props.get('area_acres', 0)
        field_id = props.get('field_id', 'unknown')

        # Compute perimeter/area ratio as shape complexity proxy
        if geom['type'] == 'Polygon':
            coords = geom['coordinates'][0]  # exterior ring
            perimeter = 0
            for i in range(len(coords) - 1):
                lon1, lat1 = coords[i]
                lon2, lat2 = coords[i + 1]
                # Approximate degrees to meters at mid-latitude
                dx = (lon2 - lon1) * 111320 * np.cos(np.radians((lat1 + lat2) / 2))
                dy = (lat2 - lat1) * 110540
                perimeter += np.sqrt(dx**2 + dy**2)

            # Convert area to m² (approximate: 1 acre = 4046.86 m²)
            area_m2 = area * 4046.86
            complexity = perimeter / np.sqrt(area_m2) if area_m2 > 0 else 0
        else:
            complexity = np.nan

        records.append({
            'field_id': field_id,
            'grower': grower_slug,
            'area_acres': area,
            'complexity': complexity,
        })

    return pd.DataFrame(records)


def main():
    print("=" * 60)
    print("01: Boundary Analysis")
    print("=" * 60)

    growers = [
        ('il-grower', 'il-grower-illinois'),
        ('ia-grower', 'ia-grower-iowa'),
        ('ne-grower', 'ne-grower-nebraska'),
    ]

    all_data = []
    for grower, farm in growers:
        df = load_boundaries(grower, farm)
        all_data.append(df)
        print(f"  {GROWER_LABELS[grower]}: {len(df)} fields, "
              f"mean area={df['area_acres'].mean():.2f} acres")

    df_all = pd.concat(all_data, ignore_index=True)

    # Save stats
    stats_path = OUTPUT_DIR / 'boundary_stats.csv'
    df_all.to_csv(stats_path, index=False)
    print(f"\n  Saved: {stats_path}")

    # --- Plot 1: Size Distribution (Histogram + KDE) ---
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Histogram
    ax = axes[0]
    for grower in df_all['grower'].unique():
        subset = df_all[df_all['grower'] == grower]
        ax.hist(subset['area_acres'], bins=8, alpha=0.6,
                color=GROWER_COLORS[grower], label=GROWER_LABELS[grower],
                edgecolor='black', linewidth=0.5)
    ax.set_xlabel('Field Size (acres)')
    ax.set_ylabel('Count')
    ax.set_title('Field Size Distribution by Grower')
    ax.legend()

    # KDE
    ax = axes[1]
    for grower in df_all['grower'].unique():
        subset = df_all[df_all['grower'] == grower]
        if len(subset) > 1:
            sns.kdeplot(data=subset, x='area_acres', ax=ax,
                       color=GROWER_COLORS[grower], label=GROWER_LABELS[grower],
                       fill=True, alpha=0.3)
    ax.set_xlabel('Field Size (acres)')
    ax.set_ylabel('Density')
    ax.set_title('Field Size Density (KDE)')
    ax.legend()

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'boundary_size_distribution.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # --- Plot 2: Shape Complexity Box Plot ---
    fig, ax = plt.subplots(figsize=(8, 6))

    grower_order = ['il-grower', 'ia-grower', 'ne-grower']
    data_ordered = [df_all[df_all['grower'] == g]['complexity'].dropna()
                    for g in grower_order]
    labels_ordered = [GROWER_LABELS[g] for g in grower_order]
    colors_ordered = [GROWER_COLORS[g] for g in grower_order]

    bp = ax.boxplot(data_ordered, patch_artist=True)
    for patch, color in zip(bp['boxes'], colors_ordered):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    ax.set_xticklabels(labels_ordered)
    ax.set_ylabel('Shape Complexity (perimeter / sqrt(area))')
    ax.set_title('Field Shape Complexity by Grower\n(Higher = More Irregular)')
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'boundary_shape_complexity.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # Summary stats table
    print("\n  Summary Statistics:")
    summary = df_all.groupby('grower').agg({
        'area_acres': ['count', 'mean', 'std', 'min', 'max'],
        'complexity': ['mean', 'std'],
    }).round(2)
    print(summary)

    print("\n  Done.")


if __name__ == '__main__':
    main()
