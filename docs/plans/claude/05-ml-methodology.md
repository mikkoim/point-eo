# 05. ML methodology

Items that run without errors but can mislead. The crashes and ignored flags are in [plan 02](02-correctness-bugs.md).

## Validation

### Spatial cross-validation

`analysis` uses random `StratifiedKFold`. When training points are clustered (several pixels per field plot, or dense campaigns), neighbours land in both train and test folds and accuracy is overestimated.

- Add `--cv random|spatial_blocks|group`, with `--block_size` (CRS units) or `--group_column`, using `StratifiedGroupKFold`.
- Needs coordinates or groups next to the features: see the training table section of [plan 04](04-architecture.md).

On the demo data this made no measurable difference: accuracy 0.652 random, 0.647 with 2 km blocks and 0.654 with 5 km blocks (points about 300 m apart, one seed). Offer it as an option and document when it matters. Do not expect it to change the demo results.

### Reporting

Done (2026-12-08): all four.

- Report mean and spread over folds, not only pooled metrics.
- Include macro F1 and per-class support in `metrics.json`; weighted averages hide rare classes.
- Build the confusion matrix with explicit `labels=`, so tick labels cannot misalign when a class is missing from a fold (`analysis.py:446` takes them from the last fold's model).
- Warn when a class has fewer samples than `n_splits`.

## Probabilities

The outputs are uncalibrated (the demo documentation says so). Optionally wrap the final model in `CalibratedClassifierCV` and add a reliability plot. This matters if the confidence raster is used to threshold the map.

## Feature importance

- `feature_selection.py:190-200` computes permutation importance on the data the forest was fitted on. A random forest nearly memorises it, so the ranking is biased. Compute it on held-out folds, sharing the code with `analysis`.
- Neighbouring spectral bands are correlated, which lowers each one's permutation importance. Document it, and consider grouped permutation.
- Replace `LogisticRegressionCV(solver="liblinear")` on multiclass data with `OneVsRestClassifier(LogisticRegression...)` inside a scaling pipeline. This keeps the documented one-vs-rest meaning and removes the reason for the `scikit-learn<1.8` limit.
- Report the cross-validation score and the coefficients from the same preprocessing; today the score is on unscaled data and the fit on scaled data.
- `SequentialFeatureSelector` runs serially and is very slow with many features; add `n_jobs`.

## Performance of `analysis`

Done (2026-12-08): the model runs with `n_jobs=1` during permutation importance.

Permutation importance runs `n_jobs=-1` around a forest that also has `n_jobs=-1`. Parallelise one level only, and honour `--no_permutation_importance` (B22).

## AutoML: remove TPOT

Done 2026-12-08, without a replacement. Reasons: TPOT 0.12 forces `tpot<1` and (through `stopit`) `setuptools<82`, the result is Python source that `analysis` edits and `exec`s, and the reported accuracy is optimistic because the search saw part of the data it is scored on.

Remove:

- `scripts/tpot_train.py`, its registration in `cli.py` and the tests.
- `analysis --tpot_model` and `build_tpot` (closes B32).
- `tests/data/models/tpot_*`, the TPOT sections of both guides, and the README feature bullet.
- The `tpot`, `setuptools` and (if nothing else uses it) `xgboost` dependencies.

Optional replacement, to be agreed separately: `--model rf|extra_trees|hist_gbm` and a `--tune` option using `RandomizedSearchCV` inside the cross-validation folds. The result stays an ordinary scikit-learn estimator.
