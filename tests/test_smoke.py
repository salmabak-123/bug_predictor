"""Smoke tests : l'application démarre et ses fonctions critiques répondent."""
import pytest


@pytest.mark.parametrize("url", ["/", "/health", "/metrics", "/static/app.js", "/static/style.css"])
def test_page_responds(api_client, url):
    assert api_client.get(url).status_code == 200


def test_one_prediction_works(api_client, sample_clean_code):
    response = api_client.post("/predict/snippet", json={"contenu": sample_clean_code})
    assert response.status_code == 200


@pytest.mark.parametrize(
    "encodage", ["utf-8", "utf-8-sig", "utf-16"], ids=["utf8", "utf8_bom", "utf16"]
)
def test_upload_accepts_common_text_encodings(api_client, encodage):
    """Un fichier enregistré par un éditeur Windows (BOM, UTF-16) doit être analysé."""
    code = "def add(a, b):\n    return a + b\n"
    reponse = api_client.post("/predict/file", files={"file": ("test.py", code.encode(encodage))})
    assert reponse.status_code == 200
