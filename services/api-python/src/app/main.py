from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import os

from src.app.config import settings
from src.app.firewall import FirewallMiddleware
from src.app.routers.dns import router as dns_router
from src.app.auth.routes import router as auth_router
from src.app.admin.routes import router as admin_router
from src.app.waitlist import router as waitlist_router
from src.app.assistant import router as assistant_router
from src.app.billing import router as billing_router
from src.ml.model import RiskModel
from src.pylibrary.logging import get_logger

logger = get_logger(__name__)
settings.require_secret_key()


def _require_production_storage() -> None:
    """Em produção, memória perde contas e auditoria a cada reinício: não arranca."""
    import os

    if os.getenv("ENV", "development").lower() != "production":
        return
    missing = [name for name in ("DATABASE_URL", "AUDIT_HMAC_KEY") if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Em produção é obrigatório definir: {', '.join(missing)}.")


_require_production_storage()
def _operation_id(route) -> str:
    """operationId = <tag>_<função>, ex.: admin_list_users. Estável e legível no SDK."""
    tag = route.tags[0] if route.tags else "default"
    return f"{tag}_{route.name}"


_PRODUCTION = os.getenv("ENV", "development").lower() == "production"

# Em produção não se expõe a documentação interativa nem o esquema: o contrato
# público é o SDK (packages/sdk/openapi.json, gerado por scripts/export_openapi.py).
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="API da Lusorbe: autenticação, lista de espera e administração.",
    generate_unique_id_function=_operation_id,
    docs_url=None if _PRODUCTION else "/docs",
    redoc_url=None if _PRODUCTION else "/redoc",
    openapi_url=None if _PRODUCTION else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # O browser só deixa a app ler Retry-After se for exposto: sem ele o SDK
    # repetiria pedidos que vão falhar (limite diário do assistente, logins).
    expose_headers=["Retry-After"],
)
# Adicionado por último para ser a camada mais externa: sondagens, limites por IP e
# corpos grandes são cortados antes de chegar ao CORS e às rotas.
app.add_middleware(FirewallMiddleware, production=_PRODUCTION)

app.include_router(dns_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(waitlist_router)
app.include_router(assistant_router)
app.include_router(billing_router)

risk_model = RiskModel()


@app.get("/health")
def health():
    """Liveness/readiness probe — não expõe detalhes internos."""
    return {"status": "healthy"}


@app.get("/api/protect/status")
def status():
    return {"status": "ok", "app": settings.app_name}

@app.post("/api/protect/risk-score")
def risk_score(payload: dict):
    score = risk_model.score(payload)
    logger.info(f"Risk score computed: {score}")
    return {"score": score}

