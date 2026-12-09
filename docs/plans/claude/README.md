# point-eo improvement plans

Analysis of the `dev` branch at `e957f20`, 2026-12-08.

## Status

- **0.1.1 (2026-12-08):** plan 01 steps 1–3 and the *now* items of plan 02, plus B16. CI passes on Linux and Windows.
- **0.2.0 (unreleased, 2026-12-08):** plan 03, the `predict` rewrite, on `dev`. Pushed with the changes below; CI passes on Linux and Windows at `370f307`.
- **0.2.0, continued (2026-12-08):** TPOT and the logistic regression coefficients removed, scikit-learn upgraded, and steps 1–3 of plan 04 (CLI, `tables.py`, `analysis` split) with the reporting items of plan 05.
- **0.2.0, continued (2026-12-09):** plan 04 step 4, the model bundle (`point_eo.model`, `analysis --class_table`).
- **0.2.0, continued (2026-12-09):** plan 04 step 5: `sampling`, `selection`, `scripts/` renamed to `cli/`, and `feature_selection` importance on held-out folds (plan 05).
- **0.2.0, continued (2026-12-09):** plan 04 step 6: public API in `__init__.py` (lazy), `__version__` from metadata, the notebook trains with the library. Plan 04's steps are all done.
- **0.2.0, continued (2026-12-09):** `--target`/`--features`, `--cv spatial_blocks|group` and `sample_raster --coords` (plans 04–05).
- **0.2.0, continued (2026-12-09):** plan 06: unused dependencies removed, lower bounds, CI wheel job, `demo.md` fixes and data requirements, `docs_fin.md` shortened.
- **0.2.0, continued (2026-12-09):** CI passes on Linux and Windows at `22658af` including the wheel job; the README installs with plain `pip`; the demo's CORINE legend is verified (Finnish 20 m raster values).
- **0.2.0, continued (2026-12-09):** class table `label` column and `data/demo_classes.csv`, `data/make_demo_raster.py` and the unmasked demo raster, regenerated figures (`docs/make_figures.py`), version 0.2.0 and the changelog. The notebook's code cells run.
- **0.2.0, continued (2026-12-09):** plan 01 steps 4–5: ruff (lint and format, whole repository) and ty (`src/`) as pixi tasks and a CI `lint` job; the codebase is clean under both.
- **Next:** merge `dev` into `main` by pull request and tag 0.2.0; test the commands of the guide in CI (plan 06).

## Summary

At the time of the analysis:


The pipeline runs and all 11 tests pass, but the tests only check that nothing raises. Running the commands on the demo data showed that several of them **produce wrong output with exit code 0**:

- `predict` drops the first pixel column of the raster and writes probabilities for 99.9 % of the nodata pixels.
- `predict` relabels the raster's CRS (`EPSG:25835` in, `EPSG:3067` out, with the demo raster of that commit, since replaced).
- `predict` with the wrong number of bands succeeds and produces no tiles.
- `sample_raster` with points in a different CRS writes a table of zeros.
- `postprocess_prediction` labels pixels without a prediction as class 0.

These matter more than any restructuring, because users cannot see them.

## Plans

| # | Plan | Content | Size |
|---|------|---------|------|
| 01 | [Tests and tooling](01-tests-and-tooling.md) | Fixtures, assertions, ruff, CI | S–M |
| 02 | [Correctness bugs](02-correctness-bugs.md) | Verified bugs with fixes | M |
| 03 | [Prediction pipeline](03-prediction-pipeline.md) | Rewrite of `predict` and post-processing, geospatial handling, performance | L |
| 04 | [Architecture](04-architecture.md) | Library API, CLI, model bundle, logging | L |
| 05 | [ML methodology](05-ml-methodology.md) | Validation, feature selection, AutoML | M |
| 06 | [Dependencies, repository, docs](06-dependencies-repo-docs.md) | Version pins, GDAL, demo data, documentation | M |

## Suggested order

1. **01, steps 1–3.** Synthetic fixtures and a CI run. This is the safety net for everything else.
2. **02, the "patch now" items.** Small, independent fixes. Releasable as 0.1.1.
3. **03.** The `predict` rewrite. It removes the remaining `predict` bugs, so do not patch the old grid code first.
4. **04**, one command at a time, together with the related items of **05**.
5. **06.** Remove TPOT, lift the version pins once the tests generate their own models, and finish the demo data.

Steps 3–5 change outputs or flags and belong in a 0.2.0 release with a migration note.

## Decisions

### Made (2026-12-08)

- All demo and test files can be replaced in the next release. The demo keeps its area and CORINE points, with a Sentinel-2 raster in `EPSG:3067`.
- TPOT is removed in the coming releases.
- The *now* fixes are released as 0.1.1, before the 0.2.0 rewrite.
- A pixel is nodata only when *all* its bands are nodata.
- Old `.pkl` models do not need to keep loading.
- All class labels are treated as strings, including numbers. The class raster stores numbered codes and carries the names ([class codes](03-prediction-pipeline.md#class-codes)).
- Nothing reads the current `_S.tif` indices or `uint16` probabilities. Output formats may change, with a warning that they differ from 0.1.0.
- `predict --cell_size`, `--cell_buffer`, `--crs`, `--start_index` and `--calculate_empty` are removed, without deprecated aliases.
- The raster attribute table is written when the GDAL Python bindings are installed; they are not required.
- `predict` writes probabilities, classes and confidence by default.
- CLI flags may be renamed in 0.2.0; the old spellings work for one release as hidden aliases.
- `analysis` writes each run into its own folder.
- TPOT was removed before the architecture work, not after it.
- 0.x releases may contain breaking changes. Whether to aim for 1.0.0 is open.
- The logistic regression coefficient importances are removed.

### Open

| Question | Affects | Recommendation |
|----------|---------|----------------|
| Release as 0.2.0 or aim for 1.0.0? | all | 0.2.0 now, 1.0.0 when the model bundle and public API have settled |
| Is plain `pip install` (without conda) a goal? | 03, 06 | Yes. It becomes possible once `osgeo` and `gdalbuildvrt` are gone |
| Rewrite git history to remove large files? | 06 | Only if everyone with a clone or fork agrees |

## How the findings were checked

Bugs marked **reproduced** in plan 02 were triggered by running the code on a copy of the repository data (Linux/WSL2, 16 cores, the locked pixi environment: scikit-learn 1.5.2, rasterio 1.5.2, pandas 3.1, GDAL 3.13). Items marked **by reading** follow from the source and were not executed. Windows was not tested.
