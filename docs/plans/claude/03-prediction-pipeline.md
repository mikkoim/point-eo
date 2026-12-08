# 03. Prediction pipeline

Rewrite `predict` and fold post-processing into it. Fixes B9–B14, B16 and B19 from [plan 02](02-correctness-bugs.md). Depends on the tests in [plan 01](01-tests-and-tooling.md).

## Status: done (2026-12-08)

All steps are implemented in `point_eo/inference.py` and `point_eo/postprocess.py`. The rest of this file is the plan as written. Where the result differs:

- Each worker thread reads, classifies and writes its own tile, so there is no single writer thread. Joining the tiles is serial.
- With `--extent`, the output is cropped to the bounds of the geometry, on the pixel grid of the input.
- The memory budget is `--memory_mb`. With one worker (or one tile) the model keeps its own `n_jobs`.
- The QGIS style is always written. `_cmap.txt` is gone.
- `postprocess_prediction` rejects 0.1.0 probability rasters.

Measured with `benchmarks/benchmark_predict.py` (100-tree random forest, 11 classes, 16 cores, local disk), the whole run with all three outputs, 512-pixel tiles:

| Input | 4 workers | 16 workers | Peak memory, 16 workers |
|-------|-----------|------------|-------------------------|
| Demo, 2222×1812 | 6.7 s | 4.2 s | 1.7 GB |
| 4×4 demo, 8888×7248, tiled | 98 s | 58 s | 3.2 GB |
| 4×4 demo, 1-row strips | 106 s | 57 s | 3.8 GB |

Striped inputs are not slower at this width.

Not checked:

- A national-scale input, or network storage.
- Whether QGIS shows the class names from the attribute table or the `.qml`.
- A pip install on a machine without conda.

## Why rewrite instead of patch

The current design builds vector polygons in map coordinates, buffers them, clips the raster with them (twice per cell), writes one file per cell and calls an external program to mosaic. A pixel classifier needs none of that:

- Tiles are naturally **pixel windows**. Polygon rasterisation on cell edges causes B9.
- `--cell_buffer` exists to overlap cells, but each pixel is classified independently. The buffer is added and then clipped off again, so it has no purpose.
- Dask is configured but each cell is computed and processed serially. `lock=False, parallel=True` adds nothing.
- `--cell_size` is in **CRS units (metres)**, not pixels: 3000 gives 300×300 pixels on the demo data. The help text suggests pixels and `docs_fin.md` says so. For a geographic CRS it would be degrees.
- `np.array_split(cells, 1000)`, the file handle workaround and `np.core._exceptions` are symptoms of this design.

## Target design

```
open input ─> iterate windows ─> read + valid mask ─> predict valid pixels ─> write tile
                 (extent filter)        (worker threads)                      │
                                                          final mosaic / COG <┘
```

- `rasterio` windows with a tile size in **pixels** (`--tile_size`, default 512 or 1024). No `rioxarray`, `dask` or polygon clipping in this path.
- **Valid mask:** the dataset mask or nodata value. `--nodata VALUE` overrides it for rasters without one. Only valid pixels go to the model. Decided 2026-12-08: a pixel is nodata only when *all* bands are nodata (the demo raster declares 0 but has 29 pixels with a real 0 in some bands). `sample_raster` already follows this rule.
- **Grid:** CRS and transform copied from the input. Remove `--crs`; add `--assign_crs` only for inputs that lack one.
- **Extent:** reproject to the raster CRS, skip windows that do not intersect, and rasterise it onto the others so pixels outside are nodata. Today whole cells that touch the extent are computed.
- **Resume:** write each tile to a temporary name and rename when complete. A rerun skips existing tiles after checking a small manifest (input, model hash, tile size, options). `--overwrite` starts again. Replaces `--start_index`, `--calculate_empty` and `empty_index.npy`.
- **Finish:** merge the tiles into one Cloud Optimized GeoTIFF, so the manual `gdal_merge.py` step in the docs disappears. `--keep_tiles` keeps them.
- Errors propagate. No per-tile `except`.

## Outputs

| Output | Proposal |
|--------|----------|
| Probabilities | `uint8`, values 0–254, nodata 255, band `scales` = 1/254, band descriptions = class names. `uint16` optional |
| Class (`_S`) | Class codes (below), nodata value, embedded colour table and class names |
| Confidence (`_M`) | Same scaling as probabilities |

Add `--outputs proba,class,confidence`. Class and confidence come from the same array in the same pass, which avoids reading the large probability raster back. With many classes, users who only need the map can skip the probability stack entirely.

