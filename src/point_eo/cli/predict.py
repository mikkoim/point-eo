"""
Classifies a raster: probabilities, classes and confidence
"""

from point_eo.cli.common import FORMAT_NOTE, log_handlers


def output_list(value):
    return [item.strip() for item in value.split(",") if item.strip()]


def add_args(subparser):
    parser = subparser.add_parser(
        "predict",
        help="Classify a raster with a trained model",
        description="Classifies a raster tile by tile and writes Cloud Optimized "
        "GeoTIFFs of probabilities, classes and confidence.",
    )
    parser.set_defaults(func=main)
    parser.add_argument("--model", required=True, help="Location of the pickled model")
    parser.add_argument(
        "--input_raster", required=True, help="The input raster to be classified"
    )
    parser.add_argument("--out_folder", required=True, help="Output folder")
    parser.add_argument(
        "--outputs",
        type=output_list,
        help="Comma separated list of the rasters to write: proba (one band per "
        "class), class and confidence. Default all three",
    )
    parser.add_argument(
        "--class_table",
        help="CSV with the columns code,name[,label][,color] that sets the "
        "values, names and colours of the class raster. Default: classes numbered "
        "from 1",
    )
    parser.add_argument(
        "--extent",
        help="Geometry file. Only pixels inside it are classified and the output "
        "is cropped to its bounds",
    )
    parser.add_argument(
        "--tile_size",
        type=int,
        help="Side of the processing tiles in pixels. Default: chosen from "
        "--workers and --memory_mb",
    )
    parser.add_argument(
        "--workers",
        type=int,
        help="Tiles classified at the same time. Default: the number of CPUs",
    )
    parser.add_argument(
        "--memory_mb",
        type=int,
        default=4096,
        help="Approximate memory for the tiles being classified, not counting the "
        "model and the GDAL cache. Limits --workers. Default 4096",
    )
    parser.add_argument(
        "--bit_depth",
        type=int,
        choices=[8, 16],
        default=8,
        help="Bits of the probability and confidence rasters. Default 8",
    )
    parser.add_argument(
        "--nodata",
        type=float,
        help="Value that marks nodata, instead of the nodata value of the raster. "
        "A pixel is nodata when all its bands are",
    )
    parser.add_argument(
        "--assign_crs", help="CRS of the outputs, only for rasters without one"
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace earlier outputs and discard the tiles of an unfinished run",
    )
    parser.add_argument(
        "--keep_tiles",
        action="store_true",
        help="Keep the tiles after joining them into the outputs",
    )
    parser.add_argument(
        "--verbose", type=int, default=1, help="0 shows only warnings. Default 1"
    )


def main(args):
    from point_eo.inference import OUTPUTS, predict_raster

    if args.verbose:
        print(FORMAT_NOTE)
    with log_handlers(args.verbose):
        result = predict_raster(
            args.model,
            args.input_raster,
            args.out_folder,
            extent=args.extent,
            outputs=OUTPUTS if args.outputs is None else args.outputs,
            class_table=args.class_table,
            tile_size=args.tile_size,
            workers=args.workers,
            memory_mb=args.memory_mb,
            bit_depth=args.bit_depth,
            nodata=args.nodata,
            assign_crs=args.assign_crs,
            overwrite=args.overwrite,
            keep_tiles=args.keep_tiles,
            progress=args.verbose > 0,
        )
    if args.verbose:
        for path in result.outputs.values():
            print(f"Wrote {path}")
