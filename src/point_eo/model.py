"""The model bundle: a classifier with what is needed to use it correctly"""

import hashlib
import logging
import pickle
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import sklearn

logger = logging.getLogger(__name__)

# Bump when a bundle written by an older version cannot be used any more
FORMAT = 1

# Versions that matter when a pickle is loaded
CHECKED_VERSIONS = ("scikit-learn", "numpy")


def current_versions() -> dict[str, str]:
    from point_eo import __version__

    return {
        "point-eo": __version__,
        "scikit-learn": sklearn.__version__,
        "numpy": np.__version__,
    }


def default_feature_names(n: int) -> list[str]:
    """The names `sample_raster` gives the bands without a band name file"""
    return [f"band{i}" for i in range(n)]


@dataclass
class ModelBundle:
    """A fitted classifier and what `predict` needs to check its input.

    Attributes:
        estimator: fitted classifier with `predict_proba`
        classes: class labels, in the order of the probabilities
        feature_names: the features in the order of the raster bands, None if
            unknown (a model that was not trained by `analysis`)
        class_table: `{name: (code, colour or None, label or None)}` for the class
            raster, None to number the classes from 1
        versions: of point-eo, scikit-learn and numpy when the model was made
        metadata: free information about the training: table, options, scores
    """

    estimator: Any  # fitted classifier with predict_proba
    classes: list[str]
    feature_names: list[str] | None = None
    class_table: dict[str, tuple] | None = None
    versions: dict[str, str] = field(default_factory=current_versions)
    metadata: dict = field(default_factory=dict)
    format: int = FORMAT

    def __post_init__(self):
        if not hasattr(self.estimator, "predict_proba"):
            raise ValueError(
                f"The model {type(self.estimator).__name__} has no predict_proba"
            )
        self.classes = [str(c) for c in self.classes]
        if len(set(self.classes)) != len(self.classes):
            raise ValueError(f"Class names are not unique: {self.classes}")
        estimator_classes = getattr(self.estimator, "classes_", None)
        if (
            estimator_classes is not None
            and [str(c) for c in estimator_classes] != self.classes
        ):
            raise ValueError(
                f"The classes {self.classes} differ from those of the estimator, "
                f"{[str(c) for c in estimator_classes]}"
            )
        n_features = getattr(self.estimator, "n_features_in_", None)
        if self.feature_names is not None:
            self.feature_names = [str(n) for n in self.feature_names]
            if n_features is not None and n_features != len(self.feature_names):
                raise ValueError(
                    f"The model has {n_features} features, but "
                    f"{len(self.feature_names)} feature names were given"
                )
        if self.class_table is not None:
            missing = [c for c in self.classes if c not in self.class_table]
            if missing:
                raise ValueError(f"Classes missing from the class table: {missing}")

    @classmethod
    def from_estimator(cls, estimator, **kwargs) -> "ModelBundle":
        """Wraps a fitted classifier, taking the classes from `classes_`"""
        if not hasattr(estimator, "classes_"):
            raise ValueError("The classifier is not fitted: it has no classes_")
        return cls(
            estimator=estimator,
            classes=[str(c) for c in estimator.classes_],
            **kwargs,
        )

    @property
    def n_features(self) -> int | None:
        if self.feature_names is not None:
            return len(self.feature_names)
        return getattr(self.estimator, "n_features_in_", None)

    def check_bands(self, n_bands: int, descriptions=None) -> None:
        """Raises if the raster has the wrong number of bands, and warns if the
        band descriptions differ from the feature names.

        `descriptions` are the band descriptions of the raster, None for bands
        without one. Nothing is compared for default names (band0, band1, ...)
        or when no band is described.
        """
        if self.n_features is not None and self.n_features != n_bands:
            raise ValueError(
                f"The model expects {self.n_features} bands, but the raster has "
                f"{n_bands}"
            )
        names = self.feature_names
        if (
            names is None
            or descriptions is None
            or all(d is None for d in descriptions)
            or names == default_feature_names(len(names))
        ):
            return
        different = [
            f"band {i}: {d!r} in the raster, {n!r} in the model"
            for i, (d, n) in enumerate(zip(descriptions, names, strict=True), start=1)
            if d != n
        ]
        if different:
            logger.warning(
                "The band descriptions of the raster differ from the features "
                "of the model, check the band order:\n  %s",
                "\n  ".join(different[:5]) + ("\n  ..." if len(different) > 5 else ""),
            )

    def check_versions(self) -> None:
        """Warns if the libraries differ from those that made the model"""
        now = current_versions()
        for name in CHECKED_VERSIONS:
            before = self.versions.get(name)
            if before is not None and before != now[name]:
                logger.warning(
                    "The model was made with %s %s, but %s is installed. "
                    "Predictions may differ or fail",
                    name,
                    before,
                    now[name],
                )

    def save(self, path: str | Path) -> Path:
        """Pickles the bundle. A pickle runs code when loaded, so only load
        models you trust."""
        path = Path(path)
        path.write_bytes(pickle.dumps(self))
        return path


def as_bundle(model) -> ModelBundle:
    """The bundle itself, or a bare fitted classifier wrapped into one"""
    if isinstance(model, ModelBundle):
        return model
    return ModelBundle.from_estimator(model)


def load_model(model) -> tuple[ModelBundle, str]:
    """The bundle and a hash that identifies it.

    `model` is a path to a pickle, a bundle or a fitted classifier. A pickle
    of a bare classifier is wrapped.
    """
    if isinstance(model, (str, Path)):
        path = Path(model)
        content = path.read_bytes()
        try:
            loaded = pickle.loads(content)
        except Exception as error:
            raise ValueError(
                f"Cannot load {path}: {error!r}. A model made with another "
                f"version of point-eo or scikit-learn may need to be trained again"
            ) from error
        bundle = as_bundle(loaded)
        if bundle.format > FORMAT:
            raise ValueError(
                f"{path} is in format {bundle.format}, this point-eo reads up to "
                f"{FORMAT}. Upgrade point-eo"
            )
        bundle.check_versions()
        return bundle, hashlib.sha256(content).hexdigest()
    bundle = as_bundle(model)
    return bundle, hashlib.sha256(pickle.dumps(bundle)).hexdigest()


def model_name(path: str | Path) -> str:
    """Names a model file in output names. model.pkl is named after its folder"""
    path = Path(path).resolve()
    if path.stem == "model" and path.parent.name:
        return path.parent.name
    return path.stem
