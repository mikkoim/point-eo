# 04. Architecture

## Status: all six steps done (2026-12-08, 2026-12-09)

- Step 6 (2026-12-09): `point_eo/__init__.py` exports the core workflow (`ModelBundle`, `load_model`, `read_table`, `TrainingTable`, `sample_raster`, `SampledPoints`, `build_random_forest`, `cross_validate`, `select_features`, `predict_array`, `predict_raster`, `valid_mask`, `postprocess_raster`, `set_band_descriptions`) lazily through a module `__getattr__` (PEP 562), so `import point_eo` loads no heavy library (`tests/test_api.py`). `evaluation`, `plots`, `importance` and the class-table helpers stay in their modules. `__version__` comes from `importlib.metadata`. The demo notebook samples, cross-validates and fits with the library, then predicts; its code cells were run by hand.
- Done (2026-12-09): `--target`/`--features` on `analysis` and `feature_selection` (`tables.read_table(target=, features=, extra=)`; `TrainingTable.extra` holds columns that are neither, such as coordinates and groups) and `sample_raster --coords`.
- Still open from this plan: a GeoPackage/GeoParquet sampling output, `skops` as a model format, `nodata` in the bundle.

- Step 5 (2026-12-09): `sampling.py` (`sample_raster` returns `SampledPoints`: points, target, bands, dropped; `.table` is the CSV), `selection.py` (`select_features`), `importance.importance_frame` and `importance_ranking`, and `postprocess.set_band_descriptions`. The commands only parse arguments, call these and write files. `scripts/` is now `cli/` with `cli.py` as `cli/__init__.py` and a `__main__.py`. `feature_selection` uses `training.cross_validate`, so its importance is on held-out folds (plan 05).
- `sample_raster` still reads the points with `geopandas` and writes both outputs in the command; a GeoPackage/GeoParquet output is open.

- Step 4 (2026-12-09): `model.py` with `ModelBundle`, pickled as `model.pkl` by `analysis`. Fields: `estimator`, `classes`, `feature_names`, `class_table`, `versions`, `metadata`, `format`. `load_model` wraps a bare pickled or in-memory classifier (no feature names), so notebooks and tests can still pass an estimator. `predict_raster` raises on a wrong band count, warns if band descriptions differ from `feature_names` (not for the default `band0…` names or an undescribed raster) and warns on a scikit-learn or numpy version mismatch (a warning, not an error: the pickle may still work). `analysis --class_table` stores the code and colour table; `predict --class_table` overrides it.
- Decided, not in the bundle: `nodata`, because nothing records it (`sample_raster` does not write it to the CSV). Add it when it has a source. Pickle stays the format; `skops` is open.

- Commands register with `set_defaults(func=...)` and import heavy libraries in the function. `--help` went from 1.8 s to 0.6 s.
- Old spellings are rewritten in `cli.rename_deprecated` before parsing, from `ALIASES` in the command module, so they do not appear in `--help`.
- `tables.py`, `training.py`, `evaluation.py`, `plots.py` and `importance.py` (permutation importance only).
- `analysis` writes a run folder. `predict` names the outputs of a `model.pkl` after that folder.

## Problems

- **No library layer.** Logic lives in `main(args)` functions that take an `argparse.Namespace`, print, plot, write files and call `exit()`. The README promises a library, but only helper functions inside CLI modules are reusable.
- **Long functions.** `analysis.main` is about 200 lines doing loading, filtering, cross-validation, metrics, plotting, saving and fitting.
- **Duplication.** Table loading, class filtering, column printing, logging setup and colour codes are copied between `analysis`, `feature_selection` and `tpot_train`. `save_raster` exists twice with different behaviour; metric printing three times.
- **Dead code.** `batch2img` (uses a PyTorch method, `predict.py:39`), `new_2d_xda`, `evaluate_rf(confmat=...)`, the commented-out extent block, several unused imports.
- **Implicit contracts between commands.** A CSV whose first column is the target and whose other columns are features in band order; a pickle plus a separate label map; file names that encode metadata. Nothing is validated.
- **Slow start.** `point-eo --help` takes 1.4 s because every command's imports run.

## Target layout

```
src/point_eo/
    __init__.py       public API; __version__ from importlib.metadata
    cli/              one thin module per command: arguments -> library call
    tables.py         read, validate and filter training tables
    sampling.py
    training.py       build estimators, cross-validate, fit
    evaluation.py     metrics (returns data)
    plots.py          figures (takes data, returns Figure)
    importance.py     permutation importance, selection
    model.py          model bundle: save and load
    inference.py      predict_array, predict_raster (plan 03)
    postprocess.py    class and confidence rasters, colour tables
```

Rules for the library layer: typed keyword arguments, return values instead of printing, exceptions instead of `exit()`, `logging.getLogger(__name__)` without configuring handlers, `pathlib.Path` throughout. `plots.py` uses the object-oriented matplotlib API and closes figures.

## CLI

Stay with `argparse`; a new dependency is not worth it for seven commands.

- Each command registers itself with `set_defaults(func=...)`, replacing the `if/elif` chain. Expose `build_parser()` and `main(argv=None)` for tests.
- Import heavy libraries inside the command function (fixes B35).
- Add `--version`, help texts for every argument (`sample_raster`, `predict` and `postprocess_prediction` have gaps), and `choices`/`type` validation.
- Consistent names. Keep old spellings as hidden aliases for one release:

| Today | Proposed |
|-------|----------|
| `sample_raster --input` (points) | `--points` |
| `--separator ";"`, `--decimal ","` defaults | `,` and `.` (B30) |
| `--n_features` (works only as an argparse abbreviation, used in docs and tests) | `--n_features_to_select`, with `allow_abbrev=False` |

Snake-case flags can stay; changing them is churn without much benefit.

## Model bundle

Save one object that carries what `predict` needs to validate its input:

```python
@dataclass
class ModelBundle:
    estimator: BaseEstimator
    classes: list[str]      # replaces the separate label map as the source of truth
    class_table: list       # code, name, colour per class (plan 03)
    feature_names: list[str]
    nodata: float | None
    versions: dict          # point-eo, scikit-learn, numpy
    metadata: dict          # input table, CLI options, CV scores, timestamp
```

- Check feature count, and warn if raster band descriptions differ from `feature_names`.
- Warn clearly on a scikit-learn version mismatch instead of failing inside unpickling.
- Still write `label_map.txt` for users who rely on it.
- Pickle files execute code when loaded. Say so in the docs, and consider `skops` as a safer format.

## Training table

Make the format explicit instead of positional: `--target NAME` and optionally `--features a,b,c`, with "first column is the target, the rest are features" as the fallback. This is a prerequisite for spatial cross-validation ([plan 05](05-ml-methodology.md)), which needs coordinate or group columns that are not features. Consider GeoPackage or GeoParquet as the sampling output that keeps geometry and values together.

## Output files

Replace repeated `{prefix}__{input}__{timestamp}_*` names with one run directory per training run containing `model.pkl`, `label_map.txt`, `metrics.json`, figures and `run.log`. A machine-readable `metrics.json` also makes testing and comparing runs easy.

## Steps

1. `build_parser()`/`main(argv)`, lazy imports.
2. `tables.py` and logging setup, removing the duplication in the three training commands.
3. Split `analysis` into `training`, `evaluation`, `plots`.
4. `model.py`, then make `predict` use it (with plan 03).
5. Move `sample_raster`, post-processing and feature selection. Done.
6. Public API in `__init__.py`; update the notebook. Done.
