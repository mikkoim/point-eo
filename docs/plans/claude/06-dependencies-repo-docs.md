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
- Done 2026-12-09: lower bounds in `[project]` and `[tool.pixi.dependencies]`, and a `wheel` job in CI (build the wheel, pip install it in a plain Python 3.12, run `point-eo --version` and the fast tests from a copy of `tests/`). The bounds are conservative guesses, not tested against the oldest versions; only the latest versions were tested. A clean Linux venv passed locally (173 passed); Windows is checked by CI. The Windows wheel job passed at `22658af` (an earlier failure was a test that wrote `\r\n` through `write_text`), so the README now installs with plain `pip` and treats the GDAL bindings as optional (2026-12-09).
- The version lives only in `pyproject.toml` (done in plan 04 step 6).

## Repository

- The packed history was 86 MB at `e957f20`. The largest files were `data/s2_2018_lataseno.tif` (72 MB, since replaced by a 42 MB version; the old one stays in history), `tests/data/predictions/demo.tif` (26 MB) and two 6 MB random forest pickles.
- All of them can be replaced. Tests use generated data, and the notebook trains its own model.
- Deleting files does not shrink history. Rewriting history breaks existing clones and forks (including the relation with `sykefi/point-eo`), so do it only by agreement.

## Demo dataset

Decided 2026-12-08: keep the area and the CORINE points (`data/points_clc.geojson`, `EPSG:3067`).

**Done:** `data/s2_2018_lataseno.tif` was replaced with the Syke 2018 Sentinel-2 mosaic (Paituli STAC collection `syke_sentinel2_reflectance_mosaics_2017_2021_at_fmi`, CC BY 4.0) in `EPSG:3067`. The area outside Finland stays empty, with 0 declared as nodata. Bands are named, the file is compressed and tiled, and the stale `.aux.xml` is gone. Sampled values and predictions are identical to the old file.

**Done 2026-12-09 (0.2.0):**

- The class table has an optional `label` column (the name shown in the class raster); `name` stays the training label. `data/demo_classes.csv` has the official English names of the Finnish 20 m Corine raster (Syke, `clc2018_fi20m.zip`, attribute table values 1–49) for the demo's 15 codes. The colours are our choice. Verified: all 907 demo points (not 949) have exactly that raster's value at their location, so 5 is road and rail networks, 23 broad-leaved forest on mineral soil (355 points), 32 moors and heathland (152), 43 peatbogs (275), 47 water courses, 48 water bodies. `demo.md` is corrected.
- `data/make_demo_raster.py` recreates the raster from the Paituli STAC (only the window is downloaded). The service has real data in the corner (5.3 %, rows 1555+ and columns 0–1236) that the old file had zeroed, so the raster is now the unmasked mosaic (same profile; identical elsewhere; no demo point in the corner; the download is byte-identical between runs). Decided: the raster is no longer tracked (`.gitignore`), so it adds nothing to the history. `pixi run demo-data` fetches it, `pixi run test` depends on that task, and `tests/test_all.py` skips without the raster. The versions already in history (`91f3d47`, 72 MB, on `main`; `c8d65c8`, 42 MB, on `dev`) stay unless the history is rewritten, which needs agreement (see Repository).
- `tests/data/analysis/` was sampled again (the CSV is byte-identical), and the figures of `demo.md` are drawn by `docs/make_figures.py` from a new demo run (`05_32_sparsely_vegetated.png` is now `05_32_moors_and_heathland.png`).

## Documentation

Fix while the related code changes:

- Done: `data/demo_model.pkl` is deleted.
- Done 2026-12-09: `docs/demo.md` uses `^` line breaks throughout, single backslashes and consistent headings (the TPOT command is gone); `docs/docs_fin.md` is now a short Finnish quick start that links to `demo.md` (the stale flags, `rf_analysis.py` and `E:\` paths are gone); the 0.1.dev changelog entry says the extent code was commented out; `demo.md` has a data requirements section.
- `README.md` keeps cloning `sykefi/point-eo` (decided 2026-12-09: the sykefi repository is canonical).

Then:

- Test the commands in the guide in CI (a shell script that the guide mirrors).
