"""FastAPI entry point (M6): routing, CORS, audit logging, startup tasks."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

import jwt
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import SessionLocal, init_db
from app.models import AuditLog
from app.routers import admin, auth, policies, recommendations
from app.security import decode_token
from app.services.ranker import ranker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.require_secure()
    init_db()
    from app.seed import seed_if_empty

    seed_if_empty()
    ranker.load_or_train()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
    description="Explainable AI for insurance-aware healthcare navigation (Group P51).",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ACTIONS = {
    ("POST", "/api/auth/login"): "login",
    ("POST", "/api/auth/register"): "register",
    ("POST", "/api/policies"): "policy.upload",
    ("POST", "/api/recommendations"): "recommend",
}


@app.middleware("http")
async def audit(request: Request, call_next):
    t0 = time.perf_counter()
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api") and path not in ("/api/health", "/api/meta") and not path.startswith("/api/admin/audit"):
        uid = email = None
        auth_h = request.headers.get("authorization", "")
        if auth_h.lower().startswith("bearer "):
            try:
                d = decode_token(auth_h[7:])
                uid, email = int(d["sub"]), d.get("email")
            except jwt.PyJWTError:
                pass
        action = ACTIONS.get((request.method, path), "")
        if not action:
            parts = [p for p in path.split("/")[2:] if p and not p.isdigit()]
            action = ".".join(parts[:3]) + ("" if request.method == "GET" else f".{request.method.lower()}")
        try:
            with SessionLocal() as db:
                db.add(
                    AuditLog(
                        user_id=uid,
                        user_email=email,
                        method=request.method,
                        path=path[:255],
                        status=response.status_code,
                        duration_ms=int((time.perf_counter() - t0) * 1000),
                        ip=request.client.host if request.client else "",
                        action=action[:80],
                    )
                )
                db.commit()
        except Exception:  # audit must never break the request
            logging.getLogger("audit").exception("audit write failed")
    return response


for r in (auth.router, policies.router, recommendations.router, admin.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"status": "ok", "ranker": ranker.kind, "llm": settings.use_llm}


def spa_file(dist: Path, full_path: str) -> Path:
    """File to serve for a frontend URL: a file inside `dist`, else index.html.

    The path is resolved before the check so that `..` segments (including
    URL-encoded `%2F..%2F`) cannot reach files outside the build directory."""
    root = dist.resolve()
    if full_path:
        f = (root / full_path).resolve()
        if f.is_relative_to(root) and f.is_file():
            return f
    return root / "index.html"


# Serve the built React app when present (single-container deployment)
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        return FileResponse(spa_file(DIST, full_path))
