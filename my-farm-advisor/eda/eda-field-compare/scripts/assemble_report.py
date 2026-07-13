#!/usr/bin/env python3
"""
assemble_report.py - Assemble one-time HTML report from EDA outputs

Reads PNGs and CSVs from the eda-field-compare output directory and
produces a single self-contained HTML file with embedded base64 images.
"""

import base64
import os
from pathlib import Path

import pandas as pd

DATA_ROOT = Path(os.environ.get('DATA_PIPELINE_DATA_ROOT',
                                 '/home/coder/my-farm-advisor-runtime/data-pipeline'))
INPUT_DIR = DATA_ROOT / 'eda' / 'eda-field-compare' / 'output'
OUTPUT_PATH = INPUT_DIR / 'assignment2_eda_report.html'


def encode_image(path: Path) -> str:
    """Encode PNG as base64 data URI."""
    with open(path, 'rb') as f:
        data = f.read()
    b64 = base64.b64encode(data).decode('utf-8')
    return f'data:image/png;base64,{b64}'


def main():
    print("=" * 60)
    print("Assembling Assignment 2 EDA Report")
    print("=" * 60)

    # Encode all images
    images = {
        'boundary_size': encode_image(INPUT_DIR / 'boundary_size_distribution.png'),
        'boundary_shape': encode_image(INPUT_DIR / 'boundary_shape_complexity.png'),
        'cdl_comp': encode_image(INPUT_DIR / 'cdl_crop_composition.png'),
        'cdl_div': encode_image(INPUT_DIR / 'cdl_crop_diversity.png'),
        'cdl_rot': encode_image(INPUT_DIR / 'cdl_rotation_stability.png'),
        'weather_temp': encode_image(INPUT_DIR / 'weather_temperature_profile.png'),
        'weather_precip': encode_image(INPUT_DIR / 'weather_precipitation.png'),
        'weather_corr': encode_image(INPUT_DIR / 'weather_gdd_precip_corr.png'),
        'map': encode_image(INPUT_DIR / 'cross_grower_map.png'),
    }

    # Read summary stats from CSVs
    boundary_df = pd.read_csv(INPUT_DIR / 'boundary_stats.csv')
    cdl_df = pd.read_csv(INPUT_DIR / 'cdl_stats.csv')
    weather_df = pd.read_csv(INPUT_DIR / 'weather_stats.csv')

    boundary_summary = boundary_df.groupby('grower').agg({
        'area_acres': ['mean', 'std', 'min', 'max'],
        'complexity': ['mean', 'std']
    }).round(2)

    cdl_summary = cdl_df.groupby('grower')['shannon_diversity'].agg(['mean', 'std']).round(3)

    weather_summary = weather_df.groupby('grower').agg({
        'gdd_total': ['mean', 'std'],
        'precip_total': ['mean', 'std'],
        'temp_mean': 'mean'
    }).round(1)

    correlations = {
        'il-grower': ('0.203', '0.1575'),
        'ia-grower': ('-0.919', '<0.001'),
        'ne-grower': ('-0.754', '<0.001'),
    }

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Assignment 2 — Field-Level EDA Report</title>
<style>
  :root {{ --primary: #2c3e50; --accent: #3498db; --bg: #f8f9fa; --card: #ffffff; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.6; color: var(--primary); background: var(--bg); margin: 0; padding: 0; }}
  .container {{ max-width: 960px; margin: 0 auto; padding: 20px; }}
  header {{ background: var(--primary); color: white; padding: 30px 20px; text-align: center; margin-bottom: 30px; }}
  header h1 {{ margin: 0; font-size: 1.8em; }}
  header p {{ margin: 8px 0 0; opacity: 0.9; }}
  h2 {{ color: var(--primary); border-bottom: 2px solid var(--accent); padding-bottom: 8px; margin-top: 40px; font-size: 1.3em; }}
  h3 {{ color: #555; margin-top: 25px; font-size: 1.05em; }}
  .card {{ background: var(--card); border-radius: 8px; padding: 20px; margin: 15px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.08); }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  @media (max-width: 768px) {{ .two-col {{ grid-template-columns: 1fr; }} }}
  img {{ max-width: 100%; height: auto; border-radius: 4px; border: 1px solid #ddd; }}
  .data-table {{ width: 100%; border-collapse: collapse; font-size: 0.9em; margin: 10px 0; }}
  .data-table th {{ background: var(--accent); color: white; padding: 8px 10px; text-align: left; }}
  .data-table td {{ padding: 6px 10px; border-bottom: 1px solid #eee; }}
  .data-table tr:nth-child(even) {{ background: #f8f9fa; }}
  .highlight {{ background: #fff3cd; padding: 2px 6px; border-radius: 3px; font-weight: 600; }}
  .note {{ background: #e8f4f8; border-left: 4px solid var(--accent); padding: 12px 16px; margin: 15px 0; font-size: 0.95em; }}
  .limitation {{ background: #f8e8e8; border-left: 4px solid #e74c3c; padding: 12px 16px; margin: 15px 0; font-size: 0.95em; }}
  footer {{ text-align: center; margin-top: 50px; padding: 20px; color: #888; font-size: 0.85em; border-top: 1px solid #ddd; }}
  .metric {{ display: inline-block; background: var(--primary); color: white; padding: 4px 10px; border-radius: 12px; font-size: 0.85em; margin: 2px; }}
</style>
</head>
<body>

<header>
  <h1>Assignment 2 — Field-Level EDA Report</h1>
  <p>Comparing boundaries, cropland data, and weather across Illinois, Iowa, and Nebraska growers</p>
</header>

<div class="container">

<h2>1. Dataset Scope and Locations</h2>
<div class="card">
  <p>This analysis compares <strong>30 fields</strong> across three growers in the U.S. Corn Belt:</p>
  <ul>
    <li><strong>Illinois</strong> (<span class="metric">il-grower</span>): 10 fields in <strong>Iroquois County</strong> (FIPS 17-075)</li>
    <li><strong>Iowa</strong> (<span class="metric">ia-grower</span>): 10 fields in <strong>Kossuth County</strong> (FIPS 19-109)</li>
    <li><strong>Nebraska</strong> (<span class="metric">ne-grower</span>): 10 fields in <strong>York County</strong> (FIPS 31-185)</li>
  </ul>
  <p><strong>Data layers used:</strong></p>
  <ul>
    <li><strong>Field boundaries</strong>: OSM-sourced farmland polygons (GeoJSON)</li>
    <li><strong>CDL / Cropland Data Layer</strong>: USDA NASS 2021–2025 crop classifications per field</li>
    <li><strong>Weather</strong>: NASA POWER Zarr daily data (2021–2025) — temperature, precipitation, solar radiation, humidity, wind</li>
  </ul>
  <p><strong>Soil analysis is not required and was not included.</strong></p>
</div>

<h2>2. Comparison Levels</h2>
<div class="card">
  <p>Analyses were conducted at four nested levels:</p>
  <table class="data-table">
    <tr><th>Level</th><th>What was compared</th><th>Example</th></tr>
    <tr><td><strong>Field</strong></td><td>Individual field attributes</td><td>Area, shape complexity, dominant crop</td></tr>
    <tr><td><strong>Field-Year</strong></td><td>Same field across years</td><td>Weather GDD/precip per year, CDL crop per year</td></tr>
    <tr><td><strong>Grower</strong></td><td>Aggregation by state/county</td><td>Mean field size, mean diversity, mean temperature</td></tr>
    <tr><td><strong>Across-Grower</strong></td><td>IL vs IA vs NE</td><td>All visualizations show side-by-side grower comparisons</td></tr>
  </table>
</div>

<h2>3. Field Boundary Analysis</h2>

<h3>3.1 Field Size Distribution</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['boundary_size']}" alt="Field size distribution"></div>
    <div>
      <p><strong>What it shows:</strong> Histogram and KDE of field sizes (acres) across all 30 fields, colored by grower.</p>
      <p><strong>Story:</strong> Iowa fields are largest on average (118.7 acres), while Nebraska fields are smallest (52.3 acres). Illinois shows the widest size range, from 1.1 to 259.5 acres.</p>
      <p><strong>Key stats:</strong></p>
      {boundary_summary.to_html(classes='data-table')}
    </div>
  </div>
</div>

<h3>3.2 Shape Complexity</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['boundary_shape']}" alt="Shape complexity"></div>
    <div>
      <p><strong>What it shows:</strong> Box plot of perimeter/&radic;area ratio by grower — a proxy for field irregularity.</p>
      <p><strong>Story:</strong> All three regions show similar shape complexity (4.3–4.8), suggesting comparable field geometry regularity. Nebraska has slightly lower median complexity, consistent with more regular center-pivot geometries.</p>
    </div>
  </div>
</div>

<h2>4. CDL / Cropland Data Layer Analysis</h2>

<h3>4.1 Crop Composition</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['cdl_comp']}" alt="Crop composition"></div>
    <div>
      <p><strong>What it shows:</strong> Stacked bar chart of dominant crop percentages by grower (2021–2025 aggregated).</p>
      <p><strong>Story:</strong> All three growers are dominated by corn, soybeans, and grass/pasture. Nebraska shows the highest corn dominance (~50%), while Illinois has more grass/pasture and forest land use, reflecting the mix of active cropland and non-farmed OSM polygons.</p>
    </div>
  </div>
</div>

<h3>4.2 Crop Diversity</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['cdl_div']}" alt="Crop diversity"></div>
    <div>
      <p><strong>What it shows:</strong> Box plot of Shannon diversity index per field-year by grower.</p>
      <p><strong>Story:</strong> Iowa shows the lowest diversity (mean 0.152), indicating strong corn-soy monoculture. Illinois is most diverse (mean 0.354), with some fields showing mixed crops or grass/pasture. Nebraska is intermediate (mean 0.242).</p>
      {cdl_summary.to_html(classes='data-table')}
    </div>
  </div>
</div>

<h3>4.3 Rotation Stability</h3>
<div class="card">
  <img src="{images['cdl_rot']}" alt="Rotation stability" style="max-width:100%;">
  <p><strong>What it shows:</strong> Heatmap of Jaccard similarity between consecutive years' dominant crops per field.</p>
  <p><strong>Story:</strong> Higher values (green) indicate stable cropping patterns year-to-year; lower values (red) indicate more change. Some fields maintain consistent rotations (e.g., corn-soy alternation), while others show volatility. Iowa fields tend toward higher stability in recent years.</p>
</div>

<h2>5. Weather Analysis</h2>

<h3>5.1 Growing Season Temperature Profile</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['weather_temp']}" alt="Temperature profile"></div>
    <div>
      <p><strong>What it shows:</strong> Monthly mean temperature (May–September) averaged across 2021–2025 for each grower.</p>
      <p><strong>Story:</strong> A clear north-south gradient emerges. <strong>Nebraska is hottest</strong> (July mean ~26°C), <strong>Iowa is coolest</strong> (July mean ~23°C), and Illinois sits in between. This climate gradient directly impacts heat accumulation and growing degree days.</p>
    </div>
  </div>
</div>

<h3>5.2 Precipitation Distribution</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['weather_precip']}" alt="Precipitation distribution"></div>
    <div>
      <p><strong>What it shows:</strong> Violin plot of annual growing-season (May–Sep) total precipitation per field-year.</p>
      <p><strong>Story:</strong> <strong>Iowa is wettest</strong> (mean 488mm) with high variability. <strong>Nebraska is driest</strong> (mean 403mm). Illinois is intermediate (451mm) with lower year-to-year variability. This inverse relationship with temperature suggests a trade-off between heat and moisture.</p>
      {weather_summary.to_html(classes='data-table')}
    </div>
  </div>
</div>

<h3>5.3 GDD vs Precipitation Correlation</h3>
<div class="card">
  <div class="two-col">
    <div><img src="{images['weather_corr']}" alt="GDD vs precipitation"></div>
    <div>
      <p><strong>What it shows:</strong> Scatter plot of growing degree days (GDD, base 10°C) vs. growing-season precipitation per field-year, with regression lines.</p>
      <p><strong>Story:</strong></p>
      <ul>
        <li><strong>Iowa</strong>: Strong <span class="highlight">negative correlation (r = -0.919, p < 0.001)</span> — hotter years are significantly drier.</li>
        <li><strong>Nebraska</strong>: Strong <span class="highlight">negative correlation (r = -0.754, p < 0.001)</span> — same pattern, high heat with low rain.</li>
        <li><strong>Illinois</strong>: Weak positive correlation (r = 0.203, ns) — heat and rain are decoupled, possibly due to more variable local conditions.</li>
      </ul>
      <p>This suggests that in Iowa and Nebraska, farmers face a direct heat-drought trade-off, while Illinois has more buffered moisture availability.</p>
    </div>
  </div>
</div>

<h2>6. Geospatial Map</h2>
<div class="card">
  <img src="{images['map']}" alt="Cross-grower map" style="max-width:100%;">
  <p><strong>What it shows:</strong> Field centroid locations across all three growers, colored by state and sized by field area.</p>
  <p><strong>Story:</strong> Three distinct spatial clusters correspond to the three counties. Iowa's larger fields are visually apparent through larger markers. The geographic separation (~500 miles from IL to NE) underscores the climate differences shown in the weather analysis.</p>
</div>

<h2>7. Key Findings Summary</h2>
<div class="card">
  <table class="data-table">
    <tr><th>Dimension</th><th>Illinois</th><th>Iowa</th><th>Nebraska</th></tr>
    <tr><td><strong>Field size</strong></td><td>Most variable (1–260 ac)</td><td>Largest (119 ac avg)</td><td>Smallest (52 ac avg)</td></tr>
    <tr><td><strong>Crop diversity</strong></td><td>Highest (0.354)</td><td>Lowest (0.152)</td><td>Intermediate (0.242)</td></tr>
    <tr><td><strong>Temperature</strong></td><td>Moderate (21.5°C)</td><td>Coolest (20.8°C)</td><td>Hottest (23.0°C)</td></tr>
    <tr><td><strong>Precipitation</strong></td><td>Intermediate (451mm)</td><td>Wettest (488mm)</td><td>Driest (403mm)</td></tr>
    <tr><td><strong>GDD</strong></td><td>1,763</td><td>1,663</td><td>2,006</td></tr>
    <tr><td><strong>GDD-Precip correlation</strong></td><td>Weak positive</td><td>Strong negative</td><td>Strong negative</td></tr>
  </table>
</div>

<h2>8. Limitations, Missing Data, and Assumptions</h2>
<div class="card">
  <div class="limitation">
    <strong>Weather data resolution:</strong> NASA POWER provides county-level gridded data. Fields within the same grower share very similar weather values (2–4 unique temperature values across 10 fields). This means field-level weather differences are minimal and may not reflect true microclimatic variation.
  </div>
  <div class="limitation">
    <strong>CDL pixel count:</strong> Small fields (e.g., 1–5 acres) have few CDL pixels, making crop percentages noisy. Some Illinois fields classified as "Grass/Pasture" may reflect OSM tagging rather than active cropland.
  </div>
  <div class="limitation">
    <strong>Center-pivot irrigation:</strong> York County, NE is known for center-pivot irrigation, but this is not captured in the NASA POWER precipitation data. Actual crop water stress may be lower than implied by rainfall alone.
  </div>
  <div class="limitation">
    <strong>Five-year window:</strong> 2021–2025 may not capture long-term climate trends or extreme events. The 2022–2023 drought in the western Corn Belt may bias Nebraska averages.
  </div>
  <div class="note">
    <strong>Soil analysis:</strong> SSURGO soil data was available in the pipeline but was explicitly excluded from this analysis per assignment requirements. Soil properties (texture, drainage, organic matter) would substantially explain yield and crop-choice differences but are not part of this report.
  </div>
</div>

</div>

<footer>
  <p>Generated from My Farm Advisor <code>eda-field-compare</code> subskill outputs</p>
  <p>Assignment 2 — Branch: assignment-2</p>
</footer>

</body>
</html>
'''

    # Write HTML
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        f.write(html)

    size_kb = OUTPUT_PATH.stat().st_size / 1024
    print(f"\n  Saved: {OUTPUT_PATH}")
    print(f"  Size: {size_kb:.1f} KB")
    print(f"  Images embedded: {len(images)}")
    print("\n  Done.")


if __name__ == '__main__':
    main()
