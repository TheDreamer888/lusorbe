"""A aplicação completa arranca e as rotas de DNS estão fechadas."""
import os

os.environ["ENV"] = "development"
os.environ.setdefault("SESSION_JWT_SECRET", "x" * 40)
os.environ["PUBLIC_FRONTEND_URL"] = "http://localhost:5173"

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

os.environ.setdefault("SESSION_ENC_KEY", Fernet.generate_key().decode())

from src.app.auth.recovery import check_code, hash_code
from src.app.auth.store import store
from src.app.auth.tokens import SESSION_COOKIE_NAME, issue_session_token
from src.app.config import settings
from src.app.main import app
from src.app.routers import dns

RECORD = {"type": "A", "name": "a.example.com", "content": "192.0.2.1"}
RECORD_ID = "0" * 32
CALLS = [
    ("GET", "/api/dns/records", None),
    ("POST", "/api/dns/records", RECORD),
    ("PATCH", f"/api/dns/records/{RECORD_ID}", {"ttl": 60}),
    ("DELETE", f"/api/dns/records/{RECORD_ID}", None),
]


@pytest.fixture
def client(monkeypatch):
    store.users.clear()
    store.email_index.clear()
    store.oauth_index.clear()
    monkeypatch.delenv("DNS_ADMIN_EMAILS", raising=False)
    monkeypatch.setattr(settings, "cloudflare_api_token", "token-de-teste")
    monkeypatch.setattr(settings, "cloudflare_zone_id", "zona-de-teste")
    sent = []

    def handler(request):
        sent.append((request.method, request.url.path))
        return httpx.Response(200, json={"success": True, "result": {}})

    monkeypatch.setattr(
        dns, "_client", lambda token: httpx.AsyncClient(base_url="https://cf.test", transport=httpx.MockTransport(handler))
    )
    c = TestClient(app)
    c.sent = sent
    return c


def _login(client, email, verified=True):
    user = store.get_or_create_oauth_user("google", "s-" + email, email, "A", email_verified=verified)
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(user.id, ["google"]))


def test_app_starts(client):
    assert client.get("/health").json() == {"status": "healthy"}
    assert client.get("/api/auth/session").status_code == 200


@pytest.mark.parametrize("method,path,body", CALLS)
def test_dns_closed_without_session(client, method, path, body):
    assert client.request(method, path, json=body).status_code == 401
    assert client.sent == []


@pytest.mark.parametrize("method,path,body", CALLS)
def test_dns_closed_to_ordinary_accounts(client, monkeypatch, method, path, body):
    _login(client, "outra@example.com")
    assert client.request(method, path, json=body).status_code == 403  # lista vazia
    monkeypatch.setenv("DNS_ADMIN_EMAILS", "dona@example.com")
    assert client.request(method, path, json=body).status_code == 403
    assert client.sent == []


def test_dns_unverified_admin_email_is_refused(client, monkeypatch):
    monkeypatch.setenv("DNS_ADMIN_EMAILS", "dona@example.com")
    _login(client, "dona@example.com", verified=False)
    assert client.get("/api/dns/records").status_code == 403


def test_dns_admin_can_manage(client, monkeypatch):
    monkeypatch.setenv("DNS_ADMIN_EMAILS", "x@example.com, Dona@Example.com")
    _login(client, "dona@example.com")
    assert [client.request(m, p, json=b).status_code for m, p, b in CALLS] == [200, 201, 200, 200]
    evil = client.delete(f"/api/dns/records/{RECORD_ID}", headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    n = len(client.sent)
    assert client.delete("/api/dns/records/%2e%2e").status_code in (404, 405, 422)
    assert client.delete("/api/dns/records/abc").status_code == 422
    assert len(client.sent) == n


def test_backup_code_hash():
    stored = hash_code("abcd-1234")
    assert check_code("abcd-1234", stored) and not check_code("abcd-1235", stored)
    assert not check_code("ã" * 64, stored)  # mais de 72 bytes não rebenta
