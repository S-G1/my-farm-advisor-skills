# Local Instructions

## Purpose

This folder owns field-level EDA comparison workflows that analyze boundaries, CDL/cropland data, and weather across multiple growers. It produces static visualizations and summary tables for later report assembly.

## Safe edit scope

Edits should stay in this folder and its children unless the user explicitly asks for a broader skill change. Do not change parent `SKILL.md`, sibling EDA workflows, or root policy from a subskill task unless explicitly requested.

## Read nearby docs first

Read `GUIDE.md` first. If routing context is needed, read `../INDEX.md` and `../../SKILL.md`.

## Runtime paths

Scripts read from `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/` and write to `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/eda/eda-field-compare/output/`.

## Local validation

Run `./scripts/validate.sh` from the repository root after structural changes. Test scripts against the runtime data when dependencies are available.

## Local-delta-only reminder

This nested AGENTS.md only records instructions that differ from the parent or root files. Do not duplicate root-wide asset, vendor, or validation policy here except this pointer to `../../../AGENTS.md`.
