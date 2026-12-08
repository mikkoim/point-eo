import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rioxarray
from matplotlib.colors import to_rgba


# Value of the class raster where there is no prediction
CLASS_NODATA = 65535


def read_label_map(path, band_count):
    """Reads the class names, one per line, one for each band"""
    with open(path) as f:
        labels = [line.strip() for line in f.read().splitlines() if line.strip()]
    if len(labels) != band_count:
        raise ValueError(
            f"{path} has {len(labels)} labels, but the raster has {band_count} bands"
        )
    return labels


def class_colors(n):
    """RGBA colours (0-255) for n classes. Distinct up to 60 classes"""
    colors = [
        color
        for name in ("tab20", "tab20b", "tab20c")
        for color in plt.get_cmap(name).colors
    ]
    if n > len(colors):
        print(f"Warning: more than {len(colors)} classes, some colours repeat")
    return [
        (np.array(to_rgba(colors[i % len(colors)])) * 255).astype(np.uint8)
        for i in range(n)
    ]


def save_raster(x, name, crs):
    x.rio.to_raster(name, compress="LZW", crs=crs, tiled=True, windowed=True)


def add_args(subparser):
    parser = subparser.add_parser("postprocess_prediction")

    parser.add_argument("--input_raster", type=str, required=True)
    parser.add_argument("--out_folder", type=str, required=True)
    parser.add_argument("--label_map", type=str)
    parser.add_argument("--crs", type=str, required=False, default="EPSG:3067")


def main(args):
    input_raster = Path(args.input_raster)
    out_folder = Path(args.out_folder)
    out_folder.mkdir(exist_ok=True, parents=True)

    chunk_s = 2**10
    xds = rioxarray.open_rasterio(
        args.input_raster,
        chunks={"band": -1, "x": chunk_s, "y": chunk_s},
        lock=False,
        parallel=True,
    )

    # Read before writing anything, so that a wrong label map fails early
    if args.label_map:
        classes = read_label_map(args.label_map, xds.rio.count)

    # Areas without a prediction are zero (or nodata) in all bands
    empty = (xds == 0).all("band")
    if xds.rio.nodata is not None:
        empty = empty | (xds == xds.rio.nodata).all("band")

    S = xds.argmax("band").where(~empty, CLASS_NODATA).astype("uint16")
    M = xds.max("band").where(~empty, 0).astype("uint16")
    S.rio.write_nodata(CLASS_NODATA, inplace=True)
    M.rio.write_nodata(0, inplace=True)

    save_raster(S, out_folder / f"{input_raster.stem}_S.tif", args.crs)
    save_raster(M, out_folder / f"{input_raster.stem}_M.tif", args.crs)
    print("Saved S and M rasters")

    if args.label_map:
        print(classes)

        def create_qgis_colormap(outname, classes):
            with open(outname, "w") as f:
                for i, (classname, rgb) in enumerate(
                    zip(classes, class_colors(len(classes)))
                ):
                    f.write(str(i) + " ")
                    f.writelines([str(x) + " " for x in rgb])
                    f.write(str(classname) + "\n")

        create_qgis_colormap(
            Path(out_folder) / f"{input_raster.stem}_cmap.txt", classes
        )
