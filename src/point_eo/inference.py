"""Pixel classification of arrays and rasters.

A pixel is classified independently of its neighbours. A pixel is nodata only
when all its bands are nodata.
"""

import numpy as np


def check_band_count(model, n_bands: int) -> None:
    n_features = getattr(model, "n_features_in_", None)
    if n_features is not None and n_features != n_bands:
        raise ValueError(
            f"The model expects {n_features} bands, but the raster has {n_bands}"
        )


def valid_mask(data: np.ndarray, nodata: float) -> np.ndarray:
    """(y, x) mask of a (bands, y, x) array, False where all bands are nodata"""
    empty = np.isnan(data) if np.isnan(nodata) else data == nodata
    return ~empty.all(axis=0)


def predict_array(model, data: np.ndarray, valid: np.ndarray | None = None) -> np.ndarray:
    """Class probabilities of every pixel.

    Args:
        model: fitted classifier with `predict_proba`
        data: (bands, y, x), bands in the order the model was trained on
        valid: (y, x) mask of the pixels to classify, all of them if None

    Returns:
        float32 (classes, y, x), classes in the order of `model.classes_`.
        NaN where `valid` is False.
    """
    data = np.asarray(data)
    if data.ndim != 3:
        raise ValueError(f"Expected a (bands, y, x) array, got shape {data.shape}")
    check_band_count(model, data.shape[0])

    if valid is None:
        valid = np.ones(data.shape[1:], dtype=bool)
    else:
        valid = np.asarray(valid, dtype=bool)
        if valid.shape != data.shape[1:]:
            raise ValueError(
                f"The mask has shape {valid.shape}, the data {data.shape[1:]}"
            )

    proba = np.full((len(model.classes_), *data.shape[1:]), np.nan, dtype=np.float32)
    if valid.any():
        proba[:, valid] = model.predict_proba(data[:, valid].T).T
    return proba
