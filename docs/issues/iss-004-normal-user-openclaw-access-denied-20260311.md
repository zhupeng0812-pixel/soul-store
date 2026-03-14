# ISS-004：普通用户无法访问自己的 OpenClaw 实例

> 状态：**已修复**
> 发现日期：2026-03-11
> 修复日期：2026-03-11
> 影响范围：所有通过钉钉 SSO 注册的普通用户
> 修复 commit：026978d

---

## 一、问题描述

普通用户（type=normal）登录后无法访问自己的 OpenClaw 实例列表，也无法进入聊天页面。页面显示"还没有 OpenClaw 实例"，实际后端返回 **403 Forbidden**。

**复现路径**：

1. 以钉钉 SSO 普通用户身份登录
2. 自动跳转到 `/chat`（ChatSelectView）
3. 页面显示空列表，实际 API 返回 403

**受影响 API**：

所有使用 `require_permissions("shell:read")` 的端点，包括：

- `GET /api/v1/shells/openclaw/list` → 403
- `GET /api/v1/shells/openclaw/{id}` → 403
- 以及所有 `shell:*`、`ecs:*` 权限保护的端点

## 二、根因分析

### 权限检查链路

```
ChatSelectView.onMounted()
  → listOpenClawInstances()
    → GET /api/v1/shells/openclaw/list
      → require_permissions("shell:read")
        → collect_user_permissions(db, user)
          → user.role_ids = []  →  查无角色  →  返回空 set()
        → "shell:read" not in {}  →  403 Forbidden
```

### 直接原因

`collect_user_permissions()` 在 `soulstore-core/app/auth/access.py` 中，当用户 `role_ids` 为空时直接返回空集合：

```python
role_ids = user.role_ids or []
if not role_ids:
    return set()  # ← 空权限，任何 require_permissions 都会 403
```

### 根本原因

1. 系统 `roles` 表为空（尚未配置任何角色）
2. 所有通过钉钉 SSO 自动注册的用户 `role_ids = []`
3. `require_permissions` 对非 admin 用户严格要求显式角色权限
4. 但 API 层已有 `owner_scope` 做资源隔离（普通用户只能看到自己的资源），`require_permissions` 对普通用户的读写自有资源是**冗余安全层**

### 为什么管理员不受影响

`require_permissions` 第 123 行：
```python
if is_admin(current_user) and not key_permissions:
    return current_user  # admin 直接跳过权限检查
```

## 三、修复方案

在 `collect_user_permissions()` 中为所有普通已认证用户添加隐式权限集：

```python
_NORMAL_USER_IMPLICIT_PERMISSIONS: set[str] = {
    "shell:read",
    "shell:create",
    "shell:update",
    "soul:read",
    "soul:create",
    "soul:update",
}

async def collect_user_permissions(db, user):
    if is_admin(user):
        return {"*"}
    permissions = set(_NORMAL_USER_IMPLICIT_PERMISSIONS)  # 基础权限
    role_ids = user.role_ids or []
    if not role_ids:
        return permissions
    # 角色权限叠加
    ...
```

**安全性说明**：`owner_scope` 确保普通用户只能访问自己拥有的资源，隐式权限不会导致越权。管理操作（deploy、stop、restart、delete）不在隐式集合中，仍需显式角色授权或 admin 身份。

## 四、修复文件

| 文件 | 变更 |
|---|---|
| `soulstore-core/app/auth/access.py` | 添加 `_NORMAL_USER_IMPLICIT_PERMISSIONS`，修改 `collect_user_permissions` |

## 五、附带修复（同次部署）

本次部署同时完成了域名切换（`http://soulstore.ciqtek.com`），涉及以下变更：

| 变更 | 文件 |
|---|---|
| 新增 Nginx 反代配置 | `deploy/nginx/soulstore.conf` |
| `VITE_API_BASE_URL` 空值支持 | `scripts/deploy/build-release.sh`（`${VAR-default}` 替代 `${VAR:-default}`） |
| soul-ui.env 示例更新 | `deploy/env/soul-ui.env.example` |
| core.env 域名示例 | `deploy/env/soulstore-core.env.example` |
| TS 编译错误修复 | `soul-ui/src/views/public/IntroduceView.vue` |

## 六、验证

- 服务器重启后 bridge_connections 恢复到 6
- 普通用户刷新后可正常列出实例、进入聊天
- 管理员功能不受影响
