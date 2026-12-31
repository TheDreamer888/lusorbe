"""Cria ficheiros locais para uma instalação nova. Nunca substitui ficheiros existentes."""
import os
import secrets
from base64 import urlsafe_b64encode
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[2]


def create_private(path, values):
    # Publica apenas depois de escrever tudo. link falha se o destino já existir.
    with NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8") as tmp:
        for name, value in values.items():
            tmp.write(f"{name}={value}\n")
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)


def main():
    if os.name != "posix":
        raise SystemExit("Usa Linux, macOS ou WSL num sistema de ficheiros POSIX.")
    os.umask(0o077)
    api = ROOT / "services/api-python/.env"
    root = ROOT / ".env"
    if api.parent.resolve() != api.parent:
        raise SystemExit("Diretório da API com ligação simbólica. Operação cancelada.")
    if any(p.is_symlink() for p in (root, api)):
        raise SystemExit("Ligação simbólica em .env. Operação cancelada.")
    if root.exists() or api.exists():
        if not all(p.is_file() and p.stat().st_uid == os.getuid()
                   and not p.stat().st_mode & 0o077 for p in (root, api)):
            raise SystemExit("Configuração parcial ou permissões inseguras. Revê os dois .env e usa modo 600.")
        print("Configuração existente preservada. Verifica as variáveis antes de iniciar.")
        return
    create_private(root, {
        "POSTGRES_PASSWORD": secrets.token_hex(32),
        "REDIS_PASSWORD": secrets.token_hex(32),
        "ENV": "development",
        "DEBUG": "false",
        "CORS_ORIGINS": "http://localhost:5173",
    })
    create_private(api, {
        "SECRET_KEY": secrets.token_hex(32),
        "SESSION_ENC_KEY": urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii"),
        "SESSION_JWT_SECRET": secrets.token_hex(32),
        "AUTH_ENUM_SECRET": secrets.token_hex(32),
        "DNS_ADMIN_EMAILS": "",
        "PUBLIC_API_URL": "http://localhost:8000",
        "PUBLIC_FRONTEND_URL": "http://localhost:5173",
        "WEBAUTHN_RP_ID": "localhost",
        "WEBAUTHN_ORIGIN": "http://localhost:5173",
    })
    print("Configuração local criada. A administração DNS está bloqueada.")


if __name__ == "__main__":
    main()
