from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from httpx import AsyncClient

from app.schemas.ecs import SshExecResponse
from app.services import openclaw_environment_service as env_svc
from app.services import openclaw_service as oc_svc


pytestmark = pytest.mark.asyncio


INSTANCE_ID = uuid.uuid4()
ECS_ID = uuid.uuid4()
NOW = datetime(2026, 3, 14, 12, 0, tzinfo=timezone.utc)


class _FakeExecuteResult:
    def __init__(self, skill):
        self._skill = skill

    def scalar_one_or_none(self):
        return self._skill


class _FakeDb:
    def __init__(self, skill):
        self.skill = skill

    async def execute(self, _query):
        return _FakeExecuteResult(self.skill)


def _fake_instance(**overrides):
    payload = {
        'id': INSTANCE_ID,
        'name': 'Env Instance',
        'ecs_id': ECS_ID,
        'deploy_status': 'deployed',
        'available_bins': ['curl'],
        'available_env': [],
        'platform_os': 'linux',
        'updated_at': NOW,
    }
    payload.update(overrides)
    return SimpleNamespace(**payload)


async def test_get_environment_overview_prefers_live_probe(monkeypatch: pytest.MonkeyPatch):
    async def fake_execute_command(db, ecs_id, command, timeout=45, working_directory=None):
        assert ecs_id == ECS_ID
        assert 'docker exec openclaw-' in command
        return SshExecResponse(
            exit_code=0,
            stdout=json.dumps(
                {
                    'package_manager': 'apt',
                    'platform_os': 'ubuntu',
                    'available_bins': ['python3', 'node', 'pnpm'],
                    'capabilities': [
                        {
                            'key': 'python',
                            'label': 'Python',
                            'installed': True,
                            'version': 'Python 3.12.1',
                            'source': 'live_probe',
                            'health': 'ready',
                        },
                        {
                            'key': 'go',
                            'label': 'Go',
                            'installed': False,
                            'version': None,
                            'source': 'live_probe',
                            'health': 'missing',
                        },
                    ],
                }
            ),
            stderr='',
            duration_ms=10,
        )

    monkeypatch.setattr(env_svc.ssh_service, 'execute_command', fake_execute_command)

    overview = await env_svc.get_environment_overview(None, _fake_instance())
    assert overview['supports_managed_install'] is True
    assert overview['live_probe_ok'] is True
    assert overview['package_manager'] == 'apt'
    assert overview['platform_os'] == 'ubuntu'
    assert overview['available_bins'] == ['python3', 'node', 'pnpm']
    assert overview['capabilities'][0]['version'] == 'Python 3.12.1'
    assert overview['capabilities'][1]['installed'] is False


async def test_diagnose_environment_for_skill_recommends_go_recipe(monkeypatch: pytest.MonkeyPatch):
    skill = SimpleNamespace(
        id=uuid.uuid4(),
        slug='go-skill',
        display_name='Go Skill',
        requires_bins=['go'],
        requires_env=['OPENAI_API_KEY'],
        requires_os=['linux'],
    )

    async def fake_get_environment_overview(db, instance):
        return {
            'instance_id': instance.id,
            'instance_name': instance.name,
            'platform_os': 'linux',
            'supports_managed_install': True,
            'available_bins': ['python3'],
            'available_env': [],
            'capabilities': [],
            'notes': [],
        }

    async def fake_list_environment_recipes(db, instance):
        return [
            {
                'recipe_key': 'install-go-toolchain',
                'label': '安装 Go toolchain',
                'description': '安装 Go',
                'capability_keys': ['go'],
                'supported': True,
                'unavailable_reason': None,
                'requires_restart': False,
                'requires_rebuild': True,
                'persistence_mode': 'runtime_only',
            }
        ]

    monkeypatch.setattr(env_svc, 'get_environment_overview', fake_get_environment_overview)
    monkeypatch.setattr(env_svc, 'list_environment_recipes', fake_list_environment_recipes)

    diagnosis = await env_svc.diagnose_environment(
        _FakeDb(skill),
        _fake_instance(),
        skill_slug='go-skill',
    )
    assert diagnosis['scope'] == 'skill'
    assert diagnosis['skill_slug'] == 'go-skill'
    assert diagnosis['missing_capabilities'][0]['key'] == 'go'
    assert diagnosis['missing_capabilities'][0]['recipe_key'] == 'install-go-toolchain'
    assert diagnosis['missing_capabilities'][0]['supported'] is True
    assert diagnosis['recommended_recipes'][0]['recipe_key'] == 'install-go-toolchain'
    assert diagnosis['missing_capabilities'][1]['requirement_type'] == 'env'


