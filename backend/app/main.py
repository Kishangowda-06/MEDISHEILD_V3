from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import anomaly
from .config import BASE_DIR, CORS_ORIGINS, DATA_DIR
from .database import Base, SessionLocal, engine
from .routers import admin, auth, care, companion_api, vault


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    anomaly.model()  # train the Isolation Forest baseline once at start-up
    with SessionLocal() as db:
        code = auth.ensure_setup_code(db)
    if code:
        bar = "=" * 64
        print(f"\n{bar}\n MEDSHIELD FIRST-RUN SETUP\n No administrator exists yet. Open the site, go to\n"
              f" 'Administrator' > 'Create first administrator' and enter this one-time code:\n\n"
              f"     {code}\n\n (also saved in {DATA_DIR / 'admin_setup_code.txt'}; deleted once used)\n{bar}\n", flush=True)
    yield


app = FastAPI(title="MedShield", version="1.0.0", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-store")
    return resp


for r in (auth, care, vault, admin, companion_api):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


STATIC = BASE_DIR / "static"
if (STATIC / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        f = (STATIC / path).resolve()
        if path and f.is_file() and STATIC.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(STATIC / "index.html")
