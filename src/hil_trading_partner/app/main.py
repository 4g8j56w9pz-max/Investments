from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from hil_trading_partner.app.auth import configured_token
from hil_trading_partner.app.routes_api import router as api_router
from hil_trading_partner.app.routes_dashboard import router as dashboard_router
from hil_trading_partner.core.paths import ensure_runtime_dirs, project_root
from hil_trading_partner.data.repository import Repository

logger = logging.getLogger(__name__)

APP_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    base = project_root()
    ensure_runtime_dirs(base)
    Repository(base)
    token = configured_token()
    if token is None:
        logger.warning(
            "APP_AUTH_TOKEN is not configured. Non-local requests are blocked; "
            "set APP_AUTH_TOKEN for LAN/iPhone access."
        )
    elif token == "change-me":
        logger.warning(
            "APP_AUTH_TOKEN is using the default example value; change it before LAN use."
        )
    yield


app = FastAPI(title="HIL Trading Partner", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
app.include_router(dashboard_router)
app.include_router(api_router)
