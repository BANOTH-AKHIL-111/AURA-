from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from backend.app.core.auth import AccessDenied, Actor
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


def test_production_auth_allows_invited_analyst_session():
    actor = Actor(UUID("2388f396-f328-4990-980d-7c440aa37ea0"), "analyst", "Service Desk")
    auth = Mock()
    auth.login.return_value = {"access_token": "test-token", "expires_in": 3600}
    auth.identify.return_value = actor
    app = create_app(settings=Settings(app_env="production"), auth=auth)
    credentials = {"email": "analyst@example.test", "password": " test password "}
    with TestClient(app) as client:
        assert client.get("/api/session").status_code == 401
        login = client.post("/api/auth/login", json=credentials)
        assert login.status_code == 200
        assert login.headers["Cache-Control"] == "no-store"
        auth.login.assert_called_once_with(credentials["email"], credentials["password"])
        session = client.get("/api/session", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
        assert session.json()["role"] == "analyst"
        auth.identify.assert_called_once_with("test-token")

        auth.login.side_effect = AccessDenied
        assert client.post("/api/auth/login", json=credentials).status_code == 403
