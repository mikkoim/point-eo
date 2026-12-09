# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

`point-eo` is a CLI and Python library for training classifiers on point-sampled Earth observation data and running them over large rasters.

## Environment

The environment is managed with pixi; everything is configured in `pyproject.toml` and locked in `pixi.lock`. GDAL comes from conda-forge. The Python `osgeo` bindings are optional: only `postprocess.write_attribute_table` imports them, and it does nothing without them.

Runtime dependencies are listed twice (with lower bounds, which are untested guesses; `rioxarray` and `xarray` are only the `notebook` extra in `[project]`, `dask` and `scipy` are not used): `[project] dependencies` (for pip users, without GDAL) and `[tool.pixi.dependencies]` (conda-forge, takes precedence). Add new ones to both.

`ipykernel` (conda-forge, `[tool.pixi.feature.dev.dependencies]`, also in the `notebook` extra) lets VS Code run `docs/demo_notebook.ipynb`: after `pixi install`, pick the interpreter `.pixi/envs/default/bin/python` as the kernel.

No dependency has an upper version limit; only Python has one (`<3.13`, not retested). Tests train their own models, so do not commit pickles.

## Commands

```bash
pixi install
pixi run point-eo --help
pixi run point-eo <command> --help

pixi run test                                          # all tests
pixi run pytest -m "not slow"                          # synthetic data only, fast
pixi run pytest tests/test_predict.py::test_prediction_runs  # single test

pixi run python benchmarks/benchmark_predict.py        # workers and tile sizes on the demo raster
```

```bash
pixi run lint            # ruff check .
pixi run format          # ruff format . (format-check only checks)
pixi run typecheck       # ty check src
```

ruff (rules `E,F,I,B,UP,PTH,NPY,PD,SIM,RUF`, line length 88, `py310`; configured in `pyproject.toml`) checks and formats the whole repository, tests and notebook included. ty checks `src/` only and must stay clean: rasterio has no type stubs, so a few false positives carry a targeted `# ty: ignore[rule]` with the reason (`make_window` in `inference.py` wraps `Window(...)` for that). The first `ruff format` pass is listed in `.git-blame-ignore-revs` (`git config blame.ignoreRevsFile .git-blame-ignore-revs`). CI (`.github/workflows/test.yml`) runs a `lint` job (ruff and ty, Linux), `pixi run test` on Linux and Windows, and a `wheel` job that pip installs the built wheel in a plain Python 3.12 and runs the fast tests on it.

## Tests

- `tests/conftest.py` generates a small raster (in `EPSG:32635`, not the CLI default), points, a training table and a model. `run_cli(...)` calls `cli.main` with a list of arguments. Add new behaviour tests on these, not on the demo data.
- Known bugs are `xfail(strict=True)` tests: remove the mark together with the fix. There are none at the moment.
- `test_training.py` covers `analysis` and `feature_selection`, `test_splits.py` `--target`/`--features`, `--cv` and `sample_raster --coords`, `test_pipeline.py` the commands chained with default arguments.
- `test_sampling.py` covers the library side of `sample_raster` and `set_band_descriptions`; `test_sample_raster.py` the command.
- `test_model.py` covers the bundle: what `analysis` stores, wrapping bare classifiers, class tables, and the checks `predict` makes.
- `test_predict.py` tests the command (only its `predict()` helper depends on the output format), `test_inference.py` and `test_class_outputs.py` the library behind it.
- `test_api.py` covers the public API and `__version__`.
- `tests/test_all.py` (marked `slow`) are smoke tests on the demo data that only check that nothing raises. Their model is trained from the table in `tests/data/analysis/`.
- Tests write only to temporary directories.

## Architecture

Library code is in `src/point_eo/` (plan 04), commands in `src/point_eo/cli/`. `__init__.py` is the public API (`__all__`): names are imported lazily through `__getattr__`, so add a new public name to `_PUBLIC` there, and keep heavy imports out of its top level (`tests/test_api.py` checks this). `__version__` is read from the installed package's metadata; the version lives only in `pyproject.toml`, and an editable install must be reinstalled (`pixi install`) to see a change. The library uses `logging` and raises exceptions; the commands print and set up log handlers (`cli/common.py: log_handlers`).

- `inference` (`predict_array`, `predict_raster`) imports `postprocess` (output formats, class codes, COG writing), not the other way round.
- `sampling` (`sample_raster` returns `SampledPoints`; `sample_points`), `selection` (`select_features`), `model` (`ModelBundle`, `load_model`: what `analysis` saves and `predict` checks), `tables` (read and check training tables: target, features and extra columns), `training` (random forest, cross-validation, `spatial_blocks`), `evaluation` (metrics as JSON-ready data), `plots` (returns `matplotlib.figure.Figure`, no pyplot), `importance` (permutation importance, `importance_frame`, `importance_ranking`). `postprocess.set_band_descriptions` renames bands. A class table (`code,name[,label][,color]`, `read_class_table`) maps the training label `name` to a code; `label` is the name shown in the class raster, `_classes.csv` and the QML (default `name`), and `ClassEntry` has the fields `code, name, color, label`. The command modules only parse arguments, call the library and write files.

`cli/__init__.py` collects the modules in `COMMANDS`; a new command is added there. Each module has `add_args(subparsers)`, which sets `func`, and may have `ALIASES = {old_flag: new_flag}` for deprecated spellings. **Command modules import only the standard library and `cli.common` at the top**; heavy imports go inside functions (`test_cli.py` checks this). Abbreviated arguments are disabled.

The commands form a pipeline connected only by files:

