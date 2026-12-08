"""Smoke tests of the commands on the demo data"""

import shutil
from pathlib import Path

import pytest

from point_eo.cli import build_parser as get_parser
from point_eo.scripts import (
    analysis,
    feature_selection,
    postprocess_prediction,
    predict,
    sample_raster,
    set_band_description,
    tpot_train,
)

pytestmark = pytest.mark.slow

ROOT = Path(__file__).parent.parent
DEMO_RASTER = str(ROOT / "data/s2_2018_lataseno.tif")
TABLE = str(ROOT / "tests/data/analysis/s2_2018_lataseno__points_clc__corine.csv")
MODELS = ROOT / "tests/data/models"
RF_MODEL = str(
    MODELS / "demo_rf__s2_2018_lataseno__points_clc__corine__2024-12-09T17-04-59_model.pkl"
)
TPOT_MODEL = str(
    MODELS / "tpot_demo__s2_2018_lataseno__points_clc__corine__2024-12-12T10-17-34_model.pkl"
)
TPOT_PIPELINE = str(MODELS / "tpot_demo_acc0.6685_241209T171008.py")


@pytest.fixture(autouse=True)
def run_in_tmp_path(tmp_path, monkeypatch):
    """Outputs (relative paths) and temporary files end up in tmp_path"""
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def demo_prediction(tmp_path):
    """Copy of the tracked probability raster: set_band_description modifies it"""
    return str(shutil.copy(ROOT / "tests/data/predictions/demo.tif", tmp_path))


@pytest.fixture
def demo_label_map(tmp_path):
    path = tmp_path / "label_map.txt"
    path.write_text("".join(f"{c}\n" for c in [23, 24, 25, 28, 32, 33, 34, 35, 43, 47, 48]))
    return str(path)

def test_sample_raster():
    test_args = ["sample_raster",
                 "--input", str(ROOT / "data/points_clc.geojson"),
                 "--input_raster", DEMO_RASTER,
                 "--target", "corine",
                 "--out_folder", "test_project/samples"]
    parser = get_parser()
    args = parser.parse_args(test_args)
    sample_raster.main(args)

def test_analysis():
    test_args = ["analysis",
                 "--input", TABLE,
                 "--out_prefix", "demo_rf",
                 "--out_folder", "test_project/analysis",
                 "--separator", ",",
                 "--decimal", ".",
                 "--remove_classes_smaller_than", "6"]
    parser = get_parser()
    args = parser.parse_args(test_args)
    analysis.main(args)

def test_analysis_save_permutation_importance():
    test_args = ["analysis",
                 "--input", TABLE,
                 "--out_prefix", "demo_rf",
                 "--save_permutation_importance",
                 "--out_folder", "test_project/analysis",
                 "--separator", ",",
                 "--decimal", ".",
                 "--remove_classes_smaller_than", "6"]
    parser = get_parser()
    args = parser.parse_args(test_args)
    analysis.main(args)

def test_feature_selection():
    test_args = ["feature_selection",
                 "--input", TABLE,
                 "--out_prefix", "demo_rf",
                 "--out_folder", "test_project/feature_selection",
                 "--separator", ",",
                 "--decimal", ".",
                 "--remove_classes_smaller_than", "6",
                "--sequential_feature_selector",
                "--n_features", "5",
                "--direction", "forward",
                "--logistic_regression_coefficients"]
    parser = get_parser()
    args = parser.parse_args(test_args)
    feature_selection.main(args)

def test_tpot_train():
    test_args = ["tpot_train",
                 "--input", TABLE,
                 "--out_prefix", "tpot_demo",
                 "--out_folder", "test_project/test_tpot",
                 "--generations", "2",
                 "--population_size", "10",
                 "--scoring", "f1_weighted"
    ]
    parser = get_parser()
    args = parser.parse_args(test_args)
    tpot_train.main(args)

def test_tpot_analysis():
    test_args = ["analysis",
                 "--input", TABLE,
                 "--out_prefix", "tpot_demo",
                 "--out_folder", "test_project/test_tpot",
                 "--tpot_model", TPOT_PIPELINE,
                 "--separator", ",",
                 "--decimal", ".",
                 "--remove_classes_smaller_than", "6"]
    parser = get_parser()
    args = parser.parse_args(test_args)
    analysis.main(args)

def test_predict_rf():
    test_args = ["predict",
                 "--model", RF_MODEL,
                 "--input_raster", DEMO_RASTER,
                 "--cell_size", "3000",
                 "--cell_buffer", "2",
                 "--out_folder", "test_project/predictions"
    ]
    parser = get_parser()
    args = parser.parse_args(test_args)
    predict.main(args)

def test_predict_tpot_normal():
    test_args = ["predict",
                "--model", TPOT_MODEL,
                "--input_raster", DEMO_RASTER,
                "--cell_size", "3000",
                "--cell_buffer", "2",
                "--out_folder", "test_project/predictions_tpot"
    ]
    parser = get_parser()
    args = parser.parse_args(test_args)
    predict.main(args)

def test_predict_tpot_try_overwrite():
    dir = Path("test_project/predictions_overwrite/s2_2018_lataseno_patches")
    dir.mkdir(parents=True, exist_ok=True)
    Path(dir, "demo.tif").touch()
    with pytest.raises(SystemExit) as e:
        test_args = ["predict",
                    "--model", TPOT_MODEL,
                    "--input_raster", DEMO_RASTER,
                    "--cell_size", "3000",
                    "--cell_buffer", "2",
                    "--out_folder", "test_project/predictions_overwrite"
        ]
        parser = get_parser()
        args = parser.parse_args(test_args)
        predict.main(args)
    assert e.type == SystemExit
    assert e.value.code == 1

def test_set_band_description(demo_prediction, demo_label_map):
    test_args = ["set_band_description",
                 "--input_raster", demo_prediction,
                 "--label_map", demo_label_map
    ]
    parser = get_parser()
    args = parser.parse_args(test_args)
    set_band_description.main(args)

def test_postprocess_prediction(demo_prediction, demo_label_map):
    test_args = ["postprocess_prediction",
                 "--input_raster", demo_prediction,
                 "--out_folder", "test_project/predictions",
                 "--label_map", demo_label_map
    ]
    parser = get_parser()
    args = parser.parse_args(test_args)
    postprocess_prediction.main(args)
