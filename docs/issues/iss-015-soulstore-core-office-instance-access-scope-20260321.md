# ISS-015：OnlyOffice 回调文件接口未带用户租户/归属过滤，实例读取存在越权风险

> 状态：未修复  
> 发现日期：2026-03-21  
> 模块：`soulstore-core/app/api/openclaw_files.py`

---

## 发现路径

- `soulstore-core/app/api/openclaw_files.py:1127-1132`（`get_instance_office_editor_file`）
- `soulstore-core/app/api/openclaw_files.py:1169-1174`（`callback_instance_office_editor`）
- `soulstore-core/app/api/openclaw_files.py:647-652`（`_get_instance_and_port`）

## 原因分析

`get_instance_office_editor_file` 与 `callback_instance_office_editor` 都先通过 `_verify_office_access_token` 校验 `instance_id + path + scope`，随后调用 `_get_instance_and_port` 时将 `org_id`、`owner_id` 传 `None`，导致实例查找时只按 `instance_id` 命中，不再执行租户/归属的二级校验。  
虽然 token 限定了实例与路径，但在 token 泄露、共享场景重放或签发配置错误的情况下，这会退化为“只要知道 ID 就可触发实例文件访问”的放大面，缺少与公开接口一致的额外鉴权上下文。

## 解决方案

- 在 `get_instance_office_editor_file` 与 `callback_instance_office_editor` 中引入可验证的调用方上下文，例如在 token 中加入最小权限主体（org/owner hash）并按该维度回查。
- 若不适合直接带用户信息，可将回调专用 token 改为一次性短时 token，并在服务端记录签发实例上下文，回调时反查上下文进行绑定校验。
- 同时在 `_get_instance_and_port` 上增加“仅允许基于 token 上下文查找实例”的显式分支，避免未来其他调用者误用 `None,None` 导致同类问题复现。

