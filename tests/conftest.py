import os
import tempfile

import pytest

# Les tests n'écrivent jamais dans models/ : à définir avant d'importer l'application.
os.environ["BUG_PREDICTOR_MODEL_DIR"] = tempfile.mkdtemp(prefix="bug_predictor_tests_")

from fastapi.testclient import TestClient  # noqa: E402

from app.api import app  # noqa: E402


@pytest.fixture
def sample_clean_code():
    return "def add(a: int, b: int) -> int:\n    return a + b\n"


@pytest.fixture
def sample_complex_code():
    return (
        "def process(data):\n"
        "    result = []\n"
        "    for item in data:\n"
        "        if item is not None:\n"
        "            for sub in item:\n"
        "                if sub > 0:\n"
        "                    try:\n"
        "                        result.append(100 / sub)\n"
        "                    except ZeroDivisionError:\n"
        "                        result.append(0)\n"
        "    return result\n"
    )


@pytest.fixture
def sample_py_file(tmp_path, sample_complex_code):
    file_path = tmp_path / "example_module.py"
    file_path.write_text(sample_complex_code, encoding="utf-8")
    return file_path


@pytest.fixture
def api_client():
    return TestClient(app)
