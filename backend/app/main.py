from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from app import __version__, legal
from app.api.v1.auth import router as auth_router
from app.api.v1.estimate import router as estimate_router
from app.api.v1.executions import router as executions_router
from app.api.v1.export import router as export_router
from app.api.v1.files import router as files_router
from app.api.v1.guide import router as guide_router
from app.api.v1.hardware import router as hardware_router
from app.api.v1.intake import router as intake_router
from app.api.v1.measurements import router as measurement_router
from app.api.v1.ops import router as ops_router
from app.api.v1.physics import router as physics_router
from app.api.v1.plans import router as plans_router
from app.api.v1.remote import router as remote_router
from app.api.v1.routes import router
from app.api.v1.support import router as support_router
from app.api.v1.system_graph import router as system_graph_router
from app.api.v1.try_example import router as try_router
from app.api.v1.twin import router as twin_router
from app.api.v1.workflow import router as workflow_router
from app.api.v1.workspace import router as workspace_router
from app.config import get_settings
from app.db import models  # noqa: F401  (register tables)
from app.db.migrate import current_revision, head_revision, upgrade
from app.db.session import make_engine, make_session_factory
from app.mcp_server import PATH as MCP_PATH
from app.mcp_server import McpEndpoint
from app.providers.email import make_email_sender
from app.providers.storage import default_data_dir, make_blob_store
from app.security import BodyLimit, CanonicalHost, IdBounds, OriginCheck, SecurityHeaders
from app.services import execution_service, hardware_service, measurement_service
from app.services.workspace_data import sweep_retention

STATIC_DIR = Path(__file__).parent / "static"
log = logging.getLogger("green_computer")


async def _retention_loop(app: FastAPI) -> None:
    hours = float(os.environ.get("GC_RETENTION_SWEEP_HOURS", "24"))
    # Hosts that stop idle containers may never reach the first timer: sweep soon after each start instead.
    wait = 5.0 if os.environ.get("GC_RETENTION_SWEEP_ON_START") == "1" else hours * 3600
    while hours > 0:
        await asyncio.sleep(wait)
        wait = hours * 3600
        try:
            await asyncio.to_thread(sweep_retention, app.state.session_factory, app.state.blobs)
        except Exception:  # noqa: BLE001 - a failed sweep is retried next time and must not stop the server
            log.exception("retention sweep failed")


