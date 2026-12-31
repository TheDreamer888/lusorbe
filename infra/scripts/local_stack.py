"""Arranque local explícito, partilhado pelo VS Code e pelo teste de integração."""
import json
import os
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler

from init_env import ROOT, main as init_env


def compose(*args):
    subprocess.run(["docker", "compose", "-f", "docker-compose.yml",
                    "-f", "docker-compose.local.yml", *args], cwd=ROOT, check=True)


def check():
    client = build_opener(ProxyHandler({}))
    for _ in range(20):
        try:
            with client.open("http://127.0.0.1:8000/health", timeout=3) as response:
                if json.load(response).get("status") != "healthy":
                    raise ValueError()
            with client.open("http://127.0.0.1:5173/", timeout=3) as response:
                if response.status == 200 and response.read(128):
                    print("API saudável. Frontend em http://127.0.0.1:5173/")
                    return
        except (OSError, ValueError):
            pass
        time.sleep(2)
    raise SystemExit("O frontend ou a API não respondeu. Verifica docker compose ps.")


if __name__ == "__main__":
    if sys.argv[1:] == ["stop"]:
        compose("down")
    elif sys.argv[1:] == ["start"]:
        if os.name != "posix":
            raise SystemExit("No Windows, abre este projeto no VS Code com WSL.")
        compose("version")
        init_env()
        compose("config", "--quiet")
        compose("up", "--build", "--wait", "--wait-timeout", "180")
        compose("exec", "-T", "api-python", "python", "-c",
                "import os,sys; sys.exit(int(bool(os.getenv('DNS_ADMIN_EMAILS'))))")
        check()
    else:
        raise SystemExit("Usa start ou stop.")
