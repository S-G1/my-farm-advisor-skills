---
name: field-year-dashboard
description: >
  Generate an aligned weather-and-NDVI dashboard for a single field-year.
  Confirms the CDL crop-year selection, aligns daily weather and sparse NDVI
  on a shared date axis, detects notable weather and NDVI events, and renders
  a multi-panel figure with annotations and callouts.
version: 1.0.0
author: Student / My Farm Advisor
metadata:
  skill-author: Student / My Farm Advisor
  skill-version: "1.0.0"
  tags: [dashboard, weather, ndvi, sentinel, field-year, alignment]
---

# Field-Year Dashboard

Use this skill when you need a **single, aligned view of weather and NDVI** for one field in one growing season. It is a focused, reusable workflow built on top of the My Farm Advisor data-pipeline runtime.

## Start Here

- Read [README.md](README.md) for the human guide, prerequisites, and invocation.
- Read [GUIDE.md](GUIDE.md) for the detailed workflow steps, event-detection rules, and output formats.
- See [examples/example_invocation.md](examples/example_invocation.md) for a copy-paste CLI example.

## Routing Notes

- Invoke this skill for **field-year dashboards**, **weather-and-NDVI alignment**, **growing-season event detection**, or **annotated time-series plots**.
- It expects the data-pipeline runtime to already contain downloaded weather and satellite scenes for the requested field and year.
- It does not download new data; it consumes what the pipeline has staged.
- Generated dashboard images and event JSON are runtime assets and must stay out of Git.

## Safe Edit Scope

- Keep changes inside `my-farm-advisor/eda/field-year-dashboard/` unless explicitly asked to extend the skill.
- Do not duplicate data-pipeline ingest or reporting logic here; import `lib.paths` and `lib.nasa_power` from the runtime copy.
