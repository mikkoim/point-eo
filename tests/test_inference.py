"""The library functions behind `predict`"""

import numpy as np
import pytest

from conftest import BANDS, CLASSES, HEIGHT, WIDTH
from point_eo.inference import predict_array, valid_mask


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
