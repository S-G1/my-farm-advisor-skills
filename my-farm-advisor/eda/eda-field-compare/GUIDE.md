---
name: eda-field-compare
description: Field-level EDA comparing boundaries, CDL/cropland data, and weather across growers. Produces static visualizations and summary tables.
version: 1.0.0
author: Boreal Bytes
tags: [eda, comparison, boundaries, cdl, weather, fields]
---

# Workflow: eda-field-compare

## Description

Compare field boundaries, CDL/cropland classifications, and weather data across multiple growers. Generates static PNG visualizations and CSV summary tables for later report assembly.

## When to Use This Workflow

- Comparing field characteristics across regions
- Analyzing crop patterns and rotations
- Understanding climate differences between growing regions
- Preparing data for comprehensive farm reports

## Prerequisites

```bash
pip install pandas numpy matplotlib seaborn scipy geopandas
```

## Quick Start

```bash
cd ${DATA_PIPELINE_DATA_ROOT}/data-pipeline/src
python my-farm-advisor/eda/eda-field-compare/scripts/01_boundary_analysis.py
python my-farm-advisor/eda/eda-field-compare/scripts/02_cdl_analysis.py
python my-farm-advisor/eda/eda-field-compare/scripts/03_weather_analysis.py
python my-farm-advisor/eda/eda-field-compare/scripts/04_cross_grower_map.py
```

Outputs are saved to `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/eda-field-compare/output/`.

## Scripts

### 01_boundary_analysis.py

Analyzes field size distributions and shape complexity.

**Outputs:**
- `boundary_size_distribution.png` — Histogram + KDE of field sizes by grower
- `boundary_shape_complexity.png` — Box plot of perimeter/area ratio by grower
- `boundary_stats.csv` — Per-field area and complexity statistics

### 02_cdl_analysis.py

Analyzes crop composition, diversity, and rotation stability.

**Outputs:**
- `cdl_crop_composition.png` — Stacked bar chart of dominant crops by grower
- `cdl_crop_diversity.png` — Box plot of Shannon diversity index by grower
- `cdl_rotation_stability.png` — Heatmap of year-to-year Jaccard similarity
- `cdl_stats.csv` — Per-field-year diversity statistics

### 03_weather_analysis.py

Analyzes temperature profiles, precipitation, and correlations.

**Outputs:**
- `weather_temperature_profile.png` — Monthly mean temperature (May-Sep) by grower
- `weather_precipitation.png` — Violin plot of annual growing-season precipitation
- `weather_gdd_precip_corr.png` — Scatter plot: GDD vs precipitation per field-year
- `weather_stats.csv` — Per-field-year weather statistics

### 04_cross_grower_map.py

Creates a geospatial overview of all fields.

**Outputs:**
- `cross_grower_map.png` — Scatter map of field centroids, sized by area, colored by grower

## Color Scheme

- Illinois: Blue (`#1f77b4`)
- Iowa: Orange (`#ff7f0e`)
- Nebraska: Green (`#2ca02c`)

## Best Practices

- Run scripts in order (01-04) for consistent output
- Review PNG outputs before assembling reports
- Use generated CSVs for custom analyses or report tables
