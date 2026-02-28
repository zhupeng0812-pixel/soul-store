"""Resolve adapter by name."""
from soul_agent.adapter.base import AgentAdapter
from soul_agent.adapter.openclaw import OpenClawAdapter

_REGISTRY: dict[str, type[AgentAdapter]] = {
    "openclaw": OpenClawAdapter,
}


def get_adapter(name: str) -> AgentAdapter:
    if name not in _REGISTRY:
        raise ValueError(f"Unknown adapter: {name}. Available: {list(_REGISTRY)}")
    return _REGISTRY[name]()
