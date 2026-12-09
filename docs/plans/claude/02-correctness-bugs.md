# 02. Correctness bugs

The logistic regression coefficients of `feature_selection` (B24, B26) were removed in 0.2.0.

File references are relative to `src/point_eo/scripts/` (now `cli/`), in the code at the time of the analysis.

**Severity:** S1 = wrong or missing results without an error. S2 = crash or feature that does not work. S3 = minor.

**When:** *fixed 0.1.1* and *fixed 0.2.0* = done. *now* = small fix in the current code. *03*, *04* or *05* = fixed by that plan; do not patch separately unless a release is needed sooner.

## `sample_raster`

| ID | Sev | Bug | Evidence | Fix | When |
|----|-----|-----|----------|-----|------|
| B1 | S1 | Points are never reprojected to the raster CRS (`sample_raster.py:36`) | Reproduced: points in `EPSG:4326` gave 907/907 rows of zeros, exit 0 | `gdf.to_crs(src.crs)`; raise if either CRS is missing | fixed 0.1.1 |
| B2 | S1 | Points outside the raster or on nodata become ordinary samples; the raster's nodata value is ignored | By reading; B1 shows the outside case | `src.sample(coords, masked=True)`, drop masked rows, report the count | fixed 0.1.1 |
| B3 | S1 | `--dropna 0` does nothing because `0` is falsy (`:81`); any other value also drops zeros, not that value | Reproduced: all 907 zero rows kept | `if args.dropna is not None`, compare against the value. Implemented as an extra value to drop, on top of the raster's nodata, so that declared nodata never reaches the table | fixed 0.1.1 |
| B4 | S1 | A dot in a file name truncates the output name, because of `Path.with_suffix` (`:91-101`). Different inputs can overwrite each other | Reproduced: `s2.v2.tif` wrote `s2.csv` | Build names with f-strings. `analysis` and `feature_selection` use `with_suffix` for the log file too | fixed 0.1.1 |
| B5 | S1 | The `.geojson` keeps rows that were dropped from the `.csv`, so the two do not line up (`:79-101`) | By reading | Filter the GeoDataFrame once and derive the CSV from it | fixed 0.1.1 |
| B6 | S2 | `--target` is optional; without it the command fails with `KeyError: '[nan] not in index'` | Reproduced | `required=True`, and check the column exists | fixed 0.1.1 |

## `predict`

| ID | Sev | Bug | Evidence | Fix | When |
|----|-----|-----|----------|-----|------|
| B7 | S1 | `ValueError` is caught per cell and only printed at `--verbose 2` (`predict.py:156`, also `check_cell` `:97`). A model/raster mismatch looks like success | Reproduced: 8 bands into a 9-band model, exit 0, no tiles | Check band count against `model.n_features_in_` before starting; delete the `except ValueError` | fixed 0.1.1 |
| B8 | S2 | The `gdalbuildvrt` exit status is ignored (`:174`) | Reproduced with B7: usage text printed, exit 0 | `check=True`; fail if there are no tiles | fixed 0.1.1 |
| B9 | S1 | The first pixel column is never predicted. The grid is built from pixel *centres* and cells extend left of `x0` (`:60-80`) | Reproduced: 2222 columns in, 2221 out; 1579 valid pixels lost | Window-based tiling | fixed 0.2.0 |
| B10 | S1 | Nodata pixels inside a non-empty cell are classified. Which pixels depends on `--cell_size` | Reproduced: 214 856 of 215 089 nodata pixels got probabilities at 3000, 84 856 at 1000 | Per-pixel valid mask | fixed 0.2.0 |
| B11 | S1 | `--crs` defaults to `EPSG:3067` and overrides the raster's CRS (`:248`, `:290`, `:355`). For a raster in another zone the output is georeferenced wrongly | Reproduced with the previous demo raster: `EPSG:25835` in, `EPSG:3067` out | Take the CRS from the input | fixed 0.2.0 |
| B12 | S2 | `--start_index` can never be used: `main` exits if the patch folder exists (`:261`). The error message at `:137` tells users to use it. The `empty_index.npy` cache (`:316`) is unreachable for the same reason | Reproduced | Resume by skipping finished tiles | fixed 0.2.0 |
| B13 | S1 | Output has no nodata value, so "no prediction" and "probability 0" are the same | Reproduced (`nodata None`) | Reserve a nodata value | fixed 0.2.0 |
| B14 | S3 | Probabilities are truncated, not rounded (`:143`); per-pixel sums are typically 251–253 instead of 255. `--bit_depth` above 16 overflows silently | Reproduced (sums); by reading (overflow) | `np.rint`; validate the range | fixed 0.2.0 |
| B15 | S2 | `--extent` is not reprojected | Reproduced: an `EPSG:4326` extent raises "Zero cells to be calculated" | `extent.to_crs(raster_crs)` | fixed 0.1.1 |

