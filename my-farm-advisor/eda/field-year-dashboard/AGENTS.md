# Local Instructions

## Purpose

This folder owns the **field-year-dashboard** skill: a reusable workflow that
aligns daily weather and sparse NDVI on a shared date axis, detects notable
events, and renders an annotated multi-panel dashboard for a single field-year.

## Safe Edit Scope

Edits should stay inside this folder and its children unless the user explicitly
asks for a broader skill change. Do not change parent `SKILL.md`, sibling EDA
workflows, or root policy from a subskill task unless explicitly requested.

## Read Nearby Docs First

1. Read `README.md` for the overview and quick-start.
2. Read `GUIDE.md` for the detailed workflow, event rules, and output formats.
3. See `examples/example_invocation.md` for a copy-paste CLI example.

## Runtime Paths

The script reads from `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/` and
writes to the same field's `derived/reports/` tree.

## Local Validation

Run `./scripts/validate.sh` from the repository root after structural changes.
Run the script against the runtime data when dependencies are available:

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

## Local-Delta-Only Reminder

This nested AGENTS.md only records instructions that differ from the parent or
root files. Do not duplicate root-wide asset, vendor, or validation policy here
except this pointer to `../../../AGENTS.md`.
