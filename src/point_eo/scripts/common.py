"""Shared by the commands"""

import argparse
import logging
from contextlib import contextmanager

# Shown during 0.2.x
FORMAT_NOTE = (
    "Note: probability and class rasters differ from those of point-eo 0.1.x, "
    "see changelog.md"
)


@contextmanager
def log_handlers(verbose: int = 1, log_file=None):
    """Shows the log messages of the package while a command runs.

    They go to stderr and, if given, to log_file. The handlers are removed
    afterwards, so that several commands can run in one process.
    """
    logger = logging.getLogger("point_eo")
    handlers = [logging.StreamHandler()]
    if log_file is not None:
        handlers.append(logging.FileHandler(log_file, mode="w", encoding="utf-8"))
    level = logger.level
    for handler in handlers:
        logger.addHandler(handler)
    logger.setLevel(logging.INFO if verbose else logging.WARNING)
    try:
        yield
    finally:
        for handler in handlers:
            logger.removeHandler(handler)
            handler.close()
        logger.setLevel(level)


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, not {number}")
    return number


def add_table_args(parser):
    """Arguments of the commands that read a training table"""
    parser.add_argument(
        "--input",
        required=True,
        help="CSV with the training data. The first column is the target, the "
        "others are features in the band order of the raster",
    )
    parser.add_argument(
        "--out_folder",
        default="model_fitting",
        help="Output folder. Default model_fitting",
    )
    parser.add_argument(
        "--out_prefix", required=True, help="Start of the names of the outputs"
    )
    parser.add_argument(
        "--separator", default=",", help="Column separator of the CSV. Default ','"
    )
    parser.add_argument(
        "--decimal", default=".", help="Decimal character of the CSV. Default '.'"
    )
    parser.add_argument(
        "--remove_classes_smaller_than",
        type=int,
        help="Classes with fewer samples than this are removed. Default: none",
    )
    parser.add_argument(
        "--random_seed", type=int, help="Set a value for reproducible results"
    )


def load_table(args):
    """The training table of args, with its columns and classes logged"""
    from point_eo import tables

    logger = logging.getLogger(__name__)
    table = tables.read_table(args.input, separator=args.separator, decimal=args.decimal)
    logger.info("Input: %s", args.input)
    logger.info("Target column: %s", table.target.name)
    logger.info("Feature columns:")
    for i, name in enumerate(table.feature_names, start=1):
        logger.info("  %d\t%s", i, name)
    logger.info("Rows: %d", len(table.target))

    removed = []
    if args.remove_classes_smaller_than:
        table, removed = tables.drop_small_classes(
            table, args.remove_classes_smaller_than
        )
        if removed:
            logger.info(
                "Removed classes with fewer than %d samples: %s",
                args.remove_classes_smaller_than,
                ", ".join(removed),
            )
    logger.info(
        "\nSamples per class:\n%s\n", table.target.value_counts().to_string()
    )
    return table, removed
