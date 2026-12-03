from __future__ import annotations

import threading
from pathlib import Path
from typing import Optional

from core import config
from core.model import ModeleML


class ModelRegistrySingleton:
    """Design Pattern Singleton thread-safe pour charger le modèle une seule fois en mémoire."""

    _instance: Optional["ModelRegistrySingleton"] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> "ModelRegistrySingleton":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._modele = None
                    cls._instance._model_path = str(config.model_path())
        return cls._instance

    def get_model(self, model_path: Optional[str] = None) -> ModeleML:
        target_path = model_path or self._model_path
        if self._modele is None or target_path != self._model_path:
            with self._lock:
                if self._modele is None or target_path != self._model_path:
                    self._model_path = target_path
                    path_obj = Path(target_path)
                    if not path_obj.exists():
                        from core.builder import BugPredictorPipelineBuilder, PipelineDirector

                        director = PipelineDirector(BugPredictorPipelineBuilder())
                        self._modele = director.construct_default_model(
                            str(config.DEFAULT_DATASET), target_path
                        )
                    else:
                        modele = ModeleML()
                        modele.charger_modele(target_path)
                        self._modele = modele
        return self._modele

    def reload_model(self, model_path: Optional[str] = None) -> ModeleML:
        with self._lock:
            self._modele = None
        return self.get_model(model_path)
