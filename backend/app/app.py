from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.database import connect_db, close_db
from app.exceptions.base import AppError
from app.routers import catalog, datasets, models, tasks, uploads

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(tasks.router)
app.include_router(tasks.internal_router)
app.include_router(datasets.router)
app.include_router(models.router)
app.include_router(models.internal_router)
app.include_router(uploads.router)
app.include_router(catalog.router)

if settings.ENABLE_DEV_ENDPOINTS:
    from app.routers import dev
    app.include_router(dev.router)


@app.on_event("startup")
async def startup():
    await connect_db()


@app.on_event("shutdown")
async def shutdown():
    await close_db()


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    print(f"Nieobsłużony wyjątek w {request.method} {request.url.path}: {exc!r}")
    return JSONResponse(status_code=500, content={"detail": "Wewnętrzny błąd serwera"})
