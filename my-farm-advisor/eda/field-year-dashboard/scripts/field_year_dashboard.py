#!/usr/bin/env python3
"""
field_year_dashboard.py

Generate an aligned weather-and-NDVI dashboard for a single field-year.

Reads from the data-pipeline runtime tree and writes a PNG dashboard plus
a JSON sidecar of detected events under the field's derived/reports/ path.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from rasterio.mask import mask
from rasterio.warp import Resampling, reproject

# Resolve runtime paths so we can import data-pipeline lib modules
_CHECKOUT_ROOT = Path(__file__).resolve().parents[4]
_RUNTIME_LIB = _CHECKOUT_ROOT / "my-farm-advisor" / "data-pipeline" / "src" / "scripts" / "lib"
if str(_RUNTIME_LIB) not in sys.path:
    sys.path.insert(0, str(_RUNTIME_LIB))

from runtime_paths import resolve_runtime_paths  # noqa: E402

_RUNTIME_PATHS = resolve_runtime_paths()
_RUNTIME_BASE = _RUNTIME_PATHS.runtime_base
_SCRIPTS_LIB = _RUNTIME_PATHS.runtime_scripts / "lib"
if str(_SCRIPTS_LIB) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_LIB))

from paths import (  # noqa: E402
    DATA_ROOT,
    farm_boundary_path,
    field_boundary_path,
    field_derived_dir,
    field_reports_dir,
    field_satellite_dir,
    field_weather_path,
    shared_cdl_conus_raster_path,
    shared_cdl_raster_dir,
    shared_cdl_state_raster_path,
)
from satellite_imagery import write_single_band_raster  # noqa: E402

_CROP_CODE = {"corn": 1, "soybean": 5, "soybeans": 5, "wheat": 24, "cotton": 2}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Field-Year Weather & NDVI Dashboard")
    parser.add_argument("--grower-slug", default=os.environ.get("AG_GROWER_SLUG", "default-grower"))
    parser.add_argument("--farm-slug", default=os.environ.get("AG_FARM_SLUG", "default-farm"))
    parser.add_argument("--field-id", required=True, help="Field ID (e.g. osm-889020586)")
    parser.add_argument("--year", type=int, required=True, help="Calendar year to analyze")
    parser.add_argument("--crop", default="soybean", choices=list(_CROP_CODE.keys()))
    parser.add_argument("--sensor", default="sentinel", choices=["sentinel", "landsat"])
    return parser.parse_args()


def _resolve_field_slug(grower_slug: str, farm_slug: str, field_id: str) -> str | None:
    inventory_path = (
        DATA_ROOT
        / "growers"
        / grower_slug
        / "farms"
        / farm_slug
        / "manifests"
        / "field-inventory.csv"
    )
    if not inventory_path.exists():
        return None
    df = pd.read_csv(inventory_path)
    if not {"field_id", "field_slug"}.issubset(df.columns):
        return None
    match = df.loc[df["field_id"].astype(str) == str(field_id), "field_slug"]
    return str(match.iloc[0]) if not match.empty else None


def _load_weather(grower_slug: str, farm_slug: str, field_slug: str, year: int) -> pd.DataFrame:
    wpath = field_weather_path(grower_slug, farm_slug, field_slug)
    if not wpath.exists():
        raise FileNotFoundError(f"Weather CSV not found: {wpath}")
    df = pd.read_csv(wpath, parse_dates=["date"])
    df = df[df["date"].dt.year == year].copy()
    df = df.sort_values("date").reset_index(drop=True)
    return df


def _load_boundary(grower_slug: str, farm_slug: str, field_id: str) -> gpd.GeoDataFrame:
    # Prefer per-field boundary; fall back to farm boundary + filter
    boundary_path = farm_boundary_path(grower_slug, farm_slug)
    if not boundary_path.exists():
        raise FileNotFoundError(f"Farm boundary not found: {boundary_path}")
    gdf = gpd.read_file(boundary_path)
    gdf["field_id"] = gdf["field_id"].astype(str)
    match = gdf[gdf["field_id"] == str(field_id)]
    if match.empty:
        raise ValueError(f"Field ID {field_id} not found in farm boundary")
    return match.copy()


def _resolve_cdl_raster(year: int, state_fips: str | None) -> Path:
    if state_fips:
        spath = shared_cdl_state_raster_path(year, state_fips)
        if spath.exists():
            return spath
    cpath = shared_cdl_conus_raster_path(year)
    if cpath.exists():
        return cpath
    raise FileNotFoundError(f"CDL raster for {year} not found")


def _read_resampled_like(source_path: Path, reference_path: Path, *, resampling: Resampling) -> np.ndarray:
    import rasterio

    with rasterio.open(reference_path) as ref_src, rasterio.open(source_path) as src:
        destination = np.full((ref_src.height, ref_src.width), np.nan, dtype="float32")
        reproject(
            source=rasterio.band(src, 1),
            destination=destination,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=ref_src.transform,
            dst_crs=ref_src.crs,
            resampling=resampling,
        )
    return destination


def _confirm_cdl_crop(
    boundary_gdf: gpd.GeoDataFrame,
    cdl_path: Path,
    crop_code: int,
) -> float:
    import rasterio
    from rasterio.features import geometry_mask

    with rasterio.open(cdl_path) as src:
        boundary_proj = boundary_gdf.to_crs(src.crs)
        cdl_array = src.read(1).astype("float32")
        field_mask = geometry_mask(
            boundary_proj.geometry,
            transform=src.transform,
            invert=True,
            out_shape=(src.height, src.width),
        )
    valid = cdl_array[field_mask]
    if valid.size == 0:
        return 0.0
    crop_pixels = (np.rint(valid).astype("int32") == crop_code).sum()
    return float(crop_pixels / valid.size * 100)


def _load_sensor_manifest(grower_slug: str, farm_slug: str, field_slug: str, sensor: str) -> dict[str, Any]:
    manifest_path = field_satellite_dir(grower_slug, farm_slug, field_slug) / sensor / "manifest.json"
    if not manifest_path.exists():
        return {}
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _extract_ndvi_series(
    manifest: dict[str, Any],
    boundary_gdf: gpd.GeoDataFrame,
    crop_code: int,
    cdl_path: Path,
    year: int,
) -> pd.DataFrame:
    import rasterio
    from rasterio.features import geometry_mask

    rows: list[dict[str, Any]] = []
    for entry in manifest.get("years", []):
        if int(entry.get("year", 0)) != year:
            continue
        for scene in entry.get("scenes", []):
            ndvi_tif = scene.get("ndvi_tif")
            scene_date = scene.get("scene_date")
            if not ndvi_tif or not scene_date:
                continue
            ndvi_path = DATA_ROOT / str(ndvi_tif)
            if not ndvi_path.exists():
                continue

            with rasterio.open(ndvi_path) as src:
                boundary_proj = boundary_gdf.to_crs(src.crs)
                ndvi_array = src.read(1).astype("float32")
                field_mask = geometry_mask(
                    boundary_proj.geometry,
                    transform=src.transform,
                    invert=True,
                    out_shape=(src.height, src.width),
                )

            cdl_array = _read_resampled_like(cdl_path, ndvi_path, resampling=Resampling.nearest)
            crop_mask = (
                field_mask
                & np.isfinite(ndvi_array)
                & np.isfinite(cdl_array)
                & (np.rint(cdl_array).astype("int32") == crop_code)
            )
            values = ndvi_array[crop_mask]
            if values.size == 0:
                continue
            rows.append(
                {
                    "date": pd.Timestamp(scene_date),
                    "mean_ndvi": float(np.nanmean(values)),
                    "scene_id": scene["scene_id"],
                    "cloud_cover": scene.get("cloud_cover"),
                }
            )

    if not rows:
        return pd.DataFrame(columns=["date", "mean_ndvi", "scene_id", "cloud_cover"])
    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    return df


def _build_daily_axis(year: int) -> pd.DataFrame:
    dates = pd.date_range(start=f"{year}-01-01", end=f"{year}-12-31", freq="D")
    return pd.DataFrame({"date": dates})


def _calc_gdd(t_min: pd.Series, t_max: pd.Series, base: float = 10.0, cap: float = 30.0) -> pd.Series:
    t_avg = ((t_min + t_max) / 2).clip(upper=cap)
    return (t_avg - base).clip(lower=0)


def _detect_weather_events(weather_df: pd.DataFrame) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    df = weather_df.copy()
    if df.empty:
        return events

    # Heavy rain
    heavy = df[df["PRECTOTCORR"] >= 25.0].copy()
    for _, row in heavy.iterrows():
        events.append(
            {
                "type": "heavy_rain",
                "date": row["date"].strftime("%Y-%m-%d"),
                "value": round(float(row["PRECTOTCORR"]), 1),
                "caption": f"Heavy rain: {row['PRECTOTCORR']:.1f} mm",
            }
        )

    # Hot days
    hot = df[df["T2M_MAX"] >= 35.0].copy()
    for _, row in hot.iterrows():
        events.append(
            {
                "type": "hot_day",
                "date": row["date"].strftime("%Y-%m-%d"),
                "value": round(float(row["T2M_MAX"]), 1),
                "caption": f"Hot day: {row['T2M_MAX']:.1f}°C",
            }
        )

    # Cool periods (3-day rolling mean T2M <= 10)
    df["t2m_roll3"] = df["T2M"].rolling(window=3, min_periods=3).mean()
    cool = df[df["t2m_roll3"] <= 10.0].copy()
    # Deduplicate contiguous runs to one event per run
    if not cool.empty:
        cool = cool.sort_values("date").reset_index(drop=True)
        run_start = cool.iloc[0]["date"]
        prev_date = run_start
        for _, row in cool.iloc[1:].iterrows():
            if (row["date"] - prev_date).days > 1:
                events.append(
                    {
                        "type": "cool_period",
                        "date": run_start.strftime("%Y-%m-%d"),
                        "value": round(float(row["t2m_roll3"]), 1),
                        "caption": f"Cool period starts {run_start.strftime('%Y-%m-%d')}",
                    }
                )
                run_start = row["date"]
            prev_date = row["date"]
        # last run
        events.append(
            {
                "type": "cool_period",
                "date": run_start.strftime("%Y-%m-%d"),
                "value": round(float(cool.iloc[-1]["t2m_roll3"]), 1),
                "caption": f"Cool period starts {run_start.strftime('%Y-%m-%d')}",
            }
        )

    return events


def _detect_ndvi_events(ndvi_df: pd.DataFrame) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    if len(ndvi_df) < 2:
        return events
    diffs = ndvi_df["mean_ndvi"].diff().dropna()
    for idx, delta in diffs.items():
        date = ndvi_df.loc[idx, "date"]
        if delta <= -0.15:
            events.append(
                {
                    "type": "ndvi_dip",
                    "date": date.strftime("%Y-%m-%d"),
                    "value": round(float(delta), 3),
                    "caption": f"NDVI dip: {delta:.2f}",
                }
            )
        elif delta >= 0.10:
            events.append(
                {
                    "type": "rapid_ndvi_increase",
                    "date": date.strftime("%Y-%m-%d"),
                    "value": round(float(delta), 3),
                    "caption": f"Rapid NDVI increase: +{delta:.2f}",
                }
            )
    return events


def _render_dashboard(
    daily_df: pd.DataFrame,
    ndvi_df: pd.DataFrame,
    events: list[dict[str, Any]],
    cdl_pct: float,
    field_id: str,
    year: int,
    crop: str,
    output_png: Path,
) -> None:
    fig = plt.figure(figsize=(16, 14))
    fig.patch.set_facecolor("#fafaf9")
    fig.suptitle(
        f"{crop.title()} Field-Year Dashboard — {field_id} ({year})",
        fontsize=16,
        fontweight="bold",
        y=0.98,
    )

    gs = fig.add_gridspec(5, 1, hspace=0.32, height_ratios=[0.18, 1.0, 1.0, 1.0, 1.0])

    # Caption / insight box at top
    ax_cap = fig.add_subplot(gs[0])
    ax_cap.axis("off")

    # Build concise insight bullets from events
    insights: list[str] = []
    heavy = [e for e in events if e["type"] == "heavy_rain"]
    ndvi_inc = [e for e in events if e["type"] == "rapid_ndvi_increase"]
    ndvi_dip = [e for e in events if e["type"] == "ndvi_dip"]
    if ndvi_inc:
        insights.append(
            f"• {ndvi_inc[0]['date']}: Rapid NDVI increase ({ndvi_inc[0]['value']:+.2f}) follows spring rain and warming."
        )
    if ndvi_dip:
        insights.append(
            f"• {ndvi_dip[0]['date']}: NDVI drops sharply ({ndvi_dip[0]['value']:.2f}) as cool periods begin and GDD stalls."
        )
    if heavy:
        top3 = sorted(heavy, key=lambda e: e["value"], reverse=True)[:3]
        rain_str = ", ".join(f"{e['date'][-5:]} ({e['value']:.1f} mm)" for e in top3)
        insights.append(f"• Top rain events: {rain_str}.")
    total_gdd = float(daily_df["gdd_cumsum"].iloc[-1]) if not daily_df.empty else 0.0
    insights.append(f"• Season GDD: {total_gdd:.0f} °C·days.")

    caption_text = "Key insights (scan vertically across panels):\n" + "\n".join(insights)
    ax_cap.text(
        0.01,
        0.5,
        caption_text,
        transform=ax_cap.transAxes,
        fontsize=9,
        va="center",
        ha="left",
        color="#1e293b",
        linespacing=1.5,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#f1f5f9", edgecolor="#94a3b8"),
    )

    # Panel 1: NDVI
    ax1 = fig.add_subplot(gs[1])
    ax1.set_facecolor("#ffffff")
    if not ndvi_df.empty:
        ax1.plot(ndvi_df["date"], ndvi_df["mean_ndvi"], color="forestgreen", linewidth=1.2, alpha=0.6)
        ax1.scatter(ndvi_df["date"], ndvi_df["mean_ndvi"], color="darkgreen", s=35, zorder=5, label="Soybean-mean NDVI")
    ax1.set_ylabel("NDVI", fontsize=10)
    ax1.set_xlabel("")
    ax1.set_title("NDVI — Soybean canopy development", fontsize=11, fontweight="bold", loc="left", pad=6)
    ax1.xaxis.set_major_locator(mdates.MonthLocator())
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax1.tick_params(axis="x", labelbottom=False)
    ax1.grid(True, alpha=0.25)
    ax1.set_ylim(-0.1, 1.0)
    ax1.legend(loc="upper left", fontsize=8)

    # NDVI event annotations
    for ev in events:
        if ev["type"] in ("ndvi_dip", "rapid_ndvi_increase"):
            ed = pd.Timestamp(ev["date"])
            ndvi_val = ndvi_df.loc[ndvi_df["date"] == ed, "mean_ndvi"]
            if not ndvi_val.empty:
                ax1.annotate(
                    ev["caption"],
                    xy=(ed, ndvi_val.values[0]),
                    xytext=(10, 15 if ev["type"] == "rapid_ndvi_increase" else -20),
                    textcoords="offset points",
                    fontsize=7.5,
                    color="darkgreen" if ev["type"] == "rapid_ndvi_increase" else "darkorange",
                    arrowprops=dict(
                        arrowstyle="->",
                        color="darkgreen" if ev["type"] == "rapid_ndvi_increase" else "darkorange",
                        lw=0.8,
                    ),
                )

    # CDL validation text box inside NDVI panel
    ax1.text(
        0.98,
        0.98,
        f"CDL {year}: {cdl_pct:.1f}% {crop.lower()} pixels",
        transform=ax1.transAxes,
        fontsize=9,
        ha="right",
        va="top",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0fdf4", edgecolor="#166534"),
    )

    # Panel 2: Precipitation
    ax2 = fig.add_subplot(gs[2])
    ax2.set_facecolor("#ffffff")
    ax2.bar(daily_df["date"], daily_df["PRECTOTCORR"], color="steelblue", width=1.0, label="Daily precip")
    ax2.set_ylabel("Precipitation (mm)", fontsize=10)
    ax2.set_xlabel("")
    ax2.set_title("Precipitation — Daily totals and cumulative", fontsize=11, fontweight="bold", loc="left", pad=6)
    ax2.xaxis.set_major_locator(mdates.MonthLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax2.tick_params(axis="x", labelbottom=False)
    ax2.grid(True, alpha=0.25, axis="y")

    ax2_cum = ax2.twinx()
    ax2_cum.plot(daily_df["date"], daily_df["precip_cumsum"], color="darkblue", linewidth=1.5, label="Cum. precip")
    ax2_cum.set_ylabel("Cumulative precip (mm)", fontsize=10, color="darkblue")
    ax2_cum.tick_params(axis="y", labelcolor="darkblue")
    ax2_cum.legend(loc="upper left", fontsize=8)

    # Precipitation event annotations
    for ev in events:
        if ev["type"] == "heavy_rain":
            ed = pd.Timestamp(ev["date"])
            val = daily_df.loc[daily_df["date"] == ed, "PRECTOTCORR"].values[0]
            ax2.annotate(
                ev["caption"],
                xy=(ed, val),
                xytext=(10, 15),
                textcoords="offset points",
                fontsize=7.5,
                color="navy",
                arrowprops=dict(arrowstyle="->", color="navy", lw=0.8),
            )

    # Panel 3: Temperature / Extremes
    ax3 = fig.add_subplot(gs[3])
    ax3.set_facecolor("#ffffff")
    ax3.fill_between(
        daily_df["date"],
        daily_df["T2M_MIN"],
        daily_df["T2M_MAX"],
        alpha=0.25,
        color="orange",
        label="Temp range",
    )
    ax3.plot(daily_df["date"], daily_df["T2M"], color="black", linewidth=0.8, label="Mean temp")
    ax3.set_ylabel("Temperature (°C)", fontsize=10)
    ax3.set_xlabel("")
    ax3.set_title("Temperature — Daily extremes and mean", fontsize=11, fontweight="bold", loc="left", pad=6)
    ax3.xaxis.set_major_locator(mdates.MonthLocator())
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax3.tick_params(axis="x", labelbottom=False)
    ax3.grid(True, alpha=0.25)
    ax3.legend(loc="upper left", fontsize=8)

    # Temperature event annotations
    for ev in events:
        if ev["type"] == "hot_day":
            ed = pd.Timestamp(ev["date"])
            ax3.annotate(
                ev["caption"],
                xy=(ed, daily_df.loc[daily_df["date"] == ed, "T2M_MAX"].values[0]),
                xytext=(10, 15),
                textcoords="offset points",
                fontsize=7.5,
                color="darkred",
                arrowprops=dict(arrowstyle="->", color="darkred", lw=0.8),
            )
        elif ev["type"] == "cool_period":
            ed = pd.Timestamp(ev["date"])
            ax3.annotate(
                ev["caption"],
                xy=(ed, daily_df.loc[daily_df["date"] == ed, "T2M_MIN"].values[0]),
                xytext=(10, -20),
                textcoords="offset points",
                fontsize=7.5,
                color="blue",
                arrowprops=dict(arrowstyle="->", color="blue", lw=0.8),
            )

    # Panel 4: Cumulative GDD
    ax4 = fig.add_subplot(gs[4])
    ax4.set_facecolor("#ffffff")
    ax4.plot(daily_df["date"], daily_df["gdd_cumsum"], color="green", linewidth=1.8, label="Cumulative GDD")
    ax4.fill_between(daily_df["date"], 0, daily_df["gdd_cumsum"], alpha=0.12, color="green")
    ax4.set_ylabel("Cumulative GDD (base 10 °C)", fontsize=10)
    ax4.set_xlabel("Month", fontsize=10)
    ax4.set_title("Growing Degree Days — Heat accumulation", fontsize=11, fontweight="bold", loc="left", pad=6)
    ax4.xaxis.set_major_locator(mdates.MonthLocator())
    ax4.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax4.grid(True, alpha=0.25)
    ax4.legend(loc="upper left", fontsize=8)

    output_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_png, dpi=170, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    args = _parse_args()
    print("=" * 60)
    print("Field-Year Dashboard")
    print("=" * 60)

    field_slug = _resolve_field_slug(args.grower_slug, args.farm_slug, args.field_id)
    if not field_slug:
        print(f"skip  {args.field_id} (no field slug in inventory)")
        sys.exit(1)

    print(f"run   {args.field_id} {args.sensor} {args.year}")

    # Load boundary
    boundary_gdf = _load_boundary(args.grower_slug, args.farm_slug, args.field_id)
    state_fips = str(boundary_gdf.get("state_fips", pd.Series()).iloc[0]) if "state_fips" in boundary_gdf.columns else None

    # Load weather
    weather_df = _load_weather(args.grower_slug, args.farm_slug, field_slug, args.year)
    print(f"      Loaded {len(weather_df)} daily weather records")

    # Resolve CDL and confirm crop
    cdl_path = _resolve_cdl_raster(args.year, state_fips)
    crop_code = _CROP_CODE[args.crop]
    cdl_pct = _confirm_cdl_crop(boundary_gdf, cdl_path, crop_code)
    print(f"      CDL {args.year}: {cdl_pct:.1f}% {args.crop} pixels")

    # Load NDVI
    manifest = _load_sensor_manifest(args.grower_slug, args.farm_slug, field_slug, args.sensor)
    ndvi_df = _extract_ndvi_series(manifest, boundary_gdf, crop_code, cdl_path, args.year)
    print(f"      {len(ndvi_df)} NDVI scenes extracted")

    # Build daily axis and align
    daily_axis = _build_daily_axis(args.year)
    daily_df = daily_axis.merge(weather_df, on="date", how="left")
    missing_weather = int(daily_df["T2M"].isna().sum())
    if missing_weather:
        print(f"      warn  {missing_weather} missing weather dates")

    # Calculate metrics
    daily_df["gdd_daily"] = _calc_gdd(daily_df["T2M_MIN"], daily_df["T2M_MAX"])
    daily_df["gdd_cumsum"] = daily_df["gdd_daily"].fillna(0).cumsum()
    daily_df["precip_cumsum"] = daily_df["PRECTOTCORR"].fillna(0).cumsum()

    # Detect events
    weather_events = _detect_weather_events(daily_df.dropna(subset=["T2M"]))
    ndvi_events = _detect_ndvi_events(ndvi_df)
    all_events = sorted(weather_events + ndvi_events, key=lambda e: e["date"])
    print(f"      {len(all_events)} events detected")

    # Render
    reports_dir = field_reports_dir(args.grower_slug, args.farm_slug, field_slug)
    output_png = reports_dir / f"field_year_dashboard_{args.year}.png"
    _render_dashboard(daily_df, ndvi_df, all_events, cdl_pct, args.field_id, args.year, args.crop, output_png)
    print(f"✓ Saved dashboard: {output_png}")

    # Save events JSON
    output_json = reports_dir / f"field_year_dashboard_{args.year}_events.json"
    payload: dict[str, Any] = {
        "field_id": args.field_id,
        "field_slug": field_slug,
        "year": args.year,
        "crop": args.crop,
        "sensor": args.sensor,
        "cdl_crop_pct": round(cdl_pct, 2),
        "missing_weather_dates": missing_weather,
        "ndvi_scenes": len(ndvi_df),
        "events": all_events,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
    }
    output_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"✓ Saved events JSON: {output_json}")

    print("\n✓ Field-year dashboard complete")


if __name__ == "__main__":
    main()
