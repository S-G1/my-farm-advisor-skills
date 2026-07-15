# Provenance

## Source

This skill was created as **Assignment 3** for the My Farm Advisor fork.
It is original work that builds on the existing My Farm Advisor data-pipeline
runtime contracts, path conventions, and satellite/weather ingest assets.

## Dependencies

- My Farm Advisor data-pipeline runtime (`lib/paths.py`, `lib/nasa_power.py`, `lib/satellite_imagery.py`)
- NASA POWER daily weather CSV schema
- CDL raster products from NASS
- Sentinel-2 L2A scenes from Microsoft Planetary Computer

## Asset Policy

- Generated dashboard PNGs and event JSON files are **runtime-only assets**.
- They must not be committed to Git.
- They live under `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/...` per the data-pipeline runtime contract.
