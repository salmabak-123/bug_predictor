"""Test de charge léger : requêtes simultanées sur l'API (en mémoire, sans réseau)."""
from concurrent.futures import ThreadPoolExecutor


def test_100_requests_from_10_parallel_users(api_client):
    def call(i):
        code = f"def f{i}(a):\n    return a + {i}\n"
        return api_client.post("/predict/snippet", json={"contenu": code}).status_code

    with ThreadPoolExecutor(max_workers=10) as pool:
        statuses = list(pool.map(call, range(100)))

    assert statuses == [200] * 100
