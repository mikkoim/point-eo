import pickle

import numpy as np
import pandas as pd
import pytest

from conftest import CLASSES, run_cli

NAMES = dict(zip(CLASSES, ["water", "birch forest", "mire"]))


def analysis(table, tmp_path, *extra, name="run"):
    """Returns the fitted model"""
    csv = tmp_path / "table.csv"
    table.to_csv(csv, index=False)
    out_folder = tmp_path / name
    run_cli(
        "analysis",
        "--input", csv,
        "--out_prefix", name,
        "--out_folder", out_folder,
        "--separator", ",",
        "--decimal", ".",
        "--n_estimators", 10,
        *extra,
    )
    (model,) = out_folder.glob("*_model.pkl")
    return pickle.loads(model.read_bytes())


def test_label_map_matches_model(tmp_path, training_table):
    model = analysis(training_table, tmp_path)

    (label_map,) = (tmp_path / "run").glob("*_label_map.txt")
    assert label_map.read_text().splitlines() == [str(c) for c in model.classes_]


def test_random_seed_gives_same_model(tmp_path, training_table):
    X = training_table.iloc[:, 1:].to_numpy()

    first = analysis(training_table, tmp_path, "--random_seed", 3, name="first")
    second = analysis(training_table, tmp_path, "--random_seed", 3, name="second")

    np.testing.assert_array_equal(first.predict_proba(X), second.predict_proba(X))


def outputs(folder, pattern):
    return list(folder.glob(pattern))


def test_string_labels(tmp_path, training_table):
    table = training_table.assign(target=training_table["target"].map(NAMES))

    model = analysis(table, tmp_path)

    assert list(model.classes_) == sorted(NAMES.values())
    (predictions,) = outputs(tmp_path / "run", "*_predictions.csv")
    assert set(pd.read_csv(predictions)["y_true"]) == set(NAMES.values())


def test_numeric_labels_become_strings(tmp_path, training_table):
    model = analysis(training_table, tmp_path)

    assert list(model.classes_) == [str(c) for c in CLASSES]


def test_no_permutation_importance(tmp_path, training_table):
    analysis(training_table, tmp_path, "--no_permutation_importance")

    assert not outputs(tmp_path / "run", "*_permutation_importance*")


def test_single_split(tmp_path, training_table):
    analysis(training_table, tmp_path, "--n_splits", 1)

    (predictions,) = outputs(tmp_path / "run", "*_predictions.csv")
    assert len(pd.read_csv(predictions)) == len(training_table) // 5


def test_two_features(tmp_path, training_table):
    analysis(training_table[["target", "band0", "band1"]], tmp_path)

    assert outputs(tmp_path / "run", "*_permutation_importance.png")


def feature_selection(table, tmp_path, *extra):
    csv = tmp_path / "table.v2.csv"
    table.to_csv(csv, index=False)
    out_folder = tmp_path / "selection"
    run_cli(
        "feature_selection",
        "--input", csv,
        "--out_prefix", "run",
        "--out_folder", out_folder,
        "--separator", ",",
        "--decimal", ".",
        "--random_seed", 0,
        "--logistic_regression_coefficients",
        *extra,
    )
    (coefficients,) = out_folder.glob("*_logreg_coefficients.csv")
    assert coefficients.name.startswith("run__table.v2__")
    return pd.read_csv(coefficients, index_col="feature")


def test_coefficients_do_not_depend_on_feature_units(tmp_path, training_table):
    rescaled = training_table.assign(band1=training_table["band1"] * 1000.0 + 5)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()

    expected = feature_selection(training_table, tmp_path / "a")
    result = feature_selection(rescaled, tmp_path / "b")

    np.testing.assert_allclose(result, expected, rtol=1e-3, atol=1e-6)


def test_two_classes(tmp_path, training_table):
    table = training_table[training_table["target"] != CLASSES[2]]

    coefficients = feature_selection(table, tmp_path)

    assert list(coefficients.columns) == [str(CLASSES[1])]


def test_sequential_selector_default_feature_count(tmp_path, training_table):
    feature_selection(training_table, tmp_path, "--sequential_feature_selector")


@pytest.mark.parametrize("command", [analysis, feature_selection])
def test_missing_label_raises(tmp_path, training_table, command):
    table = training_table.astype({"target": float})
    table.loc[table.index[0], "target"] = np.nan

    with pytest.raises(ValueError, match="target column"):
        command(table, tmp_path)
