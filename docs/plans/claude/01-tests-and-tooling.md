# 01. Tests and tooling

**Status (2026-12-08):** steps 1–3 are done; CI passes on Linux and Windows. The demo tests are marked `slow` (step 6). Steps 4 and 5 are done (2026-12-09).

## Problem

- No test asserts anything about an output, except the overwrite test. All the silent failures in [plan 02](02-correctness-bugs.md) pass the suite.
- `test_set_band_description` and the label map part of `test_postprocess_prediction` do nothing: `tests/data/analysis/label_map.txt` is empty (0 bytes).
- `test_set_band_description` opens a tracked file for update.
- Tests write to `test_project/` in the repository and fail on a second run (`predict` refuses to reuse its folder).
- Paths are relative to the repository root.
- `--extent`, `--band_names`, `--dropna`, `--rename_target`, `--start_index` and `--calculate_empty` are untested.
- The predict tests unpickle committed models, which ties the suite to one scikit-learn version.
- `get_parser()` in the tests duplicates `cli.py`.
- No linter, formatter, type checker or CI.

## Steps

### 1. Synthetic fixtures (`tests/conftest.py`)

Generate everything in `tmp_path`:

- A raster of about 64×48 pixels, 4 bands, `uint16`, with a CRS that is *not* the CLI default (for example `EPSG:32635`), `nodata=0`, and a nodata region that includes whole tiles and partial tiles.
- Point layers in the raster CRS and in `EPSG:4326`, including points outside the raster and on nodata.
- A small `RandomForestClassifier` trained in a session fixture, so no committed pickle is needed.

Make band values a simple function of the class, so that expected predictions are obvious.

### 2. Behaviour tests

These are the contract for the rewrite in [plan 03](03-prediction-pipeline.md). Several fail today; mark them `xfail(strict=True)` and remove the mark with the fix.

| Test | Fails today |
|------|-------------|
| Prediction has the same shape, transform and CRS as the input | yes |
| Nodata pixels in the input are nodata in every output | yes |
| Every valid pixel equals `model.predict_proba` on that pixel | yes (column 0) |
| Results do not depend on the tile size | yes |
| Wrong band count raises and exits non-zero | yes |
| Sampling with reprojectable points gives the same table as native points | yes |
| Points outside the raster are dropped or reported, never zero-filled | yes |
| Same `--random_seed` gives the same predictions | yes |
| Band descriptions equal the label map entries | yes (trailing newline) |

Keep a few CLI smoke tests, run through `subprocess` or `cli.main([...])` so that argument parsing and exit codes are covered.

### 3. CI

GitHub Actions with `prefix-dev/setup-pixi`, `pixi run test`, on `linux-64` and `win-64` (the documentation targets Windows). Run on pull requests to `dev` and `main`.

### 4. Ruff

**Done (2026-12-09):** configured as below, with `lint`, `format`, `format-check` and `typecheck` pixi tasks and a CI `lint` job. The first `ruff format` pass is its own commit, listed in `.git-blame-ignore-revs`. The lint findings were fixed in one pass instead of module by module (77, mostly `zip(strict=True)`, `Path.open`, `[*a, b]` over `a + [b]`).

Add to the `dev` group and `[tool.pixi.tasks]` (`lint`, `format`):

```toml
[tool.ruff]
target-version = "py310"
line-length = 88

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "PTH", "NPY", "PD", "SIM", "RUF"]
```

Commit the first `ruff format` pass on its own and list it in `.git-blame-ignore-revs`. Fix lint findings module by module as part of [plan 04](04-architecture.md), not in one sweep.

### 5. Type hints

**Done (2026-12-09), with ty instead of pyright or mypy:** `ty check src` is clean and blocks CI. ty found real wrinkles, now fixed: `predict_raster` rebound `model` and `class_table` to values of other types, and set `tiles_dir = None` after using it as a `Path`. Tests, benchmarks and the notebook are not type checked. Type hints are still thin on older functions (many parameters such as `model` and `class_table` are unannotated), so ty infers little there.

Add them to new and rewritten code. Introduce `pyright` or `mypy` in CI once the library layer exists.

### 6. Slow tests

Mark demo-data tests `slow`. The TPOT tests go with TPOT, and `tests/data/` can be deleted once the fixtures cover it.

## Done when

- `pixi run test` passes twice in a row and leaves `git status` clean.
- CI runs on both platforms.
- Every fixed bug in plan 02 has a test.
