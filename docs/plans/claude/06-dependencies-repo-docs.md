# 06. Dependencies, repository and documentation

## Version pins

| Pin | Held by | How to lift |
|-----|---------|-------------|
| `scikit-learn<1.6` | Committed test pickles | Train test models in fixtures ([plan 01](01-tests-and-tooling.md)) |
| `scikit-learn<1.8` | `liblinear` on multiclass in `feature_selection` | One-vs-rest wrapper ([plan 05](05-ml-methodology.md)) |
| `tpot<1`, `setuptools<82` | TPOT 0.12 and `stopit` | Remove TPOT ([plan 05](05-ml-methodology.md)) |
| `requires-python <3.13` | Probably the above | Retest after lifting them |

Old `.pkl` models do not need to keep loading. Say in the changelog that they must be retrained; the model bundle ([plan 04](04-architecture.md)) records versions so later mismatches give a clear error.

## Dependencies

- `scipy` is not imported by the package. `xgboost` is not either, and can go with TPOT.
- After [plan 03](03-prediction-pipeline.md), `dask` is not needed, and `rioxarray`/`xarray` can become optional.
- `osgeo` is used only by `set_band_description`, and `gdalbuildvrt` only by `predict`. Replacing both with `rasterio` makes `pip install point-eo` work, since rasterio wheels bundle GDAL. Check this on a clean machine before changing the README.
- Give the remaining dependencies lower bounds in `[project]`. Check in CI that a pip install of the built wheel runs.
- The version is written in both `pyproject.toml` and `__init__.py`. Keep one.

## Repository

- The packed history was 86 MB at `e957f20`. The largest files were `data/s2_2018_lataseno.tif` (72 MB, since replaced by a 42 MB version; the old one stays in history), `tests/data/predictions/demo.tif` (26 MB) and two 6 MB random forest pickles.
- All of them can be replaced. Tests use generated data, and the notebook trains its own model.
- Deleting files does not shrink history. Rewriting history breaks existing clones and forks (including the relation with `sykefi/point-eo`), so do it only by agreement.

## Demo dataset

Decided 2026-12-08: keep the area and the CORINE points (`data/points_clc.geojson`, `EPSG:3067`).

**Done:** `data/s2_2018_lataseno.tif` was replaced with the Syke 2018 Sentinel-2 mosaic (Paituli STAC collection `syke_sentinel2_reflectance_mosaics_2017_2021_at_fmi`, CC BY 4.0) in `EPSG:3067`. The area outside Finland stays empty, with 0 declared as nodata. Bands are named, the file is compressed and tiled, and the stale `.aux.xml` is gone. Sampled values and predictions are identical to the old file.

Remaining, with the rest of 0.2.0:

- A class table with CORINE names and colours, so the demo map reads `broad-leaved forest` instead of `23`.
- A script that recreates the raster from the public service. The empty area was copied from the old file, so the script needs a boundary polygon for it.
- Regenerate `tests/data/` outputs and the figures in `docs/images/` when output formats change.

## Documentation

Fix while the related code changes:

- `docs/demo_notebook.ipynb` fails to load `data/demo_model.pkl` with the locked scikit-learn (checked 2026-12-08). The other cells run with a current model.
- `docs/demo.md`: mixes `cmd` (`^`) and PowerShell (backtick) line breaks; the TPOT evaluation command has no code fence; the `gdal_merge.py` step contains a personal path; two sections are numbered 02.
- `docs/docs_fin.md`: says `--cell_size` is in pixels (it is CRS units); documents a `--output` flag that is now `--out_prefix`; refers to `rf_analysis.py`; names the sampled table `.tif` instead of `.csv`; contains machine-specific `E:\` paths.
- `changelog.md`, 0.1.dev: says `predict` builds the grid from the extent bounds, but that code is commented out (`predict.py:283-287`).
- `README.md`: clones `sykefi/point-eo` while this work is on `mikkoim/point-eo`. Check which is canonical.

Then:

- Keep one English user guide. Two guides already disagree; either generate the Finnish one from the same structure or reduce it to a short quick start that links to the English one.
- Add a "data requirements" section: CRS, nodata, band order, class label types.
- Test the commands in the guide in CI (a shell script that the guide mirrors).