def create_app(db_url: str | None = None, data_dir: str | None = None) -> FastAPI:
    settings = get_settings()
    from app.security import check_hosted_secrets

    check_hosted_secrets()
    url = db_url or settings.db_url
    engine = make_engine(url)
    session_factory = make_session_factory(engine)
    mcp = McpEndpoint()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.auto_migrate:
            upgrade(engine)
        elif current_revision(engine) != head_revision():
            raise RuntimeError(
                "The database schema is not up to date. Run: python -m alembic upgrade head "
                "(or unset GC_AUTO_MIGRATE=0)."
            )
        with session_factory() as db:
            hardware_service.load_confirmed(db)
            measurement_service.replay_committed(db)
            execution_service.recover_stale(db)
        sweeper = asyncio.create_task(_retention_loop(app))
        async with mcp.running(settings):
            yield
        sweeper.cancel()

    # Interactive API docs and the OpenAPI schema list every route. Off in production unless the
    # operator publishes them on purpose (GC_PUBLIC_API_DOCS=1); docs/api.md carries the same reference.
    from app.config import _flag

    docs_on = _flag("GC_PUBLIC_API_DOCS", not settings.is_production)
    app = FastAPI(
        title="The Green Computer API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if docs_on else None,
        redoc_url="/redoc" if docs_on else None,
        openapi_url="/openapi.json" if docs_on else None,
        description=(
            "Versioned under /api/v1 (additive changes only within a major version). Sign in with "
            "POST /api/v1/auth/signin (browser cookie + X-GC-CSRF: 1 header) or use a bearer API "
            "token from POST /api/v1/auth/tokens. Every number carries provenance and a band."
        ),
    )
    from app.observability import Metrics, RequestObservability, configure_logging, metrics_response
    from app.providers.errors import make_error_reporter

    configure_logging()
    app.state.metrics = Metrics()
    app.state.error_reporter = make_error_reporter()
    app.add_middleware(IdBounds)
    app.add_middleware(BodyLimit)  # innermost, so its 413 passes through the headers and logging below
    app.add_middleware(CanonicalHost, public_url=settings.public_url)
    app.add_middleware(SecurityHeaders)
    app.add_middleware(OriginCheck, allowed=settings.allowed_origins)
    # Outermost: every request gets an id, a log line and a metric, and unhandled errors are reported.
    app.add_middleware(RequestObservability, metrics=app.state.metrics, reporter=app.state.error_reporter,
                       version=__version__)  # fmt: skip

    @app.get("/metrics", include_in_schema=False)
    def metrics(request: Request) -> Response:
        from app.security import LIMITER

        return metrics_response(request, app.state.metrics, {"gc_rate_limit_shared": 1.0 if LIMITER.kind == "database" else 0.0})
    app.state.session_factory = session_factory
    app.state.engine = engine
    from app.security import configure_limiter

    app.state.rate_limit_backend = configure_limiter(engine)
    app.state.data_dir = default_data_dir(url, data_dir or settings.data_dir)
    app.state.blobs = make_blob_store(app.state.data_dir, engine)
    app.state.email_sender = make_email_sender()
    for r in (auth_router, workspace_router, router, measurement_router,
              export_router, hardware_router, files_router, intake_router, twin_router, plans_router,
              executions_router, guide_router, system_graph_router, physics_router, remote_router, ops_router,
              workflow_router, try_router, estimate_router, support_router):  # fmt: skip
        app.include_router(r, prefix=settings.api_prefix)

    # For AI assistants (Model Context Protocol). GC_MCP=0 turns it off.
    if _flag("GC_MCP", True):
        app.router.routes.append(Route(MCP_PATH, endpoint=mcp))

    # Proves to OpenAI that this domain is ours, for the ChatGPT and Codex plugin listing. The token is
    # public. It is read at each request and nothing is served until one is set.
    @app.get("/.well-known/openai-apps-challenge", include_in_schema=False)
    def openai_apps_challenge() -> Response:
        token = os.environ.get("GC_OPENAI_APPS_CHALLENGE", "").strip()
        if not token:
            raise HTTPException(status_code=404, detail="Not found")
        return Response(token, media_type="text/plain")

    # Where to report a security problem (RFC 9116). Served only when a contact is configured.
    @app.get("/.well-known/security.txt", include_in_schema=False)
    def security_txt() -> Response:
        contact = legal.contact_email()
        if not contact:
            raise HTTPException(status_code=404, detail="Not found")
        expires = (datetime.now(UTC) + timedelta(days=180)).strftime("%Y-%m-%dT00:00:00Z")
        lines = (f"Contact: mailto:{contact}", f"Expires: {expires}", "Preferred-Languages: en",
                 f"Canonical: {settings.public_url}/.well-known/security.txt",
                 f"Policy: {settings.public_url}/#/legal/acceptable-use")  # fmt: skip
        return Response("\n".join(lines) + "\n", media_type="text/plain")

    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="ui")
    else:

        @app.get("/", response_class=HTMLResponse, include_in_schema=False)
        def ui_not_built() -> str:
            return (
                "<h1>The Green Computer API is running</h1>"
                "<p>The web UI has not been built. Run <code>npm install &amp;&amp; npm run build</code> "
                "in <code>frontend/</code> (output goes to <code>backend/app/static</code>), then "
                "reload. API docs: <a href='/docs'>/docs</a>.</p>"
            )

    return app


app = create_app()
