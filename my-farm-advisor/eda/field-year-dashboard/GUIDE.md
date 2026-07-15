# Workflow: field-year-dashboard

## Description

Generate an aligned weather-and-NDVI dashboard for a single field-year.
The workflow confirms the CDL crop-year selection, aligns daily weather and
sparse NDVI on a shared date axis, detects notable events, and renders a
multi-panel figure with annotations and callouts.

## Requirements

- Python 3.9+
- pandas, numpy, matplotlib, geopandas, rasterio, rasterstats, shapely
- A working My Farm Advisor data-pipeline runtime with pre-staged weather,
  Sentinel scenes, and CDL rasters.

## Usage

### CLI

```bash
export DATA_PIPELINE_DATA_ROOT=/absolute/path/to/my-farm-advisor-runtime

cd "${DATA_PIPELINE_DATA_ROOT}/data-pipeline/src"
"${DATA_PIPELINE_DATA_ROOT}/data-pipeline/.venv/bin/python" \
  my-farm-advisor/eda/field-year-dashboard/scripts/field_year_dashboard.py \
  --grower-slug <grower> \
  --farm-slug <farm> \
  --field-id <field_id> \
  --year <year> \
  --crop <corn|soybean> \
  --sensor <sentinel|landsat>
```

### Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--grower-slug` | Grower directory slug | `default-grower` |
| `--farm-slug` | Farm directory slug | `default-farm` |
| `--field-id` | Field ID to analyze | **required** |
| `--year` | Calendar year to analyze | **required** |
| `--crop` | Crop name for CDL masking | `soybean` |
| `--sensor` | Satellite sensor for NDVI | `sentinel` |

## Workflow Steps

### 1. Load Inputs

- Resolve the field slug from the farm inventory CSV.
- Load the field boundary GeoJSON.
- Load the daily weather CSV and filter to the requested year.
- Load the sensor manifest JSON for the requested year.

### 2. Confirm CDL Crop-Year

- Open the CDL raster for the year.
- Sample pixels under the field boundary.
- Compute the percentage of pixels matching the requested crop code.
- Record the result as a validation callout on the dashboard.

### 3. Build Shared Date Axis

- Create a complete daily DataFrame for the full calendar year (`Jan 01 – Dec 31`).
- Left-join the weather data.
- Flag any missing weather dates.

### 4. Extract NDVI Time Series

- For each scene in the sensor manifest for the requested year:
  - Open the NDVI TIFF.
  - Resample the CDL raster to the NDVI grid.
  - Mask to pixels matching the crop code.
  - Compute the field-mean NDVI via zonal stats.
- Merge the sparse NDVI dates onto the daily axis.

### 5. Calculate Weather Metrics

- **Daily precipitation**: `PRECTOTCORR` directly.
- **Temperature extremes**: `T2M_MIN`, `T2M_MAX`, `T2M`.
- **Growing Degree Days (GDD)**:
  ```
  GDD = max(0, min((T2M_MIN + T2M_MAX) / 2, 30) - 10)
  ```
- **Cumulative GDD**: cumulative sum from Jan 1.
- **Cumulative precipitation**: cumulative sum from Jan 1.

### 6. Detect Notable Events

#### Weather Events

| Event | Rule |
|-------|------|
| Heavy rain | `PRECTOTCORR >= 25 mm` in a single day |
| Hot day | `T2M_MAX >= 35°C` |
| Cool period | 3-day rolling mean `T2M <= 10°C` |

#### NDVI Events

| Event | Rule |
|-------|------|
| NDVI dip | Consecutive scene decrease `>= 0.15` |
| Rapid NDVI increase | Consecutive scene increase `>= 0.10` |

### 7. Render Dashboard

The dashboard is a single figure with three stacked panels sharing the same
daily x-axis:

#### Panel 1 — Temperature & Cumulative GDD

- Fill-between `T2M_MIN` and `T2M_MAX` (alpha 0.3, orange).
- Mean temperature line (`T2M`, black).
- Secondary y-axis: cumulative GDD line (green).
- Annotations: hot-day and cool-period callouts with short captions.

#### Panel 2 — Precipitation

- Daily precipitation bars (steelblue).
- Cumulative precipitation line (darkblue).
- Annotations: heavy-rain callouts with date and amount.

#### Panel 3 — NDVI

- Soybean-mean NDVI scatter points (green).
- Connecting line between points.
- Annotations: NDVI dip/spike callouts.
- CDL validation text box (e.g., "CDL 2025: 94% soybean pixels").

### 8. Save Outputs

| File | Description |
|------|-------------|
| `field_year_dashboard_<year>.png` | The rendered dashboard image. |
| `field_year_dashboard_<year>_events.json` | Detected events with dates, types, and values. |

## Output Example

```json
{
  "field_id": "osm-889020586",
  "year": 2025,
  "crop": "soybean",
  "sensor": "sentinel",
  "cdl_soybean_pct": 94.3,
  "events": [
    {"type": "hot_day", "date": "2025-07-18", "value": 36.2, "caption": "Hot day: 36.2°C"},
    {"type": "heavy_rain", "date": "2025-06-05", "value": 42.0, "caption": "Heavy rain: 42 mm"},
    {"type": "ndvi_dip", "date": "2025-08-12", "value": -0.18, "caption": "NDVI dip: -0.18"}
  ],
  "missing_weather_dates": 0,
  "ndvi_scenes": 9
}
```

## Notes

- The script expects pre-staged runtime data. It does not download new weather,
  scenes, or CDL rasters.
- Missing weather dates are shown as gaps in the panels and counted in the JSON.
- NDVI is sparse (one point per scene). The daily axis makes it easy to compare
  with dense weather data.
- All generated files are runtime assets and must not be committed to Git.
