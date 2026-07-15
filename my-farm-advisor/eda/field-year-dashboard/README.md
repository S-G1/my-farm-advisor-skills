# Field-Year Dashboard

## Overview

The **field-year-dashboard** skill creates a single aligned dashboard image for one field in one calendar year. It combines:

- **Daily weather**: temperature band, cumulative precipitation, and cumulative Growing Degree Days (GDD).
- **NDVI time series**: soybean-mean NDVI extracted from Sentinel-2 scenes, masked to CDL soybean pixels.
- **Event annotations**: automatic detection of heavy rain, hot days, cool periods, NDVI dips, and rapid NDVI increases.

The result is a 4-panel PNG saved under the field's runtime `derived/reports/` tree, plus a JSON sidecar listing all detected events.

## Prerequisites

- A working My Farm Advisor data-pipeline runtime with `DATA_PIPELINE_DATA_ROOT` set.
- Pre-staged daily weather for the field (`fields/<field>/weather/daily_weather.csv`).
- Pre-staged Sentinel-2 scenes for the year (`fields/<field>/satellite/sentinel/manifest.json` + NDVI TIFFs).
- Pre-staged CDL raster for the year (`shared/cdl/rasters/CDL_2025_*.tif` or `CDL_2025_CONUS.tif`).

## Quick Start

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

cd "${DATA_PIPELINE_DATA_ROOT}/data-pipeline/src"
"${DATA_PIPELINE_DATA_ROOT}/data-pipeline/.venv/bin/python" \
  my-farm-advisor/eda/field-year-dashboard/scripts/field_year_dashboard.py \
  --grower-slug il-grower \
  --farm-slug il-grower-illinois \
  --field-id osm-889020586 \
  --year 2025 \
  --crop soybean \
  --sensor sentinel
```

## Outputs

| File | Location |
|------|----------|
| Dashboard PNG | `fields/<field>/derived/reports/field_year_dashboard_2025.png` |
| Events JSON | `fields/<field>/derived/reports/field_year_dashboard_2025_events.json` |

## Event Detection Rules

| Event | Threshold |
|-------|-----------|
| Heavy rain | `PRECTOTCORR >= 25 mm` in one day |
| Hot day | `T2M_MAX >= 35°C` |
| Cool period | 3-day rolling mean `T2M <= 10°C` |
| NDVI dip | Consecutive scene decrease `>= 0.15` |
| Rapid NDVI increase | Consecutive scene increase `>= 0.10` |

## Assignment 3 Reference

**Skill / workflow:** `field-year-dashboard`  
**Branch:** `Assignment-3`

### Inputs consumed from data-pipeline

| File | Relative path under `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/` |
|------|----------------------------------------------------------------|
| Field boundary | `growers/il-grower/farms/il-grower-illinois/boundary/field_boundaries.geojson` |
| Daily weather | `growers/il-grower/farms/il-grower-illinois/fields/osm-889020586/weather/daily_weather.csv` |
| Sentinel manifest | `growers/il-grower/farms/il-grower-illinois/fields/osm-889020586/satellite/sentinel/manifest.json` |
| Sentinel NDVI TIFFs | Referenced inside manifest (e.g. `growers/.../fields/osm-889020586/satellite/sentinel/2025/..._ndvi.tif`) |
| CDL raster | `shared/cdl/rasters/CDL_2025_17.tif` |

### Weather metrics calculated

- Daily precipitation (`PRECTOTCORR`)
- Cumulative precipitation (running sum from Jan 1)
- Temperature band: `T2M_MIN`, `T2M`, `T2M_MAX`
- Daily GDD: `max(0, min((T2M_MIN + T2M_MAX)/2, 30) - 10)`
- Cumulative GDD (running sum from Jan 1)

### Dashboard output path

Relative to `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/`:

```
growers/il-grower/farms/il-grower-illinois/fields/osm-889020586/derived/reports/field_year_dashboard_2025.png
```

### How to rerun

```bash
export DATA_PIPELINE_DATA_ROOT=/home/coder/my-farm-advisor-runtime
cd "${DATA_PIPELINE_DATA_ROOT}/data-pipeline/src"
"${DATA_PIPELINE_DATA_ROOT}/data-pipeline/.venv/bin/python" \
  my-farm-advisor/eda/field-year-dashboard/scripts/field_year_dashboard.py \
  --grower-slug il-grower \
  --farm-slug il-grower-illinois \
  --field-id osm-889020586 \
  --year 2025 \
  --crop soybean \
  --sensor sentinel
```

### Known data limitations

- NDVI is sparse (7 Sentinel scenes for 2025). Gaps between scene dates mean short NDVI fluctuations may be missed.
- Weather is sampled at the field centroid from NASA POWER's 0.5° grid; sub-field microclimates are not resolved.
- CDL is a single annual snapshot. Within-field crop heterogeneity (e.g. headlands, waterways) is averaged.
- The script assumes pre-staged pipeline data and does not download missing weather, scenes, or rasters.

## License

Apache-2.0
