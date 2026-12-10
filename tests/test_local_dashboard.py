import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app


@pytest.mark.parametrize(("enabled", "env", "peer", "host", "headers", "expected"), [
    (True, "development", "127.0.0.1", "127.0.0.1:8000", {}, 200),
    (False, "development", "127.0.0.1", "127.0.0.1:8000", {}, 401),
    (True, "production", "127.0.0.1", "127.0.0.1:8000", {}, 401),
    (True, "development", "192.0.2.1", "127.0.0.1:8000", {}, 401),
    (True, "development", "127.0.0.1", "example.test", {}, 401),
    (True, "development", "127.0.0.1", "127.0.0.1:8000", {"Origin": "https://example.test"}, 401),
    (True, "development", "127.0.0.1", "127.0.0.1:8000", {"X-Forwarded-For": "192.0.2.1"}, 401),
])
def test_local_dashboard_is_confined_to_the_development_host(enabled, env, peer, host, headers, expected):
    app = create_app(settings=Settings(app_env=env, local_dashboard=enabled))
    with TestClient(app, client=(peer, 12345)) as client:
        response = client.get("/api/session", headers={"Host": host, **headers})
        assert response.status_code == expected
        if expected == 200:
            assert response.json()["role"] == "analyst"
