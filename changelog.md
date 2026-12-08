## 0.1.1

Fixes for commands that gave wrong or missing results without an error. Some outputs differ from 0.1.0. Models do not need to be retrained.

`sample_raster`:

- Points are reprojected to the CRS of the raster. Before, points in another CRS were sampled as zeros.
- Points outside the raster, or on pixels that are nodata in all bands, are dropped from both the `.csv` and the `.geojson`.
- `--dropna 0` works. `--dropna` drops the given value in addition to the raster's nodata.
- `--target` is required. Dots in input file names no longer truncate output names.

`predict`:

- A raster with the wrong number of bands is an error. Before, the run succeeded without producing any tiles.
- Errors from the model or from `gdalbuildvrt` stop the run.
- `--extent` is reprojected to the CRS of the raster.
- Known and not yet fixed: the first pixel column is not predicted, nodata pixels near data are classified, and the output CRS is `--crs` (default `EPSG:3067`) regardless of the input.

Post-processing:

- Pixels without a prediction are nodata in `_S.tif` (65535) and `_M.tif` (0). Before, they were class 0.
- `set_band_description` no longer adds a newline to band names, and requires as many labels as there are bands.
- Colour maps have 60 distinct colours.

`analysis` and `feature_selection`:

- String class labels work.
- `--random_seed` makes the results reproducible. `--no_permutation_importance` and `--n_splits 1` work.
- Logistic regression coefficients are computed on features standardised one by one, so they differ from 0.1.0.
- Fixed crashes with fewer than 3 features, with two classes in logistic regression, and with `--sequential_feature_selector` without `--n_features_to_select`.

Project:

- Running `point-eo` without a command is an error.
- Tests check the outputs using generated data, and run on Linux and Windows in GitHub Actions.
- The environment is managed with pixi (`pixi.lock`). `environment.yaml` is removed.
- All Python dependencies are declared in `pyproject.toml`, with upper limits for `scikit-learn`, `tpot` and `setuptools`.
- The demo raster `data/s2_2018_lataseno.tif` is now in `EPSG:3067` like the demo points, declares 0 as nodata, has named bands and is compressed (72 MB to 42 MB). Pixel values are unchanged.

## 0.1.0:

- Tests
- Moved the project to use pyproject.toml in place of setup.py
- `analysis` has the option for saving the dataframe that produces the permutation importance figure
- `analysis` now saves the predictions into a csv file. This and the update above make it easier to create publication-ready figures.
- NEW `feature_selection` script. Feature importance evaluation with `sklearn` `SequentialFeatureSelector` and linear regression coefficients is implemented.

- more straightforward installation instructions.

## 0.1.dev

- Fixed a unnecessary null raster check in `postprocess_prediction.py`
- `predict` checks now the bounds of the `--extent` file and calculates the cell grid based on this. Allows for large rasters to be processed with smaller extents.
- Calculated cells are split to lists of 1000, which should fix the `FileNotFoundError: [WinError 206] The filename or extension is too long` - error.
- Demo extent file and command.

## 0.0.2:

- Fixed error handling for `FileNotFoundError: [WinError 206] The filename or extension is too long: 'E:\\anaconda\\anaconda3\\envs\\point-eo'`. This is caused most likely by file handles running out when the cell size is small and there are a lot of cells to process.

- Default verbosity is now `1`, meaning that only the progress bar is printed.

- Searching for empty cells to speed up calculations used Dask previously. This caused some memory errors in combination with `rasterio.clip`. Parallelization was changed to use `joblib` instead.

- Added printing of array sizes to make it easier to choose `--cell_size`
