"""Classification metrics. Everything returned here can be written as JSON"""

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    precision_score,
)


def scores(y_true, y_pred) -> dict[str, float]:
    """Scores over the classes that occur in y_true or y_pred"""
    kwargs = dict(zero_division=0)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision_weighted": float(
            precision_score(y_true, y_pred, average="weighted", **kwargs)
        ),
        "f1_weighted": float(f1_score(y_true, y_pred, average="weighted", **kwargs)),
        "f1_macro": float(f1_score(y_true, y_pred, average="macro", **kwargs)),
    }


def class_scores(y_true, y_pred, classes: list[str]) -> dict[str, dict]:
    """Precision, recall, F1 and support of every class"""
    values = precision_recall_fscore_support(
        y_true, y_pred, labels=classes, zero_division=0
    )
    return {
        name: {
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
            "support": int(support),
        }
        for name, precision, recall, f1, support in zip(classes, *values, strict=True)
    }


def evaluate(cv) -> dict:
    """Metrics of a CrossValidation.

    "overall" pools the predictions of all folds, "fold_mean" and "fold_std"
    summarise the scores of the single folds. The confusion matrix has counts,
    with true classes in rows and predicted classes in columns, both in the
    order of "classes".
    """
    folds = [scores(fold.y_true, fold.y_pred) for fold in cv.folds]
    return {
        "classes": cv.classes,
        "overall": scores(cv.y_true, cv.y_pred),
        "fold_mean": {k: float(np.mean([f[k] for f in folds])) for k in folds[0]},
        "fold_std": {k: float(np.std([f[k] for f in folds])) for k in folds[0]},
        "folds": folds,
        "per_class": class_scores(cv.y_true, cv.y_pred, cv.classes),
        "confusion_matrix": confusion_matrix(
            cv.y_true, cv.y_pred, labels=cv.classes
        ).tolist(),
    }


def report(y_true, y_pred) -> str:
    """The classification report of scikit-learn, as text"""
    return classification_report(y_true, y_pred, zero_division=0)
