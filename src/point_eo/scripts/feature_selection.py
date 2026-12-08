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
    parser.add_argument(
        "--logistic_regression_coefficients",
        action="store_true",
        help="Fits a logistic regression model to the data and saves the "
        "coefficients for evaluating feature correlation on classification odds",
    )


def main(args):
    uid = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    out_folder = Path(args.out_folder)
    out_folder.mkdir(parents=True, exist_ok=True)
    out_stem = f"{args.out_prefix}__{Path(args.input).stem}__{uid}"
    with log_handlers(log_file=out_folder / f"{out_stem}.log"):
        run(args, out_folder / out_stem, uid)


def run(args, out_stem: Path, uid: str):
    """out_stem: start of the paths of the outputs"""
    import pandas as pd
    import seaborn as sns
    from matplotlib.figure import Figure
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.feature_selection import SequentialFeatureSelector
    from sklearn.linear_model import LogisticRegressionCV
    from sklearn.model_selection import cross_val_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from point_eo.importance import permutation_scores

    table, _ = load_table(args)
    feature_names = table.features.columns

    # Convert to numpy arrays for processing
    X = table.features.to_numpy()
    y = table.target.astype("category")

    model = RandomForestClassifier(random_state=args.random_seed)
    logger.info("Fitting baseline Random Forest classifier with 5 cross validation folds")
    scores = cross_val_score(model, X, y, cv=5, scoring="f1_weighted")
    logger.info("%0.2f f1_weighted with a standard deviation of %0.2f" % (scores.mean(), scores.std()))

    model.fit(X,y)

    # On the training data: biased, to be moved to held-out folds (plan 05)
    importances = permutation_scores(model, X, y, random_state=args.random_seed)
    pi_results = pd.DataFrame({"feature": feature_names, "importance": importances.mean(axis=1)})
    pi_results = pi_results.sort_values("importance", ascending=False)
    logger.info("REFERENCE PERMUTATION IMPORTANCE")
    logger.info("Mean over 10 repetitions")
    logger.info(pi_results.to_string(index=False))


    if args.sequential_feature_selector:
        logger.info("\n\n### SEQUENTIAL FEATURE SELECTION ###")
        n_features = args.n_features_to_select or "auto"
        direction = args.direction
        logger.info("SequentialFeatureSelector with %s features. Direction: '%s'", n_features, direction)
        logger.info("Fitting selector...")
        sfs = SequentialFeatureSelector(model, direction=direction, n_features_to_select=n_features)
        sfs.fit(X, y)
        selected_features = feature_names[sfs.get_support()]
        logger.info("Selected features:")
        for i, feature in enumerate(selected_features):
            logger.info(f"{i+1}\t{feature}")


    if args.logistic_regression_coefficients:
        logger.info("\n\n### LOGISTIC REGRESSION (MAXENT) ###")
        logger.info("!!! This is an experimental feature !!!")
        # Features are standardised one by one, so coefficients are comparable
        model = make_pipeline(
            StandardScaler(),
            LogisticRegressionCV(solver="liblinear", random_state=args.random_seed),
        )
        logger.info("Fitting Logistic Regression (MaxEnt) classifier with 5 cross validation folds")
        logger.info("The classifier is an one-vs-rest classifier")
        scores = cross_val_score(model, X, y, cv=5, scoring="f1_weighted")
        logger.info("%0.2f f1_weighted with a standard deviation of %0.2f" % (scores.mean(), scores.std()))

        model.fit(X, y)

        B = model[-1].coef_
        classes = model[-1].classes_
        if len(classes) == 2:
            # A single row of coefficients, for the odds of the second class
            classes = classes[1:]
        figsize = (max(5, len(classes) * 1.2), max(4, len(feature_names) * 0.4))
        fig = Figure(figsize=figsize)
        ax = fig.subplots()
        sns.heatmap(B.T,
                    ax=ax,
                    xticklabels=classes,
                    yticklabels=feature_names,
                    annot=True,
                    cmap=sns.color_palette("vlag", as_cmap=True))
        ax.set_title(f"Name: {args.out_prefix}\nDataset: {args.input} \nTimestamp: {uid}\nModel mean f1: {scores.mean():.2f}")
        outname = f"{out_stem}_logreg_coefficients"
        df_logreg = pd.DataFrame(data=B.T, columns=classes, index=feature_names)
        df_logreg.index.name = "feature"
        df_logreg.to_csv(f"{outname}.csv")
        fig.tight_layout()
        fig.savefig(f"{outname}.png")
        logger.info("Saved coefficients to %s.png and %s.csv", outname, outname)
