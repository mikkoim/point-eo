"""Training tables: a target column, feature columns and optional extra columns"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


@dataclass
class TrainingTable:
    features: pd.DataFrame
    target: pd.Series  # class labels as strings
    # Columns that are neither target nor features (coordinates, groups): only
    # used to split the data in cross-validation
    extra: pd.DataFrame | None = None

    @property
    def feature_names(self) -> list[str]:
        return [str(c) for c in self.features.columns]


def read_table(
    path: str | Path,
    *,
    target: str | None = None,
    features: list[str] | None = None,
    extra: list[str] | None = None,
    separator: str = ",",
    decimal: str = ".",
) -> TrainingTable:
    """Reads a CSV into a target, features and extra columns.

    By default the first column is the target and all the others are features.
    `target` names another column. `extra` names columns that are kept
    separately (coordinates, groups) and are not features. `features` lists
    the feature columns; the default is every column that is not the target
    or extra.

    Class labels are strings, also when they are numbers. A missing target, a
    missing column and a feature that is not a number are errors.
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

    target = df.columns[0] if target is None else target
    extra = list(extra or [])
    for role, names in (
        ("target", [target]),
        ("feature", features or []),
        ("extra", extra),
    ):
        missing = [n for n in names if n not in df.columns]
        if missing:
            raise ValueError(
                f"No {role} column {', '.join(map(str, missing))} in {path}. "
                f"Columns: {', '.join(map(str, df.columns))}. {hint}"
            )
    if target in extra:
        raise ValueError(f"The target column {target} cannot also be used to split")
    if features is None:
        features = [c for c in df.columns if c != target and c not in extra]
    else:
        features = [f for f in features if f not in extra]
        if target in features:
            raise ValueError(f"The target column {target} is listed as a feature")
    if not features:
        raise ValueError(f"No feature columns in {path}. {hint}")

    y = df[target]
    if y.isna().any():
        raise ValueError(
            f"{y.isna().sum()} rows have no value in the target column {target}"
        )
    text = [
        str(name)
        for name, column in df[features].items()
        if not pd.api.types.is_numeric_dtype(column)
    ]
    if text:
        raise ValueError(
            f"Feature columns that are not numbers: {', '.join(text)}. {hint}"
        )
    return TrainingTable(
        features=df[features],
        target=y.astype(str),
        extra=df[extra] if extra else None,
    )


def drop_small_classes(
    table: TrainingTable, min_samples: int
) -> tuple[TrainingTable, list[str]]:
    """Removes classes with fewer than min_samples rows. Also returns their names"""
    counts = table.target.value_counts()
    removed = sorted(counts[counts < min_samples].index)
    keep = ~table.target.isin(removed)
    if not keep.any():
        raise ValueError(f"No class has {min_samples} or more samples")
    extra = None if table.extra is None else table.extra.loc[keep]
    return (
        TrainingTable(table.features.loc[keep], table.target.loc[keep], extra),
        removed,
    )
