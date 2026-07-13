#!/usr/bin/env python3
"""
02_cdl_analysis.py - CDL / Cropland Data Layer EDA

Analyzes crop composition, diversity, and rotation stability.

Outputs:
  - cdl_crop_composition.png     (Stacked bar chart of dominant crops by grower)
  - cdl_crop_diversity.png       (Box plot of Shannon diversity index by grower)
  - cdl_rotation_stability.png   (Heatmap of Jaccard year-to-year similarity)
  - cdl_stats.csv                (Per-field crop stats)
"""

import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.stats import entropy

# Consistent styling
plt.rcParams['figure.dpi'] = 150
plt.rcParams['savefig.dpi'] = 150
sns.set_style('whitegrid')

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


def load_cdl(grower_slug: str, farm_slug: str) -> pd.DataFrame:
    """Load CDL full composition data."""
    cdl_path = (DATA_ROOT / 'growers' / grower_slug / 'farms' / farm_slug /
                'derived' / 'tables' / f'{farm_slug.replace("-", "_")}_cdl_2021_2025_full_composition.csv')
    return pd.read_csv(cdl_path)


def shannon_diversity(crop_pcts: pd.Series) -> float:
    """Calculate Shannon diversity index from percentage distribution."""
    props = crop_pcts / 100.0
    props = props[props > 0]
    return entropy(props, base=2)


def jaccard_similarity(set1: set, set2: set) -> float:
    """Jaccard similarity between two sets."""
    if not set1 and not set2:
        return 1.0
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    return intersection / union if union > 0 else 0.0


