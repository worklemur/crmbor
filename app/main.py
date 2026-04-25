from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.routes.admin import router as admin_router
from app.api.routes.health import router as health_router
from app.api.routes.tickets import router as tickets_router
from app.bot.dispatcher import build_bot, build_dispatcher
from app.config import get_settings
from app.db.session import create_engine, create_session_factory
from app.mongo.repository import RawMessageRepository
from app.services import funnel_service
from app.workers.pg_listen import consume_ticket_events_queue, run_ticket_events_listener

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


def _spa_static_file(rel_path: str) -> Path | None:
    """Файл внутри web/dist, только если путь без выхода из каталога."""
    if not rel_path or rel_path.startswith(("/", "\\")):
        return None
    if ".." in Path(rel_path).parts:
        return None
    base = WEB_DIST.resolve()
    candidate = (WEB_DIST / rel_path).resolve()
    try:
        candidate.relative_to(base)
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    engine = create_engine(settings)
    session_factory = create_session_factory(engine)
    motor_client = AsyncIOMotorClient(settings.mongodb_url)
    motor_db = motor_client[settings.mongodb_db]
    mongo_repo = RawMessageRepository(motor_db)
    http_client = httpx.AsyncClient()

    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.motor_client = motor_client
    app.state.mongo_repo = mongo_repo
    app.state.http_client = http_client

    polling_task: asyncio.Task | None = None
    listen_task: asyncio.Task | None = None
    consume_task: asyncio.Task | None = None
    notify_stop: asyncio.Event | None = None
    notify_queue: asyncio.Queue[str] | None = None
    funnel_stop = asyncio.Event()
    funnel_sched_task: asyncio.Task | None = None

    app.state.bot = None
    app.state.dispatcher = None
    if settings.bot_token:
        app.state.bot = build_bot(settings)
        logger.info("Telegram Bot API клиент создан (уведомления из фона).")

    if (
        settings.bot_token
        and not settings.skip_bot
        and settings.telegram_polling_in_api
    ):
        dp = build_dispatcher(
            settings=settings,
            session_factory=session_factory,
            mongo_repo=mongo_repo,
            http_client=http_client,
        )
        app.state.dispatcher = dp
        polling_task = asyncio.create_task(
            dp.start_polling(app.state.bot), name="telegram-polling"
        )
        logger.info("Telegram long polling запущен в процессе API.")
    elif not settings.bot_token:
        logger.warning("BOT_TOKEN пуст — уведомления в Telegram недоступны.")
    else:
        logger.info(
            "Long polling в API выключен (SKIP_BOT или TELEGRAM_POLLING_IN_API=0); "
            "используйте сервис bot в Docker."
        )

    if settings.enable_pg_notify:
        notify_queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue()
        notify_stop = asyncio.Event()
        consume_task = asyncio.create_task(
            consume_ticket_events_queue(
                session_factory=session_factory,
                mongo=mongo_repo,
                bot=app.state.bot,
                queue=notify_queue,
            ),
            name="ticket-events-consumer",
        )
        listen_task = asyncio.create_task(
            run_ticket_events_listener(
                settings=settings,
                queue=notify_queue,
                stop=notify_stop,
            ),
            name="ticket-events-listen",
        )
        logger.info("PostgreSQL ticket_events listener started.")

    if settings.bot_token:
        async def _funnel_sched_loop() -> None:
            while not funnel_stop.is_set():
                try:
                    n = await funnel_service.process_due_scheduled(session_factory, app.state.bot)
                    if n:
                        logger.info("Funnel follow-ups sent: %s", n)
                except Exception:
                    logger.exception("funnel scheduler tick")
                try:
                    await asyncio.wait_for(funnel_stop.wait(), timeout=60.0)
                except asyncio.TimeoutError:
                    continue
                break

        funnel_sched_task = asyncio.create_task(_funnel_sched_loop(), name="funnel-scheduler")

    yield

    funnel_stop.set()
    if funnel_sched_task is not None:
        funnel_sched_task.cancel()
        with suppress(asyncio.CancelledError):
            await funnel_sched_task

    if notify_stop is not None:
        notify_stop.set()
    if listen_task is not None:
        await listen_task
    if consume_task is not None:
        consume_task.cancel()
        with suppress(asyncio.CancelledError):
            await consume_task

    if polling_task is not None:
        polling_task.cancel()
        with suppress(asyncio.CancelledError):
            await polling_task
    await http_client.aclose()
    motor_client.close()
    await app.state.engine.dispose()


app = FastAPI(title="aagramm MVP", version="0.1.0", lifespan=lifespan)

_settings = get_settings()
_origins = [o.strip() for o in _settings.cors_origins.split(",") if o.strip()]
if _origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(health_router)
app.include_router(tickets_router)
app.include_router(admin_router)

if WEB_DIST.exists():
    assets_dir = WEB_DIST / "assets"
    if assets_dir.is_dir():
        app.mount(
            "/app/assets",
            StaticFiles(directory=str(assets_dir)),
            name="spa_assets",
        )

    @app.get("/app", include_in_schema=False)
    async def spa_app_no_slash() -> RedirectResponse:
        return RedirectResponse(url="/app/", status_code=302)

    @app.get("/app/", include_in_schema=False)
    async def spa_index() -> FileResponse:
        return FileResponse(WEB_DIST / "index.html")

    @app.get("/app/{full_path:path}", include_in_schema=False)
    async def spa_client_routes(full_path: str) -> FileResponse:
        """Прямые ссылки /app/tickets — отдаём index.html; реальные файлы — как есть."""
        if f := _spa_static_file(full_path):
            return FileResponse(f)
        if full_path.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Asset not found")
        return FileResponse(WEB_DIST / "index.html")


@app.get("/")
async def root():
    if WEB_DIST.exists():
        return RedirectResponse(url="/app/", status_code=302)
    return {"docs": "/docs", "health": "/health", "hint": "Соберите web: cd web && npm run build"}
