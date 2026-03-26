import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

from app.config import settings
from app.models.base import Base
from app.models.department import Department
from app.models.organization import Organization
from app.models.role import Role
from app.models.soul import Soul
from app.models.soul_sync_event import SoulSyncEvent
from app.models.soul_version import SoulVersion
from app.models.template import SoulTemplate
from app.models.user import User
from app.models.shell import Shell
from app.models.openclaw_instance import OpenClawInstance
from app.models.openclaw_instance_request import OpenClawInstanceRequest
from app.models.openclaw_image import OpenClawImage
from app.models.chat import ChatMessage, AgentRun
from app.models.possession import Possession
from app.models.apikey import ApiKey
from app.models.deploy_log import DeployLog
from app.models.skill import Skill, InstanceSkill
from app.models.llm_gateway import LLMClientKey, LLMGatewayRequest, LLMModelRoute
from app.models.token_usage import TokenUsage
from app.models.org_dingtalk_config import OrgDingtalkConfig
from app.models.org_openclaw_web_search_config import OrgOpenClawWebSearchConfig
from app.models.dingtalk_sync_job import DingtalkSyncJob
from app.models.dingtalk_desktop_login import DingtalkDesktopLogin
from app.models.client_release import ClientRelease
from app.models.client_release_asset import ClientReleaseAsset

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
