"""
内容安审模块（Content Moderation）

职责：
  1. 接收完整的 llm_output 文本
  2. 执行安审规则（关键词过滤 / 可扩展接外部 API）
  3. 返回 ModerationResult

可扩展：替换 _check_by_keywords() 为外部安审 API 调用。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class ModerationResult:
    blocked: bool
    reason: Optional[str] = None
    replacement: Optional[str] = None


async def moderate(texts: list[str]) -> ModerationResult:
    """
    对 LLM 输出文本执行安审。

    Args:
        texts: assistant_texts 列表（llm_output 事件中的字段）

    Returns:
        ModerationResult
    """
    if not settings.moderation_enabled:
        return ModerationResult(blocked=False)

    full_text = "\n".join(t for t in texts if t)

    # 关键词过滤
    result = _check_by_keywords(full_text)
    if result.blocked:
        logger.warning(f"[moderation] blocked by keyword: {result.reason!r}")
        return result

    # 可在此处添加外部安审 API 调用
    # result = await _check_by_external_api(full_text)

    return ModerationResult(blocked=False)


def _check_by_keywords(text: str) -> ModerationResult:
    """关键词命中检测"""
    keywords = settings.block_keywords
    if not keywords:
        return ModerationResult(blocked=False)

    text_lower = text.lower()
    for kw in keywords:
        if kw.lower() in text_lower:
            return ModerationResult(
                blocked=True,
                reason=f"keyword: {kw}",
                replacement="[此内容已被安全策略拦截]",
            )
    return ModerationResult(blocked=False)


# ── 可扩展：接外部安审 API ──────────────────────────────────────────
# async def _check_by_external_api(text: str) -> ModerationResult:
#     import httpx
#     async with httpx.AsyncClient() as client:
#         resp = await client.post(
#             "https://your-moderation-api/check",
#             json={"text": text},
#             timeout=10.0,
#         )
#         data = resp.json()
#         return ModerationResult(
#             blocked=data.get("blocked", False),
#             reason=data.get("reason"),
#             replacement=data.get("replacement"),
#         )
