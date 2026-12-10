"""The library behind sample_raster, without the command"""

import pytest
import rasterio as rio
from conftest import BANDS, pixel_points, write_raster

from point_eo.postprocess import set_band_descriptions
from point_eo.sampling import read_band_names, sample_raster

NAMES = [f"b{i}" for i in range(BANDS)]


def test_result_has_the_table_and_the_points(tmp_path, raster_path):
    points = pixel_points(
        tmp_path / "points.gpkg", [(5, 5), (30, 5), (31, 5)], [1, 2, 3]
    )

    sampled = sample_raster(points, raster_path, target="target")

    assert sampled.dropped == 1
    assert sampled.bands == [f"band{i}" for i in range(BANDS)]
    assert list(sampled.table.columns) == ["target", *sampled.bands]
    assert list(sampled.table["target"]) == list(sampled.points["target"]) == [2, 3]
    assert "geometry" in sampled.points


def test_band_names(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5)], [1])

    sampled = sample_raster(points, raster_path, target="target", band_names=NAMES)

    assert list(sampled.table.columns) == ["target", *NAMES]


def test_wrong_number_of_band_names_raises(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5)], [1])

    with pytest.raises(ValueError, match="Mismatch in band names"):
        sample_raster(points, raster_path, target="target", band_names=NAMES[:2])


def test_target_named_like_a_band(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5)], [1], target_name="b0")

    with pytest.raises(ValueError, match="rename_target"):
        sample_raster(points, raster_path, target="b0", band_names=NAMES)

    sampled = sample_raster(
        points, raster_path, target="b0", band_names=NAMES, rename_target="class"
    )
    assert list(sampled.table.columns) == ["class", *NAMES]
    assert sampled.target == "class"


def test_read_band_names(tmp_path):
    path = tmp_path / "names.txt"
    # Bytes: write_text would turn "\n" into "\r\n" on Windows
    path.write_bytes(b"a\r\nb\n")

    assert read_band_names(path) == ["a", "b"]


def test_set_band_descriptions(tmp_path, raster_path):
    copy = tmp_path / "copy.tif"
    copy.write_bytes(raster_path.read_bytes())

    set_band_descriptions(copy, NAMES)

    with rio.open(copy) as src:
        assert list(src.descriptions) == NAMES


def test_set_band_descriptions_wrong_count_raises(tmp_path, raster_path):
    copy = tmp_path / "copy.tif"
    copy.write_bytes(raster_path.read_bytes())

    with pytest.raises(ValueError, match="2 descriptions for 4 bands"):
        set_band_descriptions(copy, NAMES[:2])


def test_counts_of_removed_points(tmp_path, raster_path):
    # outside, nodata, one pixel with two targets, one with the same target
    pixels = [(-5, 3), (5, 5), (30, 5), (30, 5), (31, 5), (31, 5), (32, 5)]
    points = pixel_points(tmp_path / "points.gpkg", pixels, [1, 1, 1, 2, 3, 3, 4])

    sampled = sample_raster(points, raster_path, target="target", duplicates="first")

    assert list(sampled.table["target"]) == [1, 3, 4]
    assert (sampled.dropped, sampled.duplicates, sampled.conflicts) == (4, 2, 1)


def test_policies_are_checked(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5)], [1])

    with pytest.raises(ValueError, match="dropna"):
        sample_raster(points, raster_path, target="target", dropna="some")
    with pytest.raises(ValueError, match="duplicates"):
        sample_raster(points, raster_path, target="target", duplicates="last")


def test_raster_without_nodata_warns(tmp_path, raster_data, caplog):
    raster = write_raster(tmp_path / "raster.tif", raster_data, nodata=None)
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5)], [1])

    sample_raster(points, raster, target="target")
    assert "declares no nodata value" in caplog.text

    caplog.clear()
    sample_raster(points, raster, target="target", nodata=0)
    assert "declares no nodata value" not in caplog.text