## Post-processing

| ID | Sev | Bug | Evidence | Fix | When |
|----|-----|-----|----------|-----|------|
| B16 | S1 | `argmax` gives index 0 where there is no prediction (`postprocess_prediction.py:35`) | Reproduced: all 130 000 empty pixels in one mosaic became class 0 | Mask with nodata | fixed 0.1.1 |
| B17 | S1 | Band descriptions keep the trailing newline (`set_band_description.py:36`) | Reproduced: `('23\n', '24\n', ...)` | `f.read().splitlines()` | fixed 0.1.1 |
| B18 | S2 | No check that the label count equals the band count | Reproduced: 2 labels accepted for 11 bands | Raise on mismatch; make both arguments `required` | fixed 0.1.1 |
| B19 | S3 | `--crs` has no effect when the input already has a CRS (`:38`) | Reproduced | Remove the flag | fixed 0.2.0 |
| B20 | S3 | `tab20` gives at most 20 colours; further classes share one (`:49`) | Reproduced with 25 classes | Combine `tab20`, `tab20b` and `tab20c`, or accept a user colour table | fixed 0.1.1 |

## Training commands

| ID | Sev | Bug | Evidence | Fix | When |
|----|-----|-----|----------|-----|------|
| B21 | S1 | `--random_seed` does not seed the random forest (`analysis.py:78`) | Reproduced: 64 predictions differed between identical runs | Pass `random_state` | fixed 0.1.1 |
| B22 | S2 | `--no_permutation_importance` is never read | Reproduced: the plot is still made | Skip the computation | fixed 0.1.1 |
| B23 | S2 | `--random_seed` is never read in `feature_selection`; `--remove_classes_smaller_than` is never read in `tpot_train` (hard-coded 6, `tpot_train.py:116`) | By reading | Use the seed. The `tpot_train` flag is left as is and goes away with TPOT | fixed 0.1.1 |
| B24 | S1 | Logistic regression standardises with one mean and std over the whole matrix, not per feature, so coefficients are not comparable (`feature_selection.py:232`) | By reading | `StandardScaler` in a pipeline | fixed 0.1.1 |
| B25 | S2 | `--sequential_feature_selector` without `--n_features_to_select` raises `InvalidParameterError` | Reproduced | Default `"auto"` | fixed 0.1.1 |
| B26 | S2 | Logistic regression with two classes crashes (`coef_` has one row) | Reproduced | Handle the binary case | fixed 0.1.1 |
| B27 | S2 | String class labels fail only *after* cross-validation, at `analysis.py:444` | Reproduced | No cast to `int`: labels keep the type pandas reads, so string labels work and numeric labels behave as in 0.1.0. Treating every label as a string would re-sort numeric classes (`1, 10, 2`), so that comes with the class codes in 0.2.0 (plan 03) | fixed 0.1.1 |
| B28 | S2 | `--n_splits 1` is documented as a single split but raises | Reproduced | Implement with `train_test_split` or fix the help text | fixed 0.1.1 |
| B29 | S2 | Fewer than 3 features gives `LinAlgError` (figure height 0, `analysis.py:487`) | Reproduced with 2 features | `max(3, n / 3)` | fixed 0.1.1 |
| B30 | S2 | The default separator `;` and decimal `,` do not match what `sample_raster` writes; the error is an unrelated `n_splits` message | Reproduced | Default to `,` and `.`, and fail clearly if the table has one column. Changes behaviour: note it in the changelog | fixed 0.2.0 |
| B31 | S3 | `logging.basicConfig` works once per process and a stream handler is added on every call. ANSI colour codes end up in the log file | Reproduced: two runs in one process gave one log file | Module loggers, handlers set up and removed by the CLI | fixed 0.2.0 |
| B32 | S3 | `build_tpot` writes a temporary module into the working directory, leaves it there on errors, and can collide between parallel runs (`analysis.py:49-75`) | By reading | Delete `--tpot_model` and `build_tpot` with TPOT | fixed 0.2.0 |

## CLI

| ID | Sev | Bug | Evidence | Fix | When |
|----|-----|-----|----------|-----|------|
| B33 | S3 | `point-eo` without a command prints nothing and exits 0 | Reproduced | `required=True` on the subparsers | fixed 0.1.1 |
| B34 | S3 | `if __name__ == "__main__": main()` in four modules calls `main` without its argument | By reading | Delete | fixed 0.1.1 |
| B35 | S2 | `cli.py` imports every command, including `osgeo`. A pip install without GDAL cannot run any command | By reading | No command imports `osgeo` any more. Command modules import heavy libraries only when run. A pip install has not been tested | fixed 0.2.0 |
