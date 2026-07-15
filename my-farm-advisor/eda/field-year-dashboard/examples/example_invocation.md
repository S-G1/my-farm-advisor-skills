# Example Invocation

## Field-Year Dashboard for Soybean 2025

This example generates the aligned weather-and-NDVI dashboard for field
`osm-889020586` in the 2025 growing season, using Sentinel-2 NDVI and CDL
soybean masking.

### Prerequisites

- `DATA_PIPELINE_DATA_ROOT` is set to your runtime root.
- The farm pipeline has already staged daily weather, Sentinel-2 scenes, and
  the 2025 CDL raster for this field.

### Run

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

### Expected Output

```text
run   osm-889020586 sentinel 2025
      CDL 2025: 94.3% soybean pixels
      9 NDVI scenes extracted
      3 events detected
✓ Saved dashboard: growers/il-grower/farms/il-grower-illinois/fields/...
✓ Saved events JSON: growers/il-grower/farms/il-grower-illinois/fields/...
```

### Files Produced

| File | Path under runtime root |
|------|------------------------|
| Dashboard PNG | `growers/il-grower/farms/il-grower-illinois/fields/osm-889020586/derived/reports/field_year_dashboard_2025.png` |
| Events JSON | `growers/il-grower/farms/il-grower-illinois/fields/osm-889020586/derived/reports/field_year_dashboard_2025_events.json` |
