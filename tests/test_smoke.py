"""Smoke tests : l'application démarre et ses fonctions critiques répondent."""
import pytest


@pytest.mark.parametrize("url", ["/", "/health", "/metrics", "/static/app.js", "/static/style.css"])
def test_page_responds(api_client, url):
    assert api_client.get(url).status_code == 200


def test_one_prediction_works(api_client, sample_clean_code):
    response = api_client.post("/predict/snippet", json={"contenu": sample_clean_code})
    assert response.status_code == 200
