import geopandas as gpd
import pandas as pd
import pytest

from conftest import BANDS, pixel_points, run_cli, write_raster

BAND_COLUMNS = [f"band{i}" for i in range(BANDS)]


def sample(points, raster, out_folder, *extra):
    run_cli(
        "sample_raster",
        "--points",
        points,
        "--input_raster",
        raster,
        "--target",
        "target",
        "--out_folder",
        out_folder,
        *extra,
    )
    (csv,) = out_folder.glob("*.csv")
    return pd.read_csv(csv)


def test_sampled_values(tmp_path, raster_path, raster_data, sample_pixels):
    targets = range(len(sample_pixels))
    points = pixel_points(tmp_path / "points.gpkg", sample_pixels, targets)

    df = sample(points, raster_path, tmp_path / "out")

    assert list(df.columns) == ["target"] + BAND_COLUMNS
    assert list(df["target"]) == list(targets)
    expected = [raster_data[:, r, c] for r, c in sample_pixels]
    assert (df[BAND_COLUMNS].to_numpy() == expected).all()


def test_points_are_reprojected(tmp_path, raster_path, sample_pixels):
    targets = range(len(sample_pixels))
    native = pixel_points(tmp_path / "native.gpkg", sample_pixels, targets)
    lonlat = pixel_points(
        tmp_path / "lonlat.gpkg", sample_pixels, targets, crs="EPSG:4326"
    )

    expected = sample(native, raster_path, tmp_path / "native")
    df = sample(lonlat, raster_path, tmp_path / "lonlat")

    pd.testing.assert_frame_equal(df, expected)


def test_points_without_data_are_dropped(tmp_path, raster_path):
    outside = [(-5, 3), (3, 100)]
    nodata = [(5, 5), (19, 35)]
    inside = [(30, 5), (5, 50)]
    pixels = outside + nodata + inside
    points = pixel_points(tmp_path / "points.gpkg", pixels, range(len(pixels)))

    df = sample(points, raster_path, tmp_path / "out")

    assert list(df["target"]) == [4, 5]


def test_points_without_crs_raise(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.shp", [(30, 5)], [1])
    points.with_suffix(".prj").unlink()

    with pytest.raises(ValueError, match="CRS"):
        sample(points, raster_path, tmp_path / "out")


def test_no_points_with_data_raises(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(5, 5)], [1])

    with pytest.raises(ValueError, match="No points with data"):
        sample(points, raster_path, tmp_path / "out")


@pytest.mark.parametrize("value", [0, 7])
def test_dropna_drops_the_given_value(tmp_path, raster_data, value):
    data = raster_data.copy()
    data[:, 30, 5] = value
    raster = write_raster(tmp_path / "raster.tif", data, nodata=None)
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5), (30, 6)], [1, 2])

    df = sample(points, raster, tmp_path / "out", "--dropna", value)

    assert list(df["target"]) == [2]


def test_csv_and_geojson_have_the_same_rows(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(5, 5), (30, 5)], [1, 2])

    df = sample(points, raster_path, tmp_path / "out")

    (geojson,) = (tmp_path / "out").glob("*.geojson")
    assert list(gpd.read_file(geojson)["target"]) == list(df["target"]) == [2]


def test_dots_in_file_names_are_kept(tmp_path, raster_data):
    raster = write_raster(tmp_path / "s2.v2.tif", raster_data)
    points = pixel_points(tmp_path / "field.2024.gpkg", [(30, 5)], [1])

    sample(points, raster, tmp_path / "out")

    assert (tmp_path / "out" / "s2.v2__field.2024__target.csv").exists()


def test_missing_target_column_raises(tmp_path, raster_path):
    points = pixel_points(tmp_path / "points.gpkg", [(30, 5)], [1], target_name="other")

    with pytest.raises(ValueError, match="No column 'target'"):
        sample(points, raster_path, tmp_path / "out")