Keep `postprocess_prediction` for existing probability rasters, using the same functions. `set_band_description` becomes unnecessary for new outputs; keep it as a thin `rasterio` wrapper.

These are breaking changes, and nothing is known to depend on the old formats. Warn about them anyway:

- A migration note in the changelog.
- During 0.2.x, `predict` and `postprocess_prediction` log one line saying that class and probability rasters differ from 0.1.0.
- `postprocess_prediction` given a 0.1.0 probability raster (`uint16`, no scale) handles it explicitly or rejects it with a message.

## Class codes

Today `_S.tif` holds the *position* of the class in the label map. With the demo model, pixel `0` means CLC class `23` and pixel `1` means `24`. The file does not say so, and the positions shift when a class is added or removed.

A pixel can only hold a number, so every class gets a code and the file carries the names. All labels are strings; numbers are read as strings too, so there is one rule:

| Label | Pixel value | Name in the file |
|-------|-------------|------------------|
| `birch forest` | `1` | `birch forest` |
| `water` | `2` | `water` |

- Codes are numbered from 1 in sorted order. Sort digit-only labels numerically, so `9` comes before `23`.
- An optional class table (`code,name,color`) overrides codes and colours. It keeps a class on the same code across models, and is how to make pixel `23` mean CORINE class `23`.
- Nodata is 255 (`uint8`), or 65535 in `uint16` when there are more than 254 classes.
- The model bundle ([plan 04](04-architecture.md)) stores the table, so every map from one model agrees.
- Write the table next to the raster as CSV too, plus a QGIS style file if QGIS does not pick up the embedded table.

Where names can be stored, tested with GDAL 3.13.3:

| Mechanism | Stored in |
|-----------|-----------|
| Colour table (`uint8` and `uint16` only) | the `.tif` |
| Band tags, for example `CLASS_NAMES` as JSON | the `.tif` |
| Raster attribute table | the `.tif` |
| Category names | `.aux.xml` sidecar, lost if the `.tif` is copied alone |

Use the colour table, a tag and an attribute table. Before relying on the attribute table, check that the QGIS and GDAL versions users have can read it from the file; older versions were not tested.

Support for string labels also needs B27 fixed, since `analysis` rejects them today.

## Performance

Measured on the demo data (3.8 million valid pixels, 9 bands, 100-tree random forest, 11 classes, 16 cores):

| Variant | Time |
|---------|------|
| Current per-cell steps (read 0.4 s, predict 5.2 s, clip 0.8 s, write 2.1 s) | 8.5 s |
| Prototype windowed `rasterio` loop, valid pixels only, `uint8` output | 5.5 s |
| Inference only, `model.n_jobs=-1` | 3.9 s |
| Inference only, 16 threads over 262k-pixel blocks, `n_jobs=1` | 2.1 s |
| Inference only, 16 processes over the same blocks | 3.6 s |

So:

1. Parallelise **over windows with threads** and set the estimator to `n_jobs=1`. Do not nest the two.
2. Bound the number of windows in flight. `predict_proba` returns `float64`: `pixels × classes × 8` bytes (92 MB for 1024² and 11 classes), plus the forest's own working memory.
3. One writer thread; GDAL dataset handles are not shared between threads.
4. Set `--workers` and a memory budget, and derive the tile size from them instead of asking users to tune `--cell_size`.
5. For striped inputs (the previous demo raster had 1-row strips) test square windows against full-width windows, and set `GDAL_CACHEMAX`.

These numbers are for one small raster and one model. Benchmark again on a realistic national-scale input, where I/O (especially network storage) may dominate. Threading helps tree ensembles because they release the GIL; check other model types.

Possible later steps, only if benchmarks call for them: `float32` input, ONNX or `treelite` for tree models, GPU inference.

## Library API

```python
def predict_array(model, data, valid=None) -> np.ndarray: ...   # (bands, y, x) -> (classes, y, x)
def predict_raster(model, input_path, output_dir, *, tile_size, workers, extent=None) -> PredictionResult: ...
```

`predict_array` covers the datacube use case of `docs/demo_notebook.ipynb` without tying the pipeline to `xarray`. Update the notebook.

## Steps

1. `predict_array` with valid-mask handling and unit tests.
2. Serial windowed `predict_raster` that passes the behaviour tests.
3. Extent, resume, final COG.
4. Threading and memory bound, with a benchmark script in the repository.
5. Class and confidence outputs.
6. Switch the CLI over; delete the old grid code; update docs and changelog.
