from fastapi import APIRouter

from app.api.apikeys import router as apikeys_router
from app.api.auth import router as auth_router
from app.api.bridge import router as bridge_router
from app.api.chat import router as chat_router
from app.api.client_releases import router as client_releases_router
from app.api.dashboard import router as dashboard_router
from app.api.health_monitor import router as health_monitor_router
from app.api.model_providers import router as model_providers_router
from app.api.models import router as models_router
from app.api.openclaw_instance_requests import router as openclaw_instance_requests_router
from app.api.openclaw_cron import router as openclaw_cron_router
from app.api.playground import router as playground_router
from app.api.runtime_health import router as runtime_health_router
from app.api.system_prompts import router as system_prompts_router
from app.api.skills import router as skills_router
from app.api.token_usage import router as token_usage_router
from app.api.departments import router as departments_router
from app.api.graph import router as graph_router
from app.api.integrations import router as integrations_router
from app.api.llm_client_keys import router as llm_client_keys_router
from app.api.llm_gateway import router as llm_gateway_router
from app.api.llm_model_routes import router as llm_model_routes_router
from app.api.ecs import router as ecs_router
from app.api.openclaw_files import router as openclaw_files_router
from app.api.openclaw_images import router as openclaw_images_router
from app.api.orgs import router as orgs_router
from app.api.possessions import router as possessions_router
from app.api.roles import router as roles_router
from app.api.shell_files import router as shell_files_router
from app.api.shells import router as shells_router
from app.api.souls import router as souls_router
from app.api.sync import router as sync_router
from app.api.templates import router as templates_router
from app.api.users import router as users_router

api = APIRouter(prefix="/api/v1")
api.include_router(auth_router)
api.include_router(users_router)
api.include_router(orgs_router)
api.include_router(departments_router)
api.include_router(roles_router)
api.include_router(souls_router)
api.include_router(templates_router)
api.include_router(shells_router)
api.include_router(ecs_router)
api.include_router(shell_files_router)
api.include_router(sync_router)
api.include_router(possessions_router)
api.include_router(apikeys_router)
api.include_router(llm_client_keys_router)
api.include_router(llm_model_routes_router)
api.include_router(llm_gateway_router)
api.include_router(bridge_router)
api.include_router(chat_router)
api.include_router(openclaw_cron_router)
api.include_router(client_releases_router)
api.include_router(openclaw_files_router)
api.include_router(openclaw_images_router)
api.include_router(openclaw_instance_requests_router)
api.include_router(dashboard_router)
api.include_router(skills_router)
api.include_router(token_usage_router)
api.include_router(model_providers_router)
api.include_router(health_monitor_router)
api.include_router(runtime_health_router)
api.include_router(models_router)
api.include_router(playground_router)
api.include_router(system_prompts_router)
api.include_router(graph_router)
api.include_router(integrations_router)
