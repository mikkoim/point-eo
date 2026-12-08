"""Building, cross-validating and fitting classifiers"""

import logging
from dataclasses import dataclass

import numpy as np
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, StratifiedShuffleSplit

from point_eo.evaluation import scores
from point_eo.importance import permutation_scores

logger = logging.getLogger(__name__)


@dataclass
class Fold:
    y_true: np.ndarray
    y_pred: np.ndarray
    importances: np.ndarray | None = None  # (features, repeats)


@dataclass
class CrossValidation:
    classes: list[str]  # of all the data, not only the tested folds
    folds: list[Fold]

    @property
    def y_true(self) -> np.ndarray:
        return np.concatenate([fold.y_true for fold in self.folds])

    @property
    def y_pred(self) -> np.ndarray:
        return np.concatenate([fold.y_pred for fold in self.folds])


def build_random_forest(
    *,
    n_estimators: int = 100,
    criterion: str = "gini",
    max_depth: int | None = None,
    random_state: int | None = None,
) -> RandomForestClassifier:
    return RandomForestClassifier(
        n_estimators=n_estimators,
        criterion=criterion,
        max_depth=max_depth,
        random_state=random_state,
        n_jobs=-1,
    )


def cross_validate(
    estimator,
    X: np.ndarray,
    y: np.ndarray,
    *,
    n_splits: int = 5,
    random_state: int | None = None,
    importance_repeats: int = 0,
) -> CrossValidation:
    """Stratified cross-validation, keeping the predictions of every fold.

    With n_splits=1 there is one split with 20 % of the data for testing.
    With importance_repeats the permutation importance of each test fold is
    computed too. The estimator itself is not fitted.
    """
    classes, counts = np.unique(y, return_counts=True)
    if n_splits == 1:
        splitter = StratifiedShuffleSplit(
            n_splits=1, test_size=0.2, random_state=random_state
        )
    else:
        splitter = StratifiedKFold(
            n_splits=n_splits, shuffle=True, random_state=random_state
        )
        for name, count in zip(classes, counts):
            if count < n_splits:
                logger.warning(
                    "Class %s has %d samples, fewer than the %d folds",
                    name,
                    count,
                    n_splits,
                )

    folds = []
    for i, (train, test) in enumerate(splitter.split(X, y)):
        model = clone(estimator).fit(X[train], y[train])
        fold = Fold(y_true=y[test], y_pred=model.predict(X[test]))
        result = scores(fold.y_true, fold.y_pred)
        logger.info(
            "Fold %d: accuracy %.3f, weighted F1 %.3f",
            i,
            result["accuracy"],
            result["f1_weighted"],
        )
        if importance_repeats:
            fold.importances = permutation_scores(
                model,
                X[test],
                y[test],
                n_repeats=importance_repeats,
            )
        folds.append(fold)
    return CrossValidation(classes=[str(c) for c in classes], folds=folds)
