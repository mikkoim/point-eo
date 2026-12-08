"""
Compares feature importances of a training table
"""

import logging
from datetime import datetime
from pathlib import Path

from point_eo.scripts.common import (
    add_table_args,
    load_table,
    log_handlers,
    positive_int,
)

ALIASES = {"--n_features": "--n_features_to_select"}

logger = logging.getLogger(__name__)


def add_args(subparser):
    parser = subparser.add_parser(
        "feature_selection",
        help="Compare the importance of the features of a training table",
        description="Runs different algorithms for comparing feature importances "
        "on a training table.",
    )
    parser.set_defaults(func=main)
    add_table_args(parser)
    parser.add_argument(
        "--sequential_feature_selector",
        action="store_true",
        help="Runs the SequentialFeatureSelector from sklearn. "
        "Set --direction and --n_features_to_select",
    )
    parser.add_argument(
        "--n_features_to_select",
        type=positive_int,
        help="parameter n_features_to_select for SequentialFeatureSelector",
    )
    parser.add_argument(
        "--direction",
        choices=["forward", "backward"],
        default="forward",
        help="parameter direction for SequentialFeatureSelector",
    )


def main(args):
    uid = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    out_folder = Path(args.out_folder)
    out_folder.mkdir(parents=True, exist_ok=True)
    log_file = out_folder / f"{args.out_prefix}__{Path(args.input).stem}__{uid}.log"
    with log_handlers(log_file=log_file):
        run(args)
        logger.info("\nSaved the results to %s", log_file)


def run(args):
    import pandas as pd
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.feature_selection import SequentialFeatureSelector
    from sklearn.model_selection import cross_val_score

    from point_eo.importance import permutation_scores

    table, _ = load_table(args)
    feature_names = table.features.columns
    X = table.features.to_numpy()
    y = table.target.to_numpy()

    model = RandomForestClassifier(random_state=args.random_seed)
    logger.info("Fitting baseline Random Forest classifier with 5 cross validation folds")
    scores = cross_val_score(model, X, y, cv=5, scoring="f1_weighted")
    logger.info(
        "%.2f f1_weighted with a standard deviation of %.2f",
        scores.mean(),
        scores.std(),
    )

    model.fit(X, y)

    # On the training data: biased, to be moved to held-out folds (plan 05)
    importances = permutation_scores(model, X, y, random_state=args.random_seed)
    results = pd.DataFrame(
        {"feature": feature_names, "importance": importances.mean(axis=1)}
    ).sort_values("importance", ascending=False)
    logger.info("REFERENCE PERMUTATION IMPORTANCE")
    logger.info("Mean over 10 repetitions")
    logger.info(results.to_string(index=False))

    if args.sequential_feature_selector:
        logger.info("\n\n### SEQUENTIAL FEATURE SELECTION ###")
        n_features = args.n_features_to_select or "auto"
        logger.info(
            "SequentialFeatureSelector with %s features. Direction: '%s'",
            n_features,
            args.direction,
        )
        logger.info("Fitting selector...")
        selector = SequentialFeatureSelector(
            model, direction=args.direction, n_features_to_select=n_features
        )
        selector.fit(X, y)
        logger.info("Selected features:")
        for i, feature in enumerate(feature_names[selector.get_support()], start=1):
            logger.info("%d\t%s", i, feature)
