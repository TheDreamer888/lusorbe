"""Dependências de autorização partilhadas pelas rotas fora do módulo de autenticação."""
from __future__ import annotations

from fastapi import HTTPException, Request

from src.app.auth.routes import _require_same_origin, _require_user
from src.app.auth.store import UserRecord
from src.app.config import env


def require_dns_admin(request: Request) -> UserRecord:
    """Só os emails em DNS_ADMIN_EMAILS mexem no DNS. Lista vazia: ninguém entra.

    Ter conta não chega, porque qualquer pessoa pode criar uma. O email do
    utilizador só existe quando o provedor o confirmou (ver store.py).
    """
    if request.method not in {"GET", "HEAD"}:
        _require_same_origin(request)
    user = _require_user(request)
    allowed = {e.strip().lower() for e in (env("DNS_ADMIN_EMAILS") or "").split(",") if e.strip()}
    if not user.email or user.email.lower() not in allowed:
        raise HTTPException(403, "Sem permissão para gerir o DNS.")
    return user
