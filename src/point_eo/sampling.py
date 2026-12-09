"""Sampling the bands of a raster at points into a training table"""

import logging
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio as rio

logger = logging.getLogger(__name__)


@dataclass
class SampledPoints:
    points: gpd.GeoDataFrame  # the rows kept, with the target and the bands
    target: str  # name of the target column, after renaming
    bands: list[str]  # names of the band columns, in raster band order
    dropped: int  # number of points that were removed
    coords: pd.DataFrame | None = None  # x and y in the raster CRS, if asked for

    @property
    def table(self) -> pd.DataFrame:
        """The training table: the target first, then the bands, then x and y if
        the coordinates were asked for"""
        table = pd.DataFrame(self.points[[self.target, *self.bands]])
        if self.coords is not None:
            table = pd.concat([table, self.coords], axis=1)
        return table


def read_band_names(path: str | Path) -> list[str]:
    """Reads band names, one per line"""
    with Path(path).open(encoding="utf-8") as f:
        return [line.strip() for line in f.read().splitlines()]


def sample_points(gdf: gpd.GeoDataFrame, src) -> tuple[np.ndarray, np.ndarray]:
    """Samples all bands of an open raster at the points.

    Returns the values (points, bands) and a boolean array that is False for
    points outside the raster or where all bands are nodata.
    """
    if gdf.crs is None:
        raise ValueError("The points have no CRS")
    if src.crs is None:
        raise ValueError("The raster has no CRS")
    points = gdf.geometry.to_crs(src.crs)

    values = np.empty((len(gdf), src.count), dtype=src.dtypes[0])
    has_data = np.zeros(len(gdf), dtype=bool)
    samples = src.sample(zip(points.x, points.y, strict=True), masked=True)
    for i, sample in enumerate(samples):
        values[i] = sample.data
        has_data[i] = not np.ma.getmaskarray(sample).all()
    return values, has_data


def sample_raster(
    points: str | Path | gpd.GeoDataFrame,
    raster: str | Path,
    *,
    target: str,
    rename_target: str | None = None,
    band_names: list[str] | None = None,
    dropna: float | None = None,
    coords: bool = False,
) -> SampledPoints:
    """Samples a raster at points and keeps the points that have data.

    Points are reprojected to the CRS of the raster. Points outside the raster,
    on nodata (all bands) or with a missing target are dropped, and so are
    points where all bands equal `dropna`. The bands are named band0, band1, ...
    unless band_names is given. If a band has the same name as the target,
    rename_target is required. With coords the table also gets the columns x and
    y, the coordinates of the points in the CRS of the raster. They are not
    features: they let `analysis` split the data by location.
    """
    gdf = gpd.read_file(points) if not isinstance(points, gpd.GeoDataFrame) else points
    if target not in gdf.columns:
        raise ValueError(
            f"No column '{target}' in the points. Columns: {', '.join(gdf.columns)}"
        )
    logger.info("Sampling raster %s", raster)
    with rio.open(raster) as src:
        values, has_data = sample_points(gdf, src)
        xy = gdf.geometry.to_crs(src.crs) if coords else None

    bands = [f"band{i}" for i in range(values.shape[1])]
    if band_names is not None:
        if len(band_names) != len(bands):
            raise ValueError(
                f"Mismatch in band names ({len(band_names)}) "
                f"and number of bands ({len(bands)})"
            )
        bands = list(band_names)

    # A band may have the same name as the target
    if target in bands and not rename_target:
        raise ValueError(
            "One of the band names is the same as the target. Set rename_target"
        )
    if rename_target:
        gdf = gdf.rename({target: rename_target}, axis=1)
        target = rename_target

    if coords and {"x", "y"} & set([*bands, target]):
        raise ValueError(
            "coords adds the columns x and y, but a band or the target is named x or y"
        )
    gdf[bands] = values

    # The same rows go to both outputs
    keep = has_data & gdf[[target, *bands]].notna().all(axis=1).to_numpy()
    if dropna is not None:
        keep &= ~(values == dropna).all(axis=1)
    if not keep.any():
        raise ValueError(
            "No points with data. Check that the points overlap the raster"
        )
    dropped = int((~keep).sum())
    if dropped:
        logger.info(
            "Dropped %d of %d points: outside the raster, on nodata or with "
            "missing values",
            dropped,
            len(keep),
        )
    return SampledPoints(
        points=gdf.loc[keep].reset_index(drop=True),
        target=target,
        bands=bands,
        dropped=dropped,
        coords=(
            pd.DataFrame({"x": xy.x, "y": xy.y}).loc[keep].reset_index(drop=True)
            if xy is not None
            else None
        ),
    )
