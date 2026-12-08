"""Pixel classification of arrays and rasters.

A pixel is classified independently of its neighbours. A pixel is nodata only
when all its bands are nodata.
"""

import os
from pathlib import Path

import numpy as np
import rasterio as rio
from rasterio.windows import Window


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


def quantize(proba: np.ndarray, bit_depth: int = 8) -> np.ndarray:
    """Scales probabilities to 0 .. 2**bit_depth - 2. NaN becomes 2**bit_depth - 1"""
    if bit_depth not in (8, 16):
        raise ValueError(f"bit_depth must be 8 or 16, not {bit_depth}")
    nodata = 2**bit_depth - 1
    scaled = np.where(np.isnan(proba), nodata, np.rint(proba * (nodata - 1)))
    return scaled.astype(f"uint{bit_depth}")


def tile_windows(width: int, height: int, tile_size: int) -> list[Window]:
    return [
        Window(col, row, min(tile_size, width - col), min(tile_size, height - row))
        for row in range(0, height, tile_size)
        for col in range(0, width, tile_size)
    ]


def read_window(src, window: Window, nodata: float | None):
    """Data and valid mask. `nodata` overrides the mask of the raster"""
    if nodata is None:
        masked = src.read(window=window, masked=True)
        return masked.data, ~np.ma.getmaskarray(masked).all(axis=0)
    data = src.read(window=window)
    return data, valid_mask(data, nodata)


def predict_raster(
    model,
    input_path: str | Path,
    output_dir: str | Path,
    *,
    tile_size: int = 512,
    bit_depth: int = 8,
    nodata: float | None = None,
) -> Path:
    """Writes the class probabilities of a raster to `<input>_C.tif`.

    The output has the grid of the input, one band per class named after it,
    and values scaled to 0..1 by the band scale.
    """
    if tile_size < 1:
        raise ValueError(f"tile_size must be positive, not {tile_size}")
    out_path = Path(output_dir) / f"{Path(input_path).stem}_C.tif"
    temporary = out_path.with_name(out_path.name + ".tmp")
    classes = [str(c) for c in model.classes_]
    out_nodata = 2**bit_depth - 1

    with rio.open(input_path) as src:
        check_band_count(model, src.count)
        profile = dict(
            driver="GTiff",
            width=src.width,
            height=src.height,
            count=len(classes),
            dtype=f"uint{bit_depth}",
            nodata=out_nodata,
            crs=src.crs,
            transform=src.transform,
            tiled=True,
            compress="deflate",
            bigtiff="if_safer",
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        any_valid = False
        with rio.open(temporary, "w", **profile) as dst:
            for i, name in enumerate(classes):
                dst.set_band_description(i + 1, name)
            dst.scales = [1 / (out_nodata - 1)] * len(classes)
            for window in tile_windows(src.width, src.height, tile_size):
                data, valid = read_window(src, window, nodata)
                any_valid = any_valid or valid.any()
                proba = predict_array(model, data, valid)
                dst.write(quantize(proba, bit_depth), window=window)

    if not any_valid:
        temporary.unlink()
        raise RuntimeError(f"No valid pixels in {input_path}")
    os.replace(temporary, out_path)
    return out_path
