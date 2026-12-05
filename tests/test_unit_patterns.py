from core.singleton import ModelRegistrySingleton
from core.strategies import (
    GradientBoostingStrategy,
    LogisticRegressionStrategy,
    RandomForestStrategy,
)


def test_singleton_returns_same_instance_and_model():
    first, second = ModelRegistrySingleton(), ModelRegistrySingleton()
    assert first is second
    assert first.get_model() is second.get_model()


def test_strategies_expose_distinct_names_and_estimators():
    strategies = [RandomForestStrategy(), LogisticRegressionStrategy(), GradientBoostingStrategy()]
    assert len({s.nom for s in strategies}) == 3
    for strategy in strategies:
        assert "classifier" in strategy.build_estimator().named_steps
