"""The FastAPI app: JSON API under /api, plus the built React app for everything else in production."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from .config import Settings, load_settings
from .db import Database
from .domain.clock import default_clock
from .errors import AppError, bad_request, not_found, unprocessable
from .ratelimit import RateLimiter
from .routes import router
from .services import catalog

log = logging.getLogger("fixitnow")

# Leaflet loads only the active visible OSM tiles, with Esri as a fallback.
# OSM attribution and a cross-origin origin-only Referer are retained by the client.
CSP = ("default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'self'; form-action 'self'; "
       "script-src 'self' https://checkout.razorpay.com; script-src-attr 'none'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src 'self' https://fonts.gstatic.com; "
       "img-src 'self' data: https://tile.openstreetmap.org https://server.arcgisonline.com; "
       "frame-src 'self' https://api.razorpay.com https://checkout.razorpay.com; "
       "connect-src 'self' https://nominatim.openstreetmap.org https://photon.komoot.io https://api.razorpay.com; "
       "worker-src 'self'")


def create_app(settings: Settings | None = None, db: Database | None = None, clock=None) -> FastAPI:
    settings = settings or load_settings()
    db = db or Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.create_schema()
        with db.session() as conn:
            catalog.ensure_categories(conn)
        if settings.seed_demo:
            from .seed import seed_demo
            with db.session() as conn:
                seed_demo(conn, app.state.clock())
        yield

    app = FastAPI(title="FixItNow API", lifespan=lifespan, docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
    app.state.settings, app.state.db = settings, db
    app.state.clock = clock or default_clock(settings.timezone)
    app.state.auth_limiter = RateLimiter(max=settings.rate_limit_max)
    app.include_router(router)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    if settings.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["*"], allow_headers=["*"])

    # ---- errors: always {"error": {"code", "message", "details"?}}
    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError):
        return JSONResponse(exc.body(), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        first = errors[0] if errors else {}
        loc = first.get("loc", ())
        if first.get("type") == "json_invalid":
            err = bad_request("Request body must be valid JSON")
        elif loc and loc[0] == "path":
            err = not_found()  # /providers/abc and /providers/0 are simply "not found"
        elif first.get("type") == "missing" and loc == ("body",):
            err = unprocessable("A JSON request body is required")
        else:
            def clean(e): return str(e.get("msg", "Invalid request")).removeprefix("Value error, ")
            err = unprocessable(clean(first), [{"field": ".".join(str(p) for p in e.get("loc", ())[1:]), "message": clean(e)} for e in errors])
        return JSONResponse(err.body(), status_code=err.status)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        codes = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 413: "TOO_LARGE"}
        message = "Endpoint not found" if exc.status_code == 404 else str(exc.detail)
        return JSONResponse({"error": {"code": codes.get(exc.status_code, "ERROR"), "message": message}}, status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"error": {"code": "INTERNAL_ERROR", "message": "Something went wrong. Please try again."}}, status_code=500)

    # ---- headers: strict CSP everywhere, and personal API data is never cached
    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=()")
        if request.url.scheme == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        elif request.url.path.startswith("/assets/") and response.status_code == 200:
            # Build output has a content hash in every file name, so it never changes in place.
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"], include_in_schema=False)
    async def api_not_found(rest: str):
        return JSONResponse({"error": {"code": "NOT_FOUND", "message": "Endpoint not found"}}, status_code=404)

    # ---- production: serve the built React app (from the same origin as the API)
    dist: Path = settings.client_dist
    if (dist / "index.html").is_file():
        if (dist / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            target = (dist / path).resolve()
            if path and target.is_file() and dist.resolve() in target.parents:
                return FileResponse(target)
            return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def get_app() -> FastAPI:
    """For `uvicorn app.main:get_app --factory`."""
    return create_app()


app = create_app()  # `uvicorn app.main:app`
