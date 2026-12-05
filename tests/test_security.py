"""Tests de sécurité : entrées hostiles. Aucune ne doit provoquer d'erreur 500."""
import pytest


@pytest.mark.parametrize(
    "address",
    ["file:///etc", "ext::sh -c id", "--upload-pack=id", "ssh://example.invalid/repo"],
)
def test_unsafe_git_address_is_rejected(api_client, address):
    response = api_client.post("/predict/git", json={"chemin_depot": address})
    assert response.status_code == 400


def test_pasted_code_is_never_executed(api_client, tmp_path):
    marker = tmp_path / "executed.txt"
    code = f"open({str(marker)!r}, 'w').write('x')\n"
    assert api_client.post("/predict/snippet", json={"contenu": code}).status_code == 200
    assert not marker.exists()


@pytest.mark.parametrize("content", [b"", b"\x00\x01\x02", b"a,b\n1,2\n", b'a,"b\n'])
def test_bad_csv_is_rejected(api_client, content):
    response = api_client.post("/train/dataset", files={"file": ("x.csv", content)})
    assert response.status_code == 400


def test_huge_python_file_is_rejected(api_client):
    content = b"x = 1\n" * 300_000
    response = api_client.post("/predict/file", files={"file": ("big.py", content)})
    assert response.status_code == 413


def test_huge_snippet_is_rejected(api_client):
    response = api_client.post("/predict/snippet", json={"contenu": "x = 1\n" * 300_000})
    assert response.status_code == 422


def test_huge_csv_is_rejected(api_client):
    content = b"0" * (11 * 1024 * 1024)
    response = api_client.post("/train/dataset", files={"file": ("big.csv", content)})
    assert response.status_code == 413


# ids courts : Windows limite la variable PYTEST_CURRENT_TEST à 32767 caractères.
@pytest.mark.parametrize(
    "code",
    ["x = " + "(" * 5000, "x = " + "1+" * 50_000 + "1\n"],
    ids=["parentheses", "long_sum"],
)
def test_deeply_nested_code_does_not_crash(api_client, code):
    response = api_client.post("/predict/snippet", json={"contenu": code})
    assert response.status_code in (200, 400)
