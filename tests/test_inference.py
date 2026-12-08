"""The library functions behind `predict`"""

import numpy as np
import pytest
import rasterio as rio

from conftest import BANDS, CLASSES, CRS, HEIGHT, TRANSFORM, WIDTH, write_raster
from point_eo.inference import predict_array, predict_raster, quantize, valid_mask


def expected_proba(model, data):
    pixels = data.reshape(BANDS, -1).T
    return model.predict_proba(pixels).T.reshape(len(CLASSES), HEIGHT, WIDTH)


def test_predict_array(model, raster_data, valid):
    proba = predict_array(model, raster_data, valid)

    assert proba.dtype == np.float32
    assert np.isnan(proba[:, ~valid]).all()
    np.testing.assert_allclose(
        proba[:, valid], expected_proba(model, raster_data)[:, valid], rtol=1e-6
    )


def test_predict_array_without_mask_classifies_everything(model, raster_data):
    assert not np.isnan(predict_array(model, raster_data)).any()


def test_predict_array_without_valid_pixels(model, raster_data):
    proba = predict_array(model, raster_data, np.zeros((HEIGHT, WIDTH), dtype=bool))

    assert np.isnan(proba).all()


def test_predict_array_checks_shapes(model, raster_data, valid):
    with pytest.raises(ValueError, match="bands"):
        predict_array(model, raster_data[:3])
    with pytest.raises(ValueError, match="mask"):
        predict_array(model, raster_data, valid[:-1])
    with pytest.raises(ValueError, match="bands, y, x"):
        predict_array(model, raster_data[0])


@pytest.mark.parametrize("nodata", [0, np.nan])
def test_pixel_is_nodata_when_all_bands_are(nodata):
    data = np.array([[[nodata, nodata, 1.0]], [[nodata, 1.0, 1.0]]])

    np.testing.assert_array_equal(valid_mask(data, nodata), [[False, True, True]])


def read_proba(path):
    """Probabilities as 0..1 and the mask of predicted pixels"""
    with rio.open(path) as src:
        data = src.read()
        valid = ~(data == src.nodata).all(axis=0)
        return data * np.array(src.scales)[:, None, None], valid


def test_quantize():
    proba = np.array([0, 0.5, 0.999, 1, np.nan])

    np.testing.assert_array_equal(quantize(proba), [0, 127, 254, 254, 255])
    assert quantize(proba, 16).tolist() == [0, 32767, 65468, 65534, 65535]
    with pytest.raises(ValueError, match="bit_depth"):
        quantize(proba, 32)


@pytest.mark.parametrize("tile_size", [16, 23, 1000])
def test_predict_raster(
    tmp_path, model, raster_path, raster_data, valid, tile_size
):
    out = predict_raster(model, raster_path, tmp_path, tile_size=tile_size)

    with rio.open(out) as src:
        assert src.transform == TRANSFORM
        assert src.crs == rio.CRS.from_string(CRS)
        assert src.nodata == 255
        assert list(src.descriptions) == [str(c) for c in CLASSES]
    proba, predicted = read_proba(out)
    np.testing.assert_array_equal(predicted, valid)
    np.testing.assert_allclose(
        proba[:, valid], expected_proba(model, raster_data)[:, valid], atol=0.5 / 254
    )


def test_nodata_override(tmp_path, model, raster_data, valid):
    raster = write_raster(tmp_path / "undeclared.tif", raster_data, nodata=None)

    everything = predict_raster(model, raster, tmp_path / "a")
    overridden = predict_raster(model, raster, tmp_path / "b", nodata=0)

    assert read_proba(everything)[1].all()
    np.testing.assert_array_equal(read_proba(overridden)[1], valid)


def test_raster_without_data_leaves_nothing(tmp_path, model, raster_data):
    raster = write_raster(tmp_path / "empty.tif", raster_data * 0)

    with pytest.raises(RuntimeError, match="No valid pixels"):
        predict_raster(model, raster, tmp_path / "out")

    assert not list((tmp_path / "out").iterdir())
