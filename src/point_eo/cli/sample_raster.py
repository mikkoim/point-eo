"""
Samples the bands of a raster at points
"""

from pathlib import Path
from pprint import pprint

ALIASES = {"--input": "--points"}


def add_args(subparser):
    parser = subparser.add_parser(
        "sample_raster",
        help="Sample a raster at points into a training table",
        description="Samples all bands of a raster at points. Writes a training "
        "table (CSV) and the same rows with their geometry.",
    )
    parser.set_defaults(func=main)
    parser.add_argument(
        "--points", required=True, help="Geometry file with the points and the target"
    )
    parser.add_argument("--input_raster", required=True, help="Raster to sample")
    parser.add_argument(
        "--target", required=True, help="Column of the points with the class"
    )
    parser.add_argument("--rename_target", help="target column is renamed to this")
    parser.add_argument("--band_names", help="file with band names as rows")
    parser.add_argument(
        "--dropna",
        type=float,
        help="also drops points where all bands have this value. Points outside "
        "the raster or on its nodata value are always dropped",
    )
    parser.add_argument(
        "--out_prefix", default="", help="Start of the names of the outputs"
    )
    parser.add_argument(
        "--out_folder",
        default=".",
        help="Output folder. Default: the current folder",
    )
    parser.add_argument(
        "--shp",
        action="store_true",
        help="Write the geometries as a Shapefile instead of GeoJSON",
    )


def sample_points(gdf, src):
    """Samples all bands of src at the points.

    Returns the values (points, bands) and a boolean array that is False for
    points outside the raster or where all bands are nodata.
    """
    import numpy as np

    if gdf.crs is None:
        raise ValueError("The points have no CRS")
    if src.crs is None:
        raise ValueError("The raster has no CRS")
    points = gdf.geometry.to_crs(src.crs)

    values = np.empty((len(gdf), src.count), dtype=src.dtypes[0])
    has_data = np.zeros(len(gdf), dtype=bool)
    samples = src.sample(zip(points.x, points.y), masked=True)
    for i, sample in enumerate(samples):
        values[i] = sample.data
        has_data[i] = not np.ma.getmaskarray(sample).all()
    return values, has_data


def main(args):
    import geopandas as gpd
    import rasterio as rio

    # Read files
    gdf = gpd.read_file(args.points)
    if args.target not in gdf.columns:
        raise ValueError(
            f"No column '{args.target}' in {args.points}. "
            f"Columns: {', '.join(gdf.columns)}"
        )
    print(f"Sampling raster {args.input_raster} using points from {args.points}")

    # Sample points
    with rio.open(args.input_raster) as src:
        values, has_data = sample_points(gdf, src)

    # Fix dataframe
    bands = [f"band{i}" for i in range(values.shape[1])]

    if args.band_names:
        with open(args.band_names) as f:
            lines = f.readlines()
        bandnames = [l.strip() for l in lines]
        print("Using bandnames:")
        pprint(bandnames)
        if len(bands) != len(bandnames):
            raise Exception(
                f"Mismatch in band names in file ({len(bandnames)})"
                f" and number of bands ({len(bands)})"
            )
        else:
            bands = bandnames

    # Handle situation where the target band has the same name as
    # one of the sample bands
    if args.target in bands:
        if not args.rename_target:
            raise Exception(
                "One of the band names is same as the target. Set --rename_target"
            )
        target = args.rename_target
        gdf = gdf.rename({args.target: target}, axis=1)
        print(
            f"Target column has same name as bands. Renamed target column to {target}"
        )
    elif args.rename_target:
        target = args.rename_target
        gdf = gdf.rename({args.target: target}, axis=1)
    else:
        target = args.target

    gdf[bands] = values

    # Drop points without data. The same rows go to both outputs
    keep = has_data & gdf[[target] + bands].notna().all(axis=1).to_numpy()
    if args.dropna is not None:
        keep &= ~(values == args.dropna).all(axis=1)
    if not keep.any():
        raise ValueError(
            "No points with data. Check that the points overlap the raster"
        )
    if not keep.all():
        print(
            f"Dropped {(~keep).sum()} of {len(keep)} points: "
            "outside the raster, on nodata or with missing values"
        )
    gdf = gdf.loc[keep].reset_index(drop=True)

    # Create df for csv
    df = gdf[[target] + bands]

    # Saving
    shp_stem = Path(args.points).stem
    raster_stem = Path(args.input_raster).stem

    out_folder = Path(args.out_folder)
    out_folder.mkdir(parents=True, exist_ok=True)
    out_stem = f"{raster_stem}__{shp_stem}__{args.target}"
    if args.out_prefix != "":
        out_stem = f"{args.out_prefix}__{out_stem}"

    suffix = ".shp" if args.shp else ".geojson"

    gdf.to_file(out_folder / f"{out_stem}{suffix}")
    df.to_csv(out_folder / f"{out_stem}.csv", index=False)
    print(f"Saved outputs to {out_folder / f'{out_stem}.csv'}")
