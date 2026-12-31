"""Contrato comum ao instalador e à API, sem dependências externas."""
import base64
import re
import secrets

API_KEYS = ("SECRET_KEY", "SESSION_JWT_SECRET", "AUTH_ENUM_SECRET", "SESSION_ENC_KEY")
DB_KEYS = ("POSTGRES_PASSWORD", "REDIS_PASSWORD")


def generate(names):
    return {name: (base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
                   if name == "SESSION_ENC_KEY" else secrets.token_hex(32))
            for name in names}


def validate(values, names=API_KEYS):
    seen = set()
    for name in names:
        value = values.get(name, "")
        if name == "SESSION_ENC_KEY":
            if not re.fullmatch(r"[A-Za-z0-9_-]{43}=", value):
                raise ValueError(f"{name}: formato Fernet inválido.")
            raw = base64.urlsafe_b64decode(value)
            if base64.urlsafe_b64encode(raw).decode() != value:
                raise ValueError(f"{name}: codificação inválida.")
        else:
            if not re.fullmatch(r"[0-9a-fA-F]{64}", value):
                raise ValueError(f"{name}: são necessários 64 caracteres hexadecimais.")
            raw = bytes.fromhex(value)
        if raw in seen or raw == raw[:16] * 2:
            raise ValueError(f"{name}: valor repetido ou reutilizado.")
        seen.add(raw)
