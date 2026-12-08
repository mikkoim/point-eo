import numpy as np
import pytest
import rasterio as rio

from conftest import run_cli, write_raster
from point_eo.scripts.postprocess_prediction import class_colors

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


def test_band_descriptions_equal_labels(probabilities, label_map):
    run_cli(
        "set_band_description",
        "--input_raster", probabilities,
        "--label_map", label_map,
    )

    with rio.open(probabilities) as src:
        assert list(src.descriptions) == LABELS


def postprocess(raster, out_folder, label_map):
    run_cli(
        "postprocess_prediction",
        "--input_raster", raster,
        "--out_folder", out_folder,
        "--label_map", label_map,
    )


@pytest.mark.parametrize("nodata", [None, 255])
def test_pixels_without_prediction_are_nodata(tmp_path, label_map, nodata):
    data = np.full((3, 1, 2), 80, dtype="uint16")
    data[:, 0, 0] = 0 if nodata is None else nodata
    raster = write_raster(tmp_path / "proba.tif", data, nodata=nodata)

    postprocess(raster, tmp_path, label_map)

    with rio.open(tmp_path / "proba_S.tif") as src:
        assert src.nodata == 65535
        np.testing.assert_array_equal(src.read(1), [[65535, 0]])
    with rio.open(tmp_path / "proba_M.tif") as src:
        assert src.nodata == 0
        np.testing.assert_array_equal(src.read(1), [[0, 80]])


@pytest.mark.parametrize("command", ["set_band_description", "postprocess_prediction"])
def test_label_count_must_match_bands(tmp_path, probabilities, command):
    label_map = tmp_path / "short.txt"
    label_map.write_text("11\n22\n")
    extra = ["--out_folder", tmp_path] if command == "postprocess_prediction" else []

    with pytest.raises(ValueError, match="2 labels"):
        run_cli(
            command,
            "--input_raster", probabilities,
            "--label_map", label_map,
            *extra,
        )


def test_class_colors_are_distinct():
    colors = {tuple(c) for c in class_colors(60)}

    assert len(colors) == 60
