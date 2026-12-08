"""Behaviour of `predict`, the contract for the rewrite in plan 03.

Only `predict` depends on the current command line and output format
(`uint16` scaled to 255, tiles joined with a VRT). Update it together with
the pipeline; the tests should not need to change.
"""

from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pytest
import rasterio as rio
import shapely

from conftest import (
    BANDS,
    CELL_SIZE,
    CLASSES,
    CRS,
    HEIGHT,
    TRANSFORM,
    WIDTH,
    run_cli,
    write_raster,
)


@dataclass
class Prediction:
    proba: np.ndarray  # (classes, y, x), 0..1
    valid: np.ndarray  # (y, x), False where the output is nodata
    transform: rio.Affine
    crs: rio.CRS


def predict(model_path, raster_path, out_folder, *extra, cell_size=CELL_SIZE):
    run_cli(
        "predict",
        "--model", model_path,
        "--input_raster", raster_path,
        "--cell_size", cell_size,
        "--cell_buffer", 2,
        "--out_folder", out_folder,
        "--verbose", 0,
        *extra,
    )
    (vrt,) = out_folder.glob("*_C.vrt")
    with rio.open(vrt) as src:
        data = src.read()
        if src.nodata is None:
            valid = np.ones(data.shape[1:], dtype=bool)
        else:
            valid = ~(data == src.nodata).all(axis=0)
        return Prediction(data / 255, valid, src.transform, src.crs)


def expected_proba(model, raster_data):
    pixels = raster_data.reshape(BANDS, -1).T
    return model.predict_proba(pixels).T.reshape(len(CLASSES), HEIGHT, WIDTH)


def test_prediction_runs(tmp_path, model_path, raster_path):
    prediction = predict(model_path, raster_path, tmp_path / "out")

    assert prediction.proba.shape[0] == len(CLASSES)


@pytest.mark.xfail(strict=True, reason="B9, B11: first column lost, CRS relabelled")
def test_same_grid_as_input(tmp_path, model_path, raster_path):
    prediction = predict(model_path, raster_path, tmp_path / "out")

    assert prediction.proba.shape == (len(CLASSES), HEIGHT, WIDTH)
    assert prediction.transform == TRANSFORM
    assert prediction.crs == rio.CRS.from_string(CRS)


@pytest.mark.xfail(strict=True, reason="B10, B13: nodata pixels are classified")
def test_nodata_stays_nodata(tmp_path, model_path, raster_path, valid):
    prediction = predict(model_path, raster_path, tmp_path / "out")

    np.testing.assert_array_equal(prediction.valid, valid)


@pytest.mark.xfail(strict=True, reason="B9: the first pixel column is not predicted")
def test_valid_pixels_match_the_model(
    tmp_path, model, model_path, raster_path, raster_data, valid
):
    prediction = predict(model_path, raster_path, tmp_path / "out")

    expected = expected_proba(model, raster_data)
    assert prediction.proba.shape == expected.shape
    np.testing.assert_allclose(
        prediction.proba[:, valid], expected[:, valid], atol=1 / 255
    )


@pytest.mark.xfail(strict=True, reason="B10: nodata handling depends on cell_size")
def test_result_does_not_depend_on_cell_size(tmp_path, model_path, raster_path):
    small = predict(model_path, raster_path, tmp_path / "small")
    large = predict(model_path, raster_path, tmp_path / "large", cell_size=10_000)

    np.testing.assert_array_equal(small.proba, large.proba)


def test_wrong_band_count_raises(tmp_path, model_path, raster_data):
    raster = write_raster(tmp_path / "three_bands.tif", raster_data[:3])

    with pytest.raises(ValueError, match="band"):
        predict(model_path, raster, tmp_path / "out")

    # Nothing is left behind to block the next run
    assert not (tmp_path / "out" / "three_bands_patches").exists()


def test_raster_without_data_raises(tmp_path, model_path, raster_data):
    raster = write_raster(tmp_path / "empty.tif", raster_data * 0)

    with pytest.raises(RuntimeError, match="No tiles"):
        predict(model_path, raster, tmp_path / "out")


@pytest.mark.parametrize("option", [(), ("--calculate_empty",)])
def test_optional_paths_run(tmp_path, model_path, raster_path, option):
    predict(model_path, raster_path, tmp_path / "out", *option)


def write_extent(path, rows, cols, crs):
    """Polygon covering the given pixel range, in crs"""
    (x0, y0), (x1, y1) = TRANSFORM * (cols[0], rows[0]), TRANSFORM * (cols[1], rows[1])
    extent = gpd.GeoSeries([shapely.box(x0, y1, x1, y0)], crs=CRS)
    extent.to_crs(crs).to_file(path)
    return path


def test_extent_is_reprojected(tmp_path, model_path, raster_path):
    area = {"rows": (36, 40), "cols": (52, 56)}
    native = write_extent(tmp_path / "native.gpkg", **area, crs=CRS)
    lonlat = write_extent(tmp_path / "lonlat.gpkg", **area, crs="EPSG:4326")

    expected = predict(model_path, raster_path, tmp_path / "a", "--extent", native)
    result = predict(model_path, raster_path, tmp_path / "b", "--extent", lonlat)

    assert expected.proba.shape[1:] != (HEIGHT, WIDTH)
    assert result.transform == expected.transform
    np.testing.assert_array_equal(result.proba, expected.proba)


def test_extent_outside_raster_raises(tmp_path, model_path, raster_path):
    extent = write_extent(tmp_path / "far.gpkg", (900, 910), (900, 910), crs=CRS)

    with pytest.raises(Exception, match="Zero cells"):
        predict(model_path, raster_path, tmp_path / "out", "--extent", extent)

    assert not (tmp_path / "out" / "synth_patches").exists()
