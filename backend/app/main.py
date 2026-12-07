"""Aplicação FastAPI do ConciliaFácil."""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .database import Base, SessionLocal, engine
from .routers import auth, cadastros, conciliacoes, importacao, painel
from .seed import popular

logging.basicConfig(level=logging.INFO)
settings = get_settings()

@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        popular(db, demo=os.environ.get("DADOS_DEMO", "1") == "1")
    yield


app = FastAPI(title="ConciliaFácil – API", version="1.0.0", lifespan=ciclo_de_vida,
              description="API de conciliação bancária inteligente. Documentação interativa em /docs.")
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

for r in (auth, cadastros, importacao, conciliacoes, painel):
    app.include_router(r.router)


@app.exception_handler(RequestValidationError)
async def erro_validacao(_: Request, exc: RequestValidationError):
    msgs = []
    for e in exc.errors():
        campo = ".".join(str(x) for x in e.get("loc", [])[1:]) or "dados"
        msgs.append(f"{campo}: {e.get('msg', '').replace('Value error, ', '')}")
    return JSONResponse(status_code=422, content={"detail": "Dados inválidos. " + "; ".join(msgs)})


@app.exception_handler(Exception)
async def erro_geral(_: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        raise exc
    logging.getLogger("conciliafacil").exception("Erro inesperado")
    return JSONResponse(status_code=500, content={"detail": "Erro interno inesperado. Tente novamente ou contate o suporte."})


@app.get("/api/saude")
def saude():
    return {"status": "ok", "app": settings.app_name}
