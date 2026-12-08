# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

`point-eo` is a CLI and Python library for training classifiers on point-sampled Earth observation data and running them over large rasters.

## Environment

The environment is managed with pixi; everything is configured in `pyproject.toml` and locked in `pixi.lock`. GDAL (Python `osgeo` bindings and the `gdalbuildvrt` binary) comes from conda-forge.

Runtime dependencies are listed twice: `[project] dependencies` (for pip users, without GDAL) and `[tool.pixi.dependencies]` (conda-forge, takes precedence). Add new ones to both.

The version limits are load-bearing:

- `scikit-learn<1.6`: 1.6+ cannot run the pickled test model; 1.8+ breaks `feature_selection` (`liblinear` with multiclass).
- `tpot<1`: `tpot_train.py` uses the 0.12 API (`verbosity`, `fitted_pipeline_`, `export()`).
- `setuptools<82`: TPOT's dependency `stopit` imports `pkg_resources`.

## Commands

```bash
pixi install
pixi run point-eo --help
pixi run point-eo <command> --help

pixi run test                                          # all tests
pixi run pytest tests/test_all.py::test_predict_rf     # single test
```

No linter or formatter is configured.

Test caveats:

- Run from the repository root; paths are relative.
- Outputs go to `test_project/` (gitignored). `predict` refuses to reuse an existing `<raster>_patches` folder, so delete `test_project/` before re-running the predict tests.
- `test_set_band_description` modifies the tracked `tests/data/predictions/demo.tif` in place.
- The predict tests unpickle models from `tests/data/models/`, which depend on the installed scikit-learn version.

## Architecture

`src/point_eo/cli.py` dispatches to one module per subcommand in `src/point_eo/scripts/`. Each module exposes `add_args(subparsers)` and `main(args)`. A new command must be registered in `cli.py` twice (`add_args` and the `if/elif` dispatch), and in `get_parser()` in `tests/test_all.py`. Tests are end-to-end smoke tests that build an argparse namespace and call `main`.

The commands form a pipeline connected only by files:

1. `sample_raster`: point geometries + raster → CSV and GeoJSON. **The first CSV column is the target**, the remaining columns are features in raster band order.
2. `analysis`: CSV → cross-validated metrics and plots, `*_model.pkl` (refit on all data) and `*_label_map.txt` (`model.classes_`, one per line). Class labels must be integers.
   - `tpot_train` is an optional detour: it exports a TPOT pipeline as Python source, which `analysis --tpot_model` turns into a model by stripping the data-loading lines and `exec`ing the rest (via a temporary file in the working directory). Only `analysis` produces the pickle.
   - `feature_selection` is a side branch that only reports on feature importance.
3. `predict`: pickle + raster → per-cell GeoTIFFs of `predict_proba` (one band per class, `uint16` scaled to `2**bit_depth - 1`), stitched into a `.vrt` with `gdalbuildvrt`. The raster is processed in `--cell_size` blocks to bound memory; all-zero cells are treated as nodata and skipped. Merging the VRT into a single GeoTIFF is a manual `gdal_merge.py` step.
4. `set_band_description` and `postprocess_prediction`: use the label map to name bands, and produce the argmax (`_S.tif`) and max-confidence (`_M.tif`) rasters.

Band order of the prediction raster equals label map order, and values in `_S.tif` are indices into the label map, not class labels.

Inconsistencies between commands to keep in mind:

- `sample_raster` writes comma/point CSVs, but `analysis` and `feature_selection` default to `--separator ";" --decimal ","`. `tpot_train` defaults to comma/point and calls the flag `--sep`.
- `tpot_train` always drops classes with fewer than 6 samples; its `--remove_classes_smaller_than` flag has no effect.
- The CRS default is `EPSG:3067` (Finland) in `predict` and `postprocess_prediction`.

## Documentation and releases

User-facing command docs are in `docs/demo.md` (plus `docs/docs_fin.md` in Finnish and a Python API notebook, `docs/demo_notebook.ipynb`). Release notes go in `changelog.md`, with the version in `pyproject.toml`. Work happens on `dev` and is merged to `main` by pull request.

## Other instructions

Update CLAUDE.md after every session.
