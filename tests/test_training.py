import pickle

import numpy as np
import pytest

from conftest import run_cli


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


@pytest.mark.xfail(strict=True, reason="B21: the random forest is not seeded")
def test_random_seed_gives_same_model(tmp_path, training_table):
    X = training_table.iloc[:, 1:].to_numpy()

    first = analysis(training_table, tmp_path, "--random_seed", 3, name="first")
    second = analysis(training_table, tmp_path, "--random_seed", 3, name="second")

    np.testing.assert_array_equal(first.predict_proba(X), second.predict_proba(X))