async def test_diagnose_environment_for_unknown_skill_does_not_fallback_to_instance(
    monkeypatch: pytest.MonkeyPatch,
):
    async def fake_get_environment_overview(db, instance):
        return {
            'instance_id': instance.id,
            'instance_name': instance.name,
            'platform_os': 'linux',
            'supports_managed_install': True,
            'available_bins': ['python3'],
            'available_env': [],
            'capabilities': [
                {
                    'key': 'browser',
                    'label': 'Chromium',
                    'installed': False,
                    'version': None,
                    'source': 'live_probe',
                    'health': 'missing',
                }
            ],
            'notes': [],
        }

    async def fake_list_environment_recipes(db, instance):
        return [
            {
                'recipe_key': 'install-browser-deps',
                'label': '安装浏览器依赖',
                'description': '安装 Chromium',
                'capability_keys': ['browser'],
                'supported': False,
                'unavailable_reason': 'browser runtime required',
                'requires_restart': False,
                'requires_rebuild': True,
                'persistence_mode': 'runtime_only',
            }
        ]

    monkeypatch.setattr(env_svc, 'get_environment_overview', fake_get_environment_overview)
    monkeypatch.setattr(env_svc, 'list_environment_recipes', fake_list_environment_recipes)

    diagnosis = await env_svc.diagnose_environment(
        _FakeDb(None),
        _fake_instance(),
        skill_slug='clawhub-1password',
    )
    assert diagnosis['scope'] == 'skill'
    assert diagnosis['skill_slug'] == 'clawhub-1password'
    assert diagnosis['missing_capabilities'] == []
    assert diagnosis['unsupported_requirements'] == []
    assert diagnosis['recommended_recipes'] == []
    assert any('未纳入平台技能库' in note for note in diagnosis['notes'])


