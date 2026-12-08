import numpy as np
import pytest
import rasterio as rio

from conftest import run_cli, write_raster

LABELS = ["11", "22", "33"]


@pytest.fixture
def label_map(tmp_path):
    path = tmp_path / "label_map.txt"
    path.write_text("".join(f"{label}\n" for label in LABELS))
    return path


@pytest.fixture
def probabilities(tmp_path):
    """A prediction raster whose most probable class is the column index"""
    data = np.full((3, 2, 3), 10, dtype="uint16")
    for col in range(3):
        data[col, :, col] = 200
    return write_raster(tmp_path / "proba.tif", data, nodata=None)


def test_class_and_confidence_rasters(tmp_path, probabilities, label_map):
    run_cli(
        "postprocess_prediction",
        "--input_raster", probabilities,
        "--out_folder", tmp_path,
        "--label_map", label_map,
    )

    with rio.open(tmp_path / "proba_S.tif") as src:
        np.testing.assert_array_equal(src.read(1), [[0, 1, 2], [0, 1, 2]])
    with rio.open(tmp_path / "proba_M.tif") as src:
        np.testing.assert_array_equal(src.read(1), 200)
    cmap = (tmp_path / "proba_cmap.txt").read_text().splitlines()
    assert [line.split()[-1] for line in cmap] == LABELS


@pytest.mark.xfail(strict=True, reason="B17: descriptions keep the newline")
def test_band_descriptions_equal_labels(probabilities, label_map):
    run_cli(
        "set_band_description",
        "--input_raster", probabilities,
        "--label_map", label_map,
    )

    with rio.open(probabilities) as src:
        assert list(src.descriptions) == LABELS
