# ISS-017：OpenClaw 实例查询在缺失 owner/org 条件时不返回 404，可能放大权限混淆

> 状态：未修复  
> 发现日期：2026-03-21  
> 模块：`soulstore-core/app/services/openclaw_service.py`

---

## 发现路径

- `soulstore-core/app/services/openclaw_service.py:107-125`（`get_openclaw_instance`）

## 原因分析

`get_openclaw_instance` 仅在 `org_id` / `owner_id` 参数不为 `None` 时才做约束校验。调用方若未传入这两个参数，会直接返回实例本体而不做租户归属限制。  
该行为在某些“内部服务调用”场景下可能是预期的，但一旦参数拼接出现遗漏，等价于把实例 ID 的鉴权降级到单一主键匹配，出现“跨租户/跨所有者读到实例”风险。

## 解决方案

- 明确区分“公开查询”和“受限查询”入口，提供两个方法：`get_openclaw_instance_required_scope(...)`（必须带 scope）与 `get_openclaw_instance_unscoped(...)`（仅系统内部受保护路径）。
- 在调用 `get_openclaw_instance` 前增加静态检查或 lint 约束，禁止非管理员路径在 scope 缺省时调用。
- 为高风险调用点补充单元测试：`owner_id=None` 或 `org_id=None` 时的访问路径必须显式 fail-fast（返回 None 或记录告警）。