async def test_get_openclaw_environment_overview_route(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    async def fake_get_instance(*args, **kwargs):
        return _fake_instance()

    async def fake_overview(db, instance):
        return {
            'instance_id': instance.id,
            'instance_name': instance.name,
            'runtime_type': 'docker_openclaw',
            'platform_os': 'linux',
            'package_manager': 'apt',
            'supports_managed_install': True,
            'live_probe_ok': True,
            'persistence_mode': 'runtime_only',
            'available_bins': ['python3'],
            'available_env': [],
            'capabilities': [
                {
                    'key': 'python',
                    'label': 'Python',
                    'installed': True,
                    'version': 'Python 3.12.1',
                    'source': 'live_probe',
                    'health': 'ready',
                }
            ],
            'last_environment_change_at': NOW,
            'notes': [],
        }

    monkeypatch.setattr(oc_svc, 'get_openclaw_instance', fake_get_instance)
    monkeypatch.setattr(env_svc, 'get_environment_overview', fake_overview)

    response = await client_with_auth.get(f'/api/v1/shells/openclaw/{INSTANCE_ID}/environment/overview')
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['instance_id'] == str(INSTANCE_ID)
    assert data['supports_managed_install'] is True
    assert data['package_manager'] == 'apt'
    assert data['capabilities'][0]['key'] == 'python'


async def test_create_openclaw_environment_task_route_returns_conflict_for_unsupported_runtime(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    async def fake_get_instance(*args, **kwargs):
        return _fake_instance()

    async def fake_create_task(db, instance, **kwargs):
        raise RuntimeError('当前运行时未检测到 apt-get，首版环境 recipe 仅支持 Debian/Ubuntu 系容器。')

    monkeypatch.setattr(oc_svc, 'get_openclaw_instance', fake_get_instance)
    monkeypatch.setattr(env_svc, 'create_environment_task', fake_create_task)

    response = await client_with_auth.post(
        f'/api/v1/shells/openclaw/{INSTANCE_ID}/environment/tasks',
        json={'recipe_key': 'install-go-toolchain'},
    )
    assert response.status_code == 409, response.text
    assert 'apt-get' in response.json()['detail']


async def test_create_environment_task_rejects_unknown_recipe():
    with pytest.raises(ValueError):
        await env_svc.create_environment_task(
            None,
            _fake_instance(),
            recipe_key='missing-recipe',
        )


async def test_build_install_command_disables_apt_sandbox_for_root_exec():
    command = env_svc._build_install_command('openclaw-test', 'install-go-toolchain')
    assert 'docker exec -u 0 openclaw-test' in command
    assert 'APT::Sandbox::User=root' in command
    assert 'DPkg::Lock::Timeout=600' in command
    assert 'Dir::Cache::archives=/tmp/soulstore-apt/archives' in command
    assert 'Dir::State::lists=/tmp/soulstore-apt/lists' in command
    assert 'mkdir -p /tmp/soulstore-apt/archives/partial /tmp/soulstore-apt/lists/partial' in command
    assert 'golang-go' in command
    assert 'SOULSTORE_GO_VERSION' in command
    assert 'https://go.dev/VERSION?m=text' in command
    assert 'https://go.dev/dl/go${go_version}.linux-${go_arch}.tar.gz' in command
    assert 'ln -sf /usr/local/go/bin/go /usr/local/bin/go' in command


async def test_create_environment_task_rejects_when_instance_has_active_task(monkeypatch: pytest.MonkeyPatch):
    env_svc._task_store.clear()
    env_svc._task_index.clear()

    async def fake_list_environment_recipes(db, instance):
        return [
            {
                'recipe_key': 'install-go-toolchain',
                'label': '安装 Go toolchain',
                'description': '安装 Go',
                'capability_keys': ['go'],
                'supported': True,
                'unavailable_reason': None,
                'requires_restart': False,
                'requires_rebuild': True,
                'persistence_mode': 'runtime_only',
            }
        ]

    monkeypatch.setattr(env_svc, 'list_environment_recipes', fake_list_environment_recipes)

    active = env_svc.EnvironmentTaskRecord(
        id='task-active',
        instance_id=str(INSTANCE_ID),
        instance_name='Env Instance',
        recipe_key='install-go-toolchain',
        recipe_label='安装 Go toolchain',
        capability_keys=['go'],
        trigger_source='manual',
        status='running',
    )
    await env_svc._store_task(active)

    with pytest.raises(RuntimeError) as exc:
        await env_svc.create_environment_task(
            None,
            _fake_instance(id=INSTANCE_ID),
            recipe_key='install-go-toolchain',
        )

    assert '已有环境安装任务正在执行' in str(exc.value)

    env_svc._task_store.clear()
    env_svc._task_index.clear()


async def test_list_environment_recipes_marks_browser_recipe_unsupported(monkeypatch: pytest.MonkeyPatch):
    async def fake_get_environment_overview(db, instance):
        return {
            'instance_id': instance.id,
            'instance_name': instance.name,
            'platform_os': 'linux',
            'package_manager': 'apt',
            'supports_managed_install': True,
            'available_bins': ['python3'],
            'available_env': [],
            'capabilities': [],
            'notes': [],
        }

    monkeypatch.setattr(env_svc, 'get_environment_overview', fake_get_environment_overview)

    recipes = await env_svc.list_environment_recipes(None, _fake_instance())
    browser = next(item for item in recipes if item['recipe_key'] == 'install-browser-deps')
    assert browser['supported'] is False
    assert '浏览器能力的实例镜像' in browser['unavailable_reason']
