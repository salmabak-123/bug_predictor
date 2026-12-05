def test_reject_non_python_file(api_client, tmp_path):
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("ceci n'est pas du code python", encoding="utf-8")

    with open(txt_file, "rb") as f:
        response = api_client.post(
            "/predict/file",
            files={"file": ("notes.txt", f, "text/plain")},
        )
    assert response.status_code == 400


def test_empty_snippet_handling(api_client):
    response = api_client.post(
        "/predict/snippet",
        json={"nom_fichier": "empty.py", "contenu": "   \n"},
    )
    assert response.status_code in (200, 400, 422)


def test_syntax_error_snippet_non_regression(api_client):
    broken_code = "def broken(:\n    pass"
    response = api_client.post(
        "/predict/snippet",
        json={"nom_fichier": "broken.py", "contenu": broken_code},
    )
    assert response.status_code != 500


def test_invalid_git_path_graceful_failure(api_client):
    response = api_client.post(
        "/predict/git",
        json={"chemin_depot": "chemin_inexistant_12345"},
    )
    assert response.status_code in (400, 404, 422)
