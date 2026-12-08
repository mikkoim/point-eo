import pandas as pd
import pytest

from conftest import BANDS, CRS, pixel_points, run_cli

BAND_COLUMNS = [f"band{i}" for i in range(BANDS)]


def sample(points, raster, out_folder, *extra):
    run_cli(
        "sample_raster",
        "--input", points,
        "--input_raster", raster,
        "--target", "target",
        "--out_folder", out_folder,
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


@pytest.mark.xfail(strict=True, reason="B1: points are not reprojected")
def test_points_are_reprojected(tmp_path, raster_path, sample_pixels):
    targets = range(len(sample_pixels))
    native = pixel_points(tmp_path / "native.gpkg", sample_pixels, targets)
    lonlat = pixel_points(
        tmp_path / "lonlat.gpkg", sample_pixels, targets, crs="EPSG:4326"
    )

    expected = sample(native, raster_path, tmp_path / "native")
    df = sample(lonlat, raster_path, tmp_path / "lonlat")

    pd.testing.assert_frame_equal(df, expected)


@pytest.mark.xfail(strict=True, reason="B2: nodata and outside points are kept")
def test_points_without_data_are_dropped(tmp_path, raster_path):
    outside = [(-5, 3), (3, 100)]
    nodata = [(5, 5), (19, 35)]
    inside = [(30, 5), (5, 50)]
    pixels = outside + nodata + inside
    points = pixel_points(tmp_path / "points.gpkg", pixels, range(len(pixels)))

    df = sample(points, raster_path, tmp_path / "out")

    assert list(df["target"]) == [4, 5]