1. `sample_raster`: point geometries (`--points`) + raster → CSV and GeoJSON. **The first CSV column is the target**, the remaining columns are features in raster band order; `--coords` appends `x` and `y` (raster CRS), which are not features. Points are reprojected to the raster CRS; points outside the raster or on nodata are dropped. A pixel is nodata only when **all** its bands are nodata.
2. `analysis`: CSV → a run folder `<out_folder>/<prefix>__<table>__<time>/` with `model.pkl` (a pickled `ModelBundle`: the forest refit on all data, class and feature names, optional class table from `--class_table`, versions, metadata), `label_map.txt` (`bundle.classes`, one per line), `metrics.json`, figures and `run.log`. All class labels are strings, so numbers sort as text; a missing target is an error.
   - `--target`/`--features` pick other columns than the default (first column target, all others features). `--cv spatial_blocks|group` (`cli.common.add_cv_args`, `cv_groups`) splits folds by `--block_size` squares of `--x_column`/`--y_column` or by `--group_column`; those columns are read as `TrainingTable.extra` and are never features. Without `--cv`, columns named `x` and `y` are features and a warning says so.
   - `feature_selection` is a side branch that only reports on feature importance (flat output files; permutation importance on held-out cross-validation folds, optional sequential selection).
3. `predict`: pickle + raster (a bundle or a bare fitted classifier, which is wrapped; a wrong band count is an error, differing band descriptions or library versions warn) → Cloud Optimized GeoTIFFs `_C` (probabilities), `_S` (class codes) and `_M` (confidence), plus `_classes.csv` and `_S.qml`, named `<raster>__<model>` (a `model.pkl` is named after its folder). Pixel windows are classified in threads, each writing a tile to `<name>_tiles`; a rerun reuses the tiles if `manifest.json` matches, so bump `TILE_FORMAT` in `inference.py` when tile contents change. A pixel is nodata when all bands are nodata. The grid and CRS are the input's (cropped to the bounds of `--extent`). Existing outputs are not replaced without `--overwrite`.
4. `postprocess_prediction` makes `_S` and `_M` again from a `_C` raster; `set_band_description` renames bands from a label map. Both are optional.

Band order of `_C` equals label map order (`model.classes_`). Values in `_S` are class codes: numbered from 1 with digit-only names in numeric order, or from `--class_table`. Probabilities and confidence are integers with a band scale (`uint8`: 0–254, nodata 255).

Permutation importance in `analysis` is always seeded with 42, not with `--random_seed`.

## Refactoring plans

The library is being rewritten. `docs/plans/claude/` holds the analysis and plans; start from its `README.md`. `02-correctness-bugs.md` lists known bugs (IDs `B1`–`B35`). 0.1.1 fixed everything marked *now* plus B16, the `predict` rewrite (plan 03, for 0.2.0) fixed B9–B14, B19 and B35, and plan 04 steps 1–3 fixed B30–B32. Check it before assuming current behaviour is intended, and update it when a bug is fixed. Plan 04 step 4 (model bundle) is done. Plan 04 step 5 is done (logic moved out of the commands, `scripts/` renamed `cli/`). Step 6 is done (public API in `__init__.py`, notebook). `--target`/`--features` and spatial cross-validation are done. Plan 06 is done except testing the guide's commands in CI (dependencies, CI wheel job, `demo.md` and `docs_fin.md` fixes, demo class table, raster script, figures). The Windows wheel job passes, so the README installs with plain `pip`. The demo's `corine` values are values of the Finnish 20 m Corine 2018 raster (verified against it, see plan 06); `data/demo_classes.csv` names them. `data/make_demo_raster.py` downloads the demo raster from the Paituli STAC, and `docs/make_figures.py` draws the figures of `demo.md` from a demo run. The version is 0.2.0 and `changelog.md` is dated. Plan 01 steps 4 and 5 are done with ruff and ty (see Commands). Left: merging `dev` into `main` and tagging the release (not done), and testing the guide's commands in CI. The Finnish guide `docs/docs_fin.md` is a short quick start linking to `demo.md`; the README keeps the `sykefi/point-eo` URL. TPOT has been removed. Decided: 0.x releases may break compatibility (1.0.0 timing is open); old `.pkl` models need not keep loading; from 0.2.0 all class labels are treated as strings, with numbered codes in the class raster; output formats may change with a warning that they differ from 0.1.0. All demo and test data can be replaced, but the demo keeps its area and CORINE points. The demo raster is the Syke 2018 mosaic window in `EPSG:3067`, nodata 0 declared, no masking (the service has data outside Finland). It is not tracked: `pixi run demo-data` (`data/make_demo_raster.py`, needs a network, leaves an existing file alone) downloads it, `pixi run test` depends on that task, and `tests/test_all.py` skips without the raster. The notebook writes `docs/predict_output/` (ignored). `../fingeo-dev` has fetchers for Finnish data; do not add it as a dependency. Other decisions in the plans' `README.md` are still open.

## Documentation and releases

User-facing command docs are in `docs/demo.md` (plus `docs/docs_fin.md`, a short Finnish quick start, and a Python API notebook, `docs/demo_notebook.ipynb`, which calls `predict_array` and `predict_raster`; no Jupyter in the environment, so check it by executing its code cells). Release notes go in `changelog.md`, with the version in `pyproject.toml` only. The notebook imports from `point_eo` (the public API) and trains with the library. Work happens on `dev` and is merged to `main` by pull request.

## Other instructions

Update CLAUDE.md after every session.
Ask clarifying questions before committing to an implementation.
Do not add Claude to commits.
