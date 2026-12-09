# 06. Dependencies, repository and documentation

## Version pins

Done 2026-12-08: the `scikit-learn` limits are lifted (1.9.1 locked) and the test models are trained in fixtures. With the same seed, the demo cross-validation gives the same predictions on 1.5.2 and 1.9.1.

| Pin | Held by | How to lift |
|-----|---------|-------------|
| `requires-python <3.13` | Probably the limits lifted above | Retest with a newer Python |

Old `.pkl` models do not need to keep loading. Say in the changelog that they must be retrained; the model bundle ([plan 04](04-architecture.md)) records versions, and `predict` warns when they differ.

## Dependencies

- Done 2026-12-09: `dask` and `scipy` removed (neither is imported; scikit-learn brings scipy). `rioxarray` and `xarray` moved to the optional extra `notebook`; pixi still installs them for the notebook.
- Done: `tpot`, `xgboost` and `setuptools` went with TPOT (2026-12-08).
- Since [plan 03](03-prediction-pipeline.md), the package does not import `dask`, `rioxarray` or `xarray`. Remove `dask`; `rioxarray` and `xarray` are only used by the notebook. 
- No command needs `osgeo` or `gdalbuildvrt` (`osgeo` is optional, for the raster attribute table), so `pip install point-eo` should work, since rasterio wheels bundle GDAL. Check this on a clean machine before changing the README.
- Done 2026-12-09: lower bounds in `[project]` and `[tool.pixi.dependencies]`, and a `wheel` job in CI (build the wheel, pip install it in a plain Python 3.12, run `point-eo --version` and the fast tests from a copy of `tests/`). The bounds are conservative guesses, not tested against the oldest versions; only the latest versions were tested. A clean Linux venv passed locally (173 passed); Windows is checked by CI. The README still says GDAL must come from conda-forge: change it once the Windows job has passed.
- The version lives only in `pyproject.toml` (done in plan 04 step 6).

## Repository

- The packed history was 86 MB at `e957f20`. The largest files were `data/s2_2018_lataseno.tif` (72 MB, since replaced by a 42 MB version; the old one stays in history), `tests/data/predictions/demo.tif` (26 MB) and two 6 MB random forest pickles.
- All of them can be replaced. Tests use generated data, and the notebook trains its own model.
- Deleting files does not shrink history. Rewriting history breaks existing clones and forks (including the relation with `sykefi/point-eo`), so do it only by agreement.

## Demo dataset

Decided 2026-12-08: keep the area and the CORINE points (`data/points_clc.geojson`, `EPSG:3067`).

**Done:** `data/s2_2018_lataseno.tif` was replaced with the Syke 2018 Sentinel-2 mosaic (Paituli STAC collection `syke_sentinel2_reflectance_mosaics_2017_2021_at_fmi`, CC BY 4.0) in `EPSG:3067`. The area outside Finland stays empty, with 0 declared as nodata. Bands are named, the file is compressed and tiled, and the stale `.aux.xml` is gone. Sampled values and predictions are identical to the old file.

Remaining, with the rest of 0.2.0:

- A class table with CORINE names and colours, so the demo map reads names instead of codes. **Blocked:** the meaning of the demo's codes is unverified. The mean spectra of the sampled points do not fit the standard 44-class CLC legend (codes 47 and 48 are water-dark, code 23 has 355 of 949 points in a Finnish area), so they are probably the Finnish 20 m Corine raster values, whose legend is needed from the source. `demo.md` still calls 23 broad-leaved forest and 32 sparsely vegetated, which is also unchecked.
- A script that recreates the raster from the public service. The empty area was copied from the old file, so the script needs a boundary polygon for it.
- Regenerate `tests/data/` outputs and the figures in `docs/images/` when output formats change.

## Documentation

Fix while the related code changes:

- Done: `data/demo_model.pkl` is deleted.
- Done 2026-12-09: `docs/demo.md` uses `^` line breaks throughout, single backslashes and consistent headings (the TPOT command is gone); `docs/docs_fin.md` is now a short Finnish quick start that links to `demo.md` (the stale flags, `rf_analysis.py` and `E:\` paths are gone); the 0.1.dev changelog entry says the extent code was commented out; `demo.md` has a data requirements section.
- `README.md` keeps cloning `sykefi/point-eo` (decided 2026-12-09: the sykefi repository is canonical).

Then:

- Test the commands in the guide in CI (a shell script that the guide mirrors).
