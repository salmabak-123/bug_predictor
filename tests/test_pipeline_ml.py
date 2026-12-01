from core.builder import BugPredictorPipelineBuilder, PipelineDirector
from core.entities import Dataset
from core.strategies import LogisticRegressionStrategy, RandomForestStrategy
from utils.sample_generator import generate_synthetic_defect_dataset


def test_dataset_cleaning_and_split(tmp_path):
    csv_file = generate_synthetic_defect_dataset(str(tmp_path / "sample.csv"), n_samples=200)
    ds = Dataset(csv_file)
    ds.importer()
    cleaned = ds.nettoyer()

    assert len(cleaned) == 200
    X_train, X_test, y_train, y_test = ds.diviser(test_size=0.25)
    assert len(X_train) == 150
    assert len(X_test) == 50


def test_builder_and_strategy_switching(tmp_path):
    csv_file = generate_synthetic_defect_dataset(str(tmp_path / "sample.csv"), n_samples=240)
    model_rf_path = str(tmp_path / "rf.joblib")
    model_lr_path = str(tmp_path / "lr.joblib")

    director = PipelineDirector(BugPredictorPipelineBuilder())
    rf_model = director.construct_default_model(csv_file, model_rf_path, RandomForestStrategy())
    lr_model = director.construct_default_model(csv_file, model_lr_path, LogisticRegressionStrategy())

    assert rf_model.algorithme == "RandomForest"
    assert lr_model.algorithme == "LogisticRegression"
    assert 0.0 <= rf_model.metriques_evaluation["f1_score"] <= 1.0
