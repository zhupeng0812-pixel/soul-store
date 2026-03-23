import logging
from contextlib import suppress
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api
from app.config import settings
from app.db.database import engine
from app.models.base import Base

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    from app.services.bridge_connection_pool import bridge_pool
    from app.services.bridge_event_handler import handle_bridge_frame
    from app.services.db_guard_service import db_guard_loop
    from app.services.heartbeat_monitor import heartbeat_loop
    from app.services import role_service, user_service
    from app.services.token_governance_service import token_reconciliation_loop
    from app.db.database import async_session
    from app.services import openclaw_image_service

    bridge_pool.add_frame_handler(handle_bridge_frame)
    try:
        async with async_session() as session:
            await openclaw_image_service.ensure_builtin_image(session)
            builtin_roles = await role_service.ensure_builtin_roles(session)
            await user_service.ensure_default_role_assignments(session, builtin_roles)
            await session.commit()
    except Exception:
        logging.getLogger(__name__).warning("ensure builtin startup resources failed", exc_info=True)
    heartbeat_task = asyncio.create_task(heartbeat_loop())
    db_guard_task = asyncio.create_task(db_guard_loop())
    reconciliation_task = asyncio.create_task(token_reconciliation_loop())

    yield

    heartbeat_task.cancel()
    db_guard_task.cancel()
    reconciliation_task.cancel()
    with suppress(asyncio.CancelledError):
        await heartbeat_task
    with suppress(asyncio.CancelledError):
        await db_guard_task
    with suppress(asyncio.CancelledError):
        await reconciliation_task
    await bridge_pool.close_all("core shutdown")
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api)


@app.get("/health")
async def health():
    from app.services.bridge_connection_pool import bridge_pool
    return {
        "status": "ok",
        "bridge_connections": len(bridge_pool.list_connected()),
    }
