#!/usr/bin/env python3
"""
04_cross_grower_map.py - Cross-Grower Geospatial Map

Creates a spatial overview of all fields across the three growers.

Outputs:
  - cross_grower_map.png  (Scatter map of field centroids)
"""

import json
import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Consistent styling
plt.rcParams['figure.dpi'] = 150
plt.rcParams['savefig.dpi'] = 150

GROWER_COLORS = {
    'il-grower': '#1f77b4',
    'ia-grower': '#ff7f0e',
    'ne-grower': '#2ca02c',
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
    """Load field boundaries and extract centroids + dominant crop."""
    boundary_path = (DATA_ROOT / 'growers' / grower_slug / 'farms' / farm_slug /
                     'boundary' / 'field_boundaries.geojson')

    with open(boundary_path) as f:
        geojson = json.load(f)

    # Load CDL to get dominant crop per field
    cdl_path = (DATA_ROOT / 'growers' / grower_slug / 'farms' / farm_slug /
                'derived' / 'tables' / f'{farm_slug.replace("-", "_")}_cdl_2021_2025_full_composition.csv')
    cdl_df = pd.read_csv(cdl_path)

    # Get dominant crop per field (most common across all years)
    dominant_crops = cdl_df.groupby('field_id')['crop_name'].agg(lambda x: x.value_counts().index[0])

    records = []
    for feat in geojson.get('features', []):
        props = feat['properties']
        geom = feat['geometry']
        field_id = props.get('field_id', 'unknown')
        area = props.get('area_acres', 0)

        # Calculate centroid
        if geom['type'] == 'Polygon':
            coords = geom['coordinates'][0]
            lons = [c[0] for c in coords]
            lats = [c[1] for c in coords]
            centroid_lon = np.mean(lons)
            centroid_lat = np.mean(lats)
        else:
            centroid_lon = centroid_lat = np.nan

        records.append({
            'field_id': field_id,
            'grower': grower_slug,
            'lon': centroid_lon,
            'lat': centroid_lat,
            'area_acres': area,
            'dominant_crop': dominant_crops.get(field_id, 'Unknown'),
        })

    return pd.DataFrame(records)


def main():
    print("=" * 60)
    print("04: Cross-Grower Map")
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
        print(f"  {GROWER_LABELS[grower]}: {len(df)} fields mapped")

    df_all = pd.concat(all_data, ignore_index=True)

    # --- Plot: Spatial Map ---
    fig, ax = plt.subplots(figsize=(12, 8))

    for grower, farm in growers:
        gdata = df_all[df_all['grower'] == grower]

        # Size proportional to sqrt(area) for better visual scaling
        sizes = np.sqrt(gdata['area_acres']) * 80

        scatter = ax.scatter(gdata['lon'], gdata['lat'],
                            c=GROWER_COLORS[grower],
                            s=sizes,
                            alpha=0.7,
                            edgecolors='black',
                            linewidth=0.5,
                            label=GROWER_LABELS[grower])

        # Add field ID labels for a few representative fields
        sample = gdata.sample(min(2, len(gdata)), random_state=42)
        for _, row in sample.iterrows():
            ax.annotate(row['field_id'].replace('osm-', ''),
                       (row['lon'], row['lat']),
                       fontsize=6, alpha=0.7,
                       xytext=(5, 5), textcoords='offset points')

    ax.set_xlabel('Longitude')
    ax.set_ylabel('Latitude')
    ax.set_title('Field Locations Across Growers\n(Size = Field Area, Color = Grower)')
    ax.legend(title='Grower', loc='upper right')
    ax.grid(alpha=0.3)

    # Add text annotation about regions
    ax.text(0.02, 0.02,
            f'Total fields: {len(df_all)}\n'
            f'IL: Iroquois County  |  IA: Kossuth County  |  NE: York County',
            transform=ax.transAxes, fontsize=8,
            verticalalignment='bottom',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'cross_grower_map.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"\n  Saved: {plot_path}")

    print("\n  Done.")


if __name__ == '__main__':
    main()
