def test_predict_snippet_endpoint(api_client, sample_complex_code):
    response = api_client.post(
        "/predict/snippet",
        json={"nom_fichier": "complex.py", "contenu": sample_complex_code},
    )
    assert response.status_code == 200
    payload = response.json()
    assert 0.0 <= payload["probabilite_bug"] <= 1.0
    assert "niveau_risque" in payload


def test_predict_file_upload_endpoint(api_client, sample_py_file):
    with open(sample_py_file, "rb") as f:
        response = api_client.post(
            "/predict/file",
            files={"file": ("example_module.py", f, "text/x-python")},
        )
    assert response.status_code == 200
    assert isinstance(response.json(), dict)
