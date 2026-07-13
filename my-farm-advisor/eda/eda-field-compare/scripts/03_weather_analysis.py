#!/usr/bin/env python3
"""
03_weather_analysis.py - Weather EDA

Analyzes temperature profiles, precipitation patterns, and correlations.

Outputs:
  - weather_temperature_profile.png   (Monthly mean temp May-Sep by grower)
  - weather_precipitation.png         (Violin plot of annual precip by grower)
  - weather_gdd_precip_corr.png       (Scatter: GDD vs precip per field)
  - weather_stats.csv                 (Per-field weather stats)
"""

import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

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


def load_weather(grower_slug: str, farm_slug: str) -> pd.DataFrame:
    """Load weather data."""
    weather_path = (DATA_ROOT / 'growers' / grower_slug / 'farms' / farm_slug /
                    'derived' / 'tables' / f'{farm_slug.replace("-", "_")}_weather_2021_2025.csv')
    df = pd.read_csv(weather_path, parse_dates=['date'])
    df['grower'] = grower_slug
    df['year'] = df['date'].dt.year
    df['month'] = df['date'].dt.month
    return df


def calc_gdd(df: pd.DataFrame, base_temp: float = 10.0) -> pd.DataFrame:
    """Calculate growing degree days (base 10°C = 50°F)."""
    df = df.copy()
    df['gdd_daily'] = ((df['T2M_MAX'] + df['T2M_MIN']) / 2 - base_temp).clip(lower=0)
    return df


def main():
    print("=" * 60)
    print("03: Weather Analysis")
    print("=" * 60)

    growers = [
        ('il-grower', 'il-grower-illinois'),
        ('ia-grower', 'ia-grower-iowa'),
        ('ne-grower', 'ne-grower-nebraska'),
    ]

    all_weather = []
    field_yearly = []

    for grower, farm in growers:
        df = load_weather(grower, farm)
        df = calc_gdd(df)
        all_weather.append(df)

        print(f"  {GROWER_LABELS[grower]}: {len(df)} daily records, "
              f"{df['field_id'].nunique()} fields")

        # Aggregate per field per year
        for (field_id, year), group in df.groupby(['field_id', 'year']):
            # Growing season: May-Sep
            gs = group[group['month'].isin([5, 6, 7, 8, 9])]

            field_yearly.append({
                'field_id': field_id,
                'grower': grower,
                'year': year,
                'gdd_total': gs['gdd_daily'].sum(),
                'precip_total': gs['PRECTOTCORR'].sum(),
                'temp_mean': gs['T2M'].mean(),
                'temp_max_mean': gs['T2M_MAX'].mean(),
            })

    df_all = pd.concat(all_weather, ignore_index=True)
    df_yearly = pd.DataFrame(field_yearly)

    # Save stats
    stats_path = OUTPUT_DIR / 'weather_stats.csv'
    df_yearly.to_csv(stats_path, index=False)
    print(f"\n  Saved: {stats_path}")

    # --- Plot 1: Temperature Profile (May-Sep) ---
    fig, ax = plt.subplots(figsize=(10, 6))

    growing_months = [5, 6, 7, 8, 9]
    month_labels = ['May', 'Jun', 'Jul', 'Aug', 'Sep']

    for grower, farm in growers:
        gdata = df_all[df_all['grower'] == grower]
        gs = gdata[gdata['month'].isin(growing_months)]
        monthly = gs.groupby('month')['T2M'].mean()
        monthly = monthly.reindex(growing_months)

        ax.plot(monthly.index, monthly.values, marker='o', linewidth=2.5,
               color=GROWER_COLORS[grower], label=GROWER_LABELS[grower],
               markersize=8)

    ax.set_xticks(growing_months)
    ax.set_xticklabels(month_labels)
    ax.set_xlabel('Month')
    ax.set_ylabel('Mean Temperature (°C)')
    ax.set_title('Growing Season Temperature Profile (2021-2025 Average)')
    ax.legend()
    ax.grid(alpha=0.3)

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'weather_temperature_profile.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # --- Plot 2: Precipitation Violin Plot ---
    fig, ax = plt.subplots(figsize=(8, 6))

    grower_order = ['il-grower', 'ia-grower', 'ne-grower']
    data_ordered = [df_yearly[df_yearly['grower'] == g]['precip_total'].dropna()
                    for g in grower_order]
    labels_ordered = [GROWER_LABELS[g] for g in grower_order]

    parts = ax.violinplot(data_ordered, positions=range(len(grower_order)),
                         showmeans=True, showmedians=True)

    for i, pc in enumerate(parts['bodies']):
        pc.set_facecolor(GROWER_COLORS[grower_order[i]])
        pc.set_alpha(0.6)

    ax.set_xticks(range(len(grower_order)))
    ax.set_xticklabels(labels_ordered)
    ax.set_ylabel('Annual Growing Season Precipitation (mm)')
    ax.set_title('Precipitation Distribution by Grower\n(May-Sep Totals)')
    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'weather_precipitation.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # --- Plot 3: GDD vs Precipitation Correlation ---
    fig, ax = plt.subplots(figsize=(10, 7))

    for grower, farm in growers:
        gdata = df_yearly[df_yearly['grower'] == grower]
        ax.scatter(gdata['gdd_total'], gdata['precip_total'],
                  color=GROWER_COLORS[grower], label=GROWER_LABELS[grower],
                  alpha=0.7, s=80, edgecolors='black', linewidth=0.5)

    # Overall regression line
    x = df_yearly['gdd_total']
    y = df_yearly['precip_total']
    mask = x.notna() & y.notna()
    if mask.sum() > 2:
        slope, intercept, r_value, p_value, std_err = stats.linregress(x[mask], y[mask])
        line_x = np.linspace(x.min(), x.max(), 100)
        line_y = slope * line_x + intercept
        ax.plot(line_x, line_y, 'k--', alpha=0.5, linewidth=1.5,
               label=f'Overall fit (r={r_value:.3f}, p={p_value:.4f})')

    ax.set_xlabel('Growing Degree Days (GDD, base 10°C)')
    ax.set_ylabel('Growing Season Precipitation (mm)')
    ax.set_title('Heat Accumulation vs. Precipitation\nPer Field-Year')
    ax.legend()
    ax.grid(alpha=0.3)

    plt.tight_layout()
    plot_path = OUTPUT_DIR / 'weather_gdd_precip_corr.png'
    plt.savefig(plot_path, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {plot_path}")

    # Summary
    print("\n  Weather Summary (per field-year):")
    summary = df_yearly.groupby('grower').agg({
        'gdd_total': ['mean', 'std'],
        'precip_total': ['mean', 'std'],
        'temp_mean': 'mean',
    }).round(1)
    print(summary)

    # Correlation by grower
    print("\n  GDD-Precip Correlation by Grower:")
    for grower, _ in growers:
        gdata = df_yearly[df_yearly['grower'] == grower]
        x = gdata['gdd_total']
        y = gdata['precip_total']
        mask = x.notna() & y.notna()
        if mask.sum() > 2:
            r, p = stats.pearsonr(x[mask], y[mask])
            print(f"    {GROWER_LABELS[grower]}: r={r:.3f}, p={p:.4f}")

    print("\n  Done.")


if __name__ == '__main__':
    main()
