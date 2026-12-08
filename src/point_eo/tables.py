"""Training tables: the target in the first column, features in the others"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass
class TrainingTable:
    features: pd.DataFrame
    target: pd.Series  # class labels as strings

    @property
    def feature_names(self) -> list[str]:
        return [str(c) for c in self.features.columns]


def read_table(
    path: str | Path, *, separator: str = ",", decimal: str = "."
) -> TrainingTable:
    """Reads a CSV whose first column is the target and the others features.

    Class labels are strings, also when they are numbers. A missing target and a
    feature that is not a number are errors.
    """
    path = Path(path)
    if path.suffix.lower() in (".shp", ".geojson", ".gpkg"):
        raise ValueError(f"{path} is not a CSV file. sample_raster writes one")
    hint = (
        f"Check the separator and decimal arguments "
        f"(separator={separator!r}, decimal={decimal!r})"
    )
    try:
        df = pd.read_csv(path, sep=separator, decimal=decimal)
    except pd.errors.ParserError as error:
        raise ValueError(f"Cannot read {path}: {error}. {hint}") from error
    if df.shape[1] < 2:
        raise ValueError(f"{path} has only one column. {hint}")

    target = df.iloc[:, 0]
    features = df.iloc[:, 1:]
    if target.isna().any():
        raise ValueError(
            f"{target.isna().sum()} rows have no value in the target column "
            f"{target.name}"
        )
    text = [
        str(name)
        for name, column in features.items()
        if not pd.api.types.is_numeric_dtype(column)
    ]
    if text:
        raise ValueError(
            f"Feature columns that are not numbers: {', '.join(text)}. {hint}"
        )
    return TrainingTable(features=features, target=target.astype(str))


def drop_small_classes(
    table: TrainingTable, min_samples: int
) -> tuple[TrainingTable, list[str]]:
    """Removes classes with fewer than min_samples rows. Also returns their names"""
    counts = table.target.value_counts()
    removed = sorted(counts[counts < min_samples].index)
    keep = ~table.target.isin(removed)
    if not keep.any():
        raise ValueError(f"No class has {min_samples} or more samples")
    return TrainingTable(table.features.loc[keep], table.target.loc[keep]), removed
