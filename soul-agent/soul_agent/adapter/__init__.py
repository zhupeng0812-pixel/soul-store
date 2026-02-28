"""Agent adapters: transform Core soul JSON to/from agent-specific files."""
from soul_agent.adapter.base import AgentAdapter, SoulDict, SoulDiff
from soul_agent.adapter.openclaw import OpenClawAdapter
from soul_agent.adapter.registry import get_adapter

__all__ = ["AgentAdapter", "SoulDict", "SoulDiff", "OpenClawAdapter", "get_adapter"]