def main():
    print("=" * 60)
    print("02: CDL / Cropland Analysis")
    print("=" * 60)

    growers = [
        ('il-grower', 'il-grower-illinois'),
        ('ia-grower', 'ia-grower-iowa'),
        ('ne-grower', 'ne-grower-nebraska'),
    ]

    all_cdl = []
    all_diversity = []
    rotation_records = []

    for grower, farm in growers:
        df = load_cdl(grower, farm)
        df['grower'] = grower
        all_cdl.append(df)

        print(f"  {GROWER_LABELS[grower]}: {len(df)} CDL records")

        # Calculate diversity per field-year
        for (field_id, year), group in df.groupby(['field_id', 'year']):
            div = shannon_diversity(group['pct'])
            all_diversity.append({
                'field_id': field_id,
                'year': year,
                'grower': grower,
                'shannon_diversity': div,
            })

        # Calculate rotation stability (Jaccard between consecutive years)
        for field_id, group in df.groupby('field_id'):
            years = sorted(group['year'].unique())
            for i in range(len(years) - 1):
                y1, y2 = years[i], years[i + 1]
                crops1 = set(group[group['year'] == y1]['crop_name'])
                crops2 = set(group[group['year'] == y2]['crop_name'])
                sim = jaccard_similarity(crops1, crops2)
                rotation_records.append({
                    'field_id': field_id,
                    'grower': grower,
                    'year_from': y1,
                    'year_to': y2,
                    'jaccard_similarity': sim,
                })

    df_cdl = pd.concat(all_cdl, ignore_index=True)
    df_diversity = pd.DataFrame(all_diversity)
    df_rotation = pd.DataFrame(rotation_records)

    # Save stats
    stats_path = OUTPUT_DIR / 'cdl_stats.csv'
    df_diversity.to_csv(stats_path, index=False)
    print(f"\n  Saved: {stats_path}")

    # --- Plot 1: Crop Composition (Stacked Bar) ---
    # Aggregate dominant crops by grower
    composition = []
    for grower, farm in growers:
        gdata = df_cdl[df_cdl['grower'] == grower]
        # For each field, pick the dominant crop per year
        dominant = gdata.loc[gdata.groupby(['field_id', 'year'])['pct'].idxmax()]
        crop_counts = dominant['crop_name'].value_counts(normalize=True) * 100

        for crop, pct in crop_counts.items():
            composition.append({
                'grower': grower,
                'crop': crop,
                'pct': pct,
            })

    df_comp = pd.DataFrame(composition)

    # Group rare crops into "Other"
    major_crops = ['Corn', 'Soybeans', 'Grass/Pasture']
    df_comp['crop_grouped'] = df_comp['crop'].apply(
        lambda x: x if x in major_crops else 'Other'
    )
    df_comp = df_comp.groupby(['grower', 'crop_grouped'])['pct'].sum().reset_index()

    fig, ax = plt.subplots(figsize=(10, 6))

    pivot = df_comp.pivot(index='grower', columns='crop_grouped', values='pct').fillna(0)
    pivot = pivot.reindex(['il-grower', 'ia-grower', 'ne-grower'])

    colors = plt.cm.Set2(np.linspace(0, 1, len(pivot.columns)))
    pivot.plot(kind='bar', stacked=True, ax=ax, color=colors, edgecolor='black', linewidth=0.5)

    ax.set_xlabel('')
    ax.set_ylabel('Percentage of Field-Years (%)')
    ax.set_title('Dominant Crop Composition by Grower\n(2021-2025)')
    ax.set_xticklabels([GROWER_LABELS[g] for g in pivot.index], rotation=0)
    ax.legend(title='Crop', bbox_to_anchor=(1.05, 1), loc='upper left')
    ax.set_ylim(0, 100)

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'cdl_crop_composition.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # --- Plot 2: Crop Diversity Box Plot ---
    fig, ax = plt.subplots(figsize=(8, 6))

    grower_order = ['il-grower', 'ia-grower', 'ne-grower']
    data_ordered = [df_diversity[df_diversity['grower'] == g]['shannon_diversity'].dropna()
                    for g in grower_order]
    labels_ordered = [GROWER_LABELS[g] for g in grower_order]
    colors_ordered = [GROWER_COLORS[g] for g in grower_order]

    bp = ax.boxplot(data_ordered, patch_artist=True)
    for patch, color in zip(bp['boxes'], colors_ordered):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    ax.set_xticklabels(labels_ordered)
    ax.set_ylabel('Shannon Diversity Index (bits)')
    ax.set_title('Crop Diversity by Grower\n(Higher = More Diverse)')
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'cdl_crop_diversity.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # --- Plot 3: Rotation Stability Heatmap ---
    if not df_rotation.empty:
        fig, ax = plt.subplots(figsize=(10, 8))

        # Average Jaccard similarity per field
        field_stability = df_rotation.groupby(['grower', 'field_id'])['jaccard_similarity'].mean().reset_index()
        pivot_stable = field_stability.pivot(index='field_id', columns='grower', values='jaccard_similarity')

        # Reorder columns
        pivot_stable = pivot_stable[['il-grower', 'ia-grower', 'ne-grower']]

        sns.heatmap(pivot_stable, annot=True, fmt='.2f', cmap='RdYlGn',
                   vmin=0, vmax=1, ax=ax, cbar_kws={'label': 'Jaccard Similarity'})
        ax.set_title('Crop Rotation Stability by Field\n(Year-to-Year Jaccard Similarity)')
        ax.set_xlabel('')
        ax.set_ylabel('Field ID')
        ax.set_xticklabels([GROWER_LABELS[g] for g in pivot_stable.columns], rotation=0)

        plt.tight_layout()
        plot_path = OUTPUT_DIR / 'cdl_rotation_stability.png'
        plt.savefig(plot_path, bbox_inches='tight')
        plt.close()
        print(f"  Saved: {plot_path}")

    # Summary
    print("\n  Diversity Summary:")
    div_summary = df_diversity.groupby('grower')['shannon_diversity'].agg(['mean', 'std']).round(3)
    print(div_summary)

    print("\n  Done.")


if __name__ == '__main__':
    main()
