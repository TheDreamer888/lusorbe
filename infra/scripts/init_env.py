"""Preparar ou renovar os segredos locais. Não imprime os valores."""
import argparse
import os
import re
import stat
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services/api-python/src"))
from key_policy import API_KEYS, DB_KEYS, generate, validate


def publish(path, text, replace=False):
    with NamedTemporaryFile(mode="w", prefix=".env.", dir=path.parent,
                            encoding="utf-8", delete=False) as tmp:
        try:
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            if replace:
                os.replace(tmp.name, path)
            else:
                os.link(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def encode(values):
    return "".join(f"{key}={value}\n" for key, value in values.items())


def read_private(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1):
        raise ValueError("É necessário um ficheiro privado regular com modo 600.")
    values = {}
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", key) or key in values:
            raise ValueError("Entrada inválida ou duplicada no .env. Usa NOME=valor.")
        values[key] = value
    return values, lines


def prepare(root, rotate=False):
    if os.name != "posix":
        raise ValueError("Usa Linux, macOS ou WSL num sistema de ficheiros POSIX.")
    os.umask(0o077)
    db, api = root / ".env", root / "services/api-python/.env"
    if api.parent.resolve() != api.parent or any(p.is_symlink() for p in (db, api)):
        raise ValueError("Ligação simbólica recusada.")
    if not db.exists() and not api.exists() and not rotate:
        db_values = dict(generate(DB_KEYS), ENV="development", DEBUG="false",
                         CORS_ORIGINS="http://localhost:5173")
        api_values = dict(generate(API_KEYS), DNS_ADMIN_EMAILS="",
                          PUBLIC_API_URL="http://localhost:8000",
                          PUBLIC_FRONTEND_URL="http://localhost:5173",
                          WEBAUTHN_RP_ID="localhost", WEBAUTHN_ORIGIN="http://localhost:5173")
        validate({**db_values, **api_values}, DB_KEYS + API_KEYS)
        publish(db, encode(db_values))
        publish(api, encode(api_values))
    if not db.exists() or not api.exists():
        raise ValueError("Falta um dos ficheiros .env. Não foram gerados substitutos.")
    db_values, _ = read_private(db)
    api_values, lines = read_private(api)
    if set(API_KEYS).intersection(db_values) or set(DB_KEYS).intersection(api_values):
        raise ValueError("Separa as credenciais da API e dos serviços de dados.")
    for name in DB_KEYS:
        if os.environ.get(name, db_values.get(name)) != db_values.get(name):
            raise ValueError(f"{name}: remove a sobreposição do ambiente.")
    if api_values.get("DNS_ADMIN_EMAILS") or db_values.get("DNS_ADMIN_EMAILS"):
        raise ValueError("O ambiente local exige DNS_ADMIN_EMAILS vazio.")
    if rotate:
        fresh = generate(API_KEYS)
        api_values.update(fresh)
    validate({**db_values, **api_values}, DB_KEYS + API_KEYS)
    if rotate:
        answer = input("Renovar as quatro chaves da API invalida sessões. Escreve RODAR: ")
        if answer != "RODAR":
            raise ValueError("Rotação cancelada.")
        keep = [line for line in lines if line.partition("=")[0] not in API_KEYS]
        publish(api, "".join(line + "\n" for line in keep) + encode(fresh), replace=True)
        print("Chaves renovadas. Recria o contentor da API antes de utilizar.")
    print("Configuração local validada.")


def main(rotate=False):
    try:
        prepare(ROOT, rotate)
    except (ValueError, OSError, EOFError) as exc:
        # Não apresentar dados provenientes de erros de descodificação.
        if type(exc) is ValueError:
            raise SystemExit(str(exc)) from None
        raise SystemExit("Não foi possível preparar a configuração local.") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rotate-api", action="store_true")
    main(parser.parse_args().rotate_api)
