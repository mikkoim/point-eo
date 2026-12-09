"""Selecting features"""

import logging

import numpy as np
from sklearn.base import clone
from sklearn.feature_selection import SequentialFeatureSelector

logger = logging.getLogger(__name__)


def select_features(
    estimator,
    X: np.ndarray,
    y: np.ndarray,
    feature_names: list[str],
    *,
    n_features: int | str = "auto",
    direction: str = "forward",
) -> list[str]:
    """Names of the features chosen by sequential selection, in column order.

    The estimator itself is not fitted. This fits it many times and is slow
    with many features.
    """
    selector = SequentialFeatureSelector(
        clone(estimator), direction=direction, n_features_to_select=n_features
    )
    selector.fit(X, y)
    return [
        name
        for name, keep in zip(feature_names, selector.get_support(), strict=True)
        if keep
    ]
