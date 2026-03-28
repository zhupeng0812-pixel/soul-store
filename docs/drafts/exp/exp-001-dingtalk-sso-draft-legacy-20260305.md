# 钉钉 SSO 扫码登录接入 — 历史草稿

> 文档状态: superseded legacy draft
> 原始日期: 2026-03-05
> 归并日期: 2026-03-28
> 范围: soulstore-core (后端) + soul-ui (前端)

本文档原位于仓库根目录 `drafts/prd-dingtalk-sso.md`，现已统一归并到 `docs/drafts/exp/`。

当前有效文档：

1. 需求：[docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md](../../requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md)
2. 计划：[docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md](../../plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md)

以下内容仅作为历史草稿保留，不再作为当前执行依据。

---

# 钉钉 SSO 扫码登录接入 — 需求与实现方案

> 文档状态: Draft
> 日期: 2026-03-05
> 范围: soulstore-core (后端) + soul-ui (前端)

---

## 1. 背景与目标

SoulStore 当前仅支持用户名/密码登录。前端 `LoginView.vue` 已预留"钉钉扫码登录（即将开放）"提示，后端 `POST /api/v1/auth/dingtalk` 已预留占位路由。

**目标**：接入钉钉 OAuth2 扫码登录，让企业用户通过钉钉 App 扫码即可登录 SoulStore，实现：

1. 钉钉扫码 → 自动登录或注册 SoulStore 账号
2. 已有账号的用户可绑定/解绑钉钉身份
3. 支持多组织（org）场景：同一钉钉企业的用户自动归属同一 org

---

## 2. 钉钉开放平台 OAuth2 流程（新版 API v2.0）

### 2.1 整体时序

```
┌─────────┐     ┌──────────┐     ┌──────────────┐     ┌─────────────────┐
│ 用户浏览器 │     │  soul-ui  │     │ soulstore-core │     │ 钉钉开放平台 API  │
└────┬────┘     └────┬─────┘     └──────┬───────┘     └───────┬─────────┘
     │  1. 点击钉钉登录  │                │                       │
     │───────────────>│                │                       │
     │               │ 2. 渲染扫码二维码  │                       │
     │<──────────────│  (DTFrameLogin)│                       │
     │  3. 扫码授权    │                │                       │
     │──────────────────────────────────────────────────────>│
     │               │                │    4. 回调 authCode     │
     │<──────────────────────────────────────────────────────│
     │               │ 5. POST /auth/dingtalk {authCode}      │
     │               │───────────────>│                       │
     │               │                │ 6. POST /v1.0/oauth2/ │
     │               │                │    userAccessToken     │
     │               │                │──────────────────────>│
     │               │                │    {accessToken}       │
     │               │                │<──────────────────────│
     │               │                │ 7. GET /v1.0/contact/  │
     │               │                │    users/me            │
     │               │                │──────────────────────>│
     │               │                │    {unionId,nick,...}  │
     │               │                │<──────────────────────│
     │               │                │ 8. 查找/创建用户，      │
     │               │                │    签发 JWT            │
     │               │  9. TokenResponse                      │
     │               │<───────────────│                       │
     │ 10. 登录成功    │                │                       │
     │<──────────────│                │                       │
```

### 2.2 钉钉 API 端点

| 步骤 | 方法 | URL | 用途 |
|------|------|-----|------|
| 授权页 | GET | `https://login.dingtalk.com/oauth2/auth` | 构建扫码授权 URL |
| 换 Token | POST | `https://api.dingtalk.com/v1.0/oauth2/userAccessToken` | authCode → accessToken |
| 用户信息 | GET | `https://api.dingtalk.com/v1.0/contact/users/me` | accessToken → 用户基本信息 |

### 2.3 API 参数详情

**换 Token 请求** (`POST /v1.0/oauth2/userAccessToken`):
```json
{
  "clientId": "<AppKey>",
  "clientSecret": "<AppSecret>",
  "code": "<authCode>",
  "grantType": "authorization_code"
}
```

**换 Token 响应**:
```json
{
  "accessToken": "xxx",
  "refreshToken": "xxx",
  "expireIn": 7200
}
```

**用户信息响应** (`GET /v1.0/contact/users/me`, Header: `x-acs-dingtalk-access-token: {accessToken}`):
```json
{
  "nick": "张三",
  "avatarUrl": "https://...",
  "mobile": "13800138000",
  "openId": "xxx",
  "unionId": "xxx",
  "email": "zhangsan@example.com",
  "stateCode": "86"
}
```

> **关键字段**: `unionId` 是跨应用唯一标识，用于关联 SoulStore 用户；`openId` 是应用内标识。

---

## 3. 钉钉开放平台配置（前置条件）

1. **创建应用**: 钉钉开放平台 → 应用开发 → 企业内部开发 → 创建 H5 微应用
2. **记录凭证**: 获取 `AppKey` (即 client_id) 和 `AppSecret` (即 client_secret)
3. **权限配置**: 申请 `Contact.User.Read`（通讯录个人信息读权限）
4. **回调域名**: 在"登录与分享"页面配置回调域名（如 `soulstore.example.com`），必须与前端 `redirect_uri` 的域名完全一致
5. **发布应用**: 配置完成后发布应用，使其对企业成员可见

---

## 4. 功能需求

### F1: 钉钉扫码登录

- 登录页展示钉钉扫码二维码区域
- 用户扫码授权后自动登录
- 若钉钉用户首次登录且 `external_ids.dingtalk_union_id` 无匹配：
  - 自动创建 SoulStore 账号（username 使用 `dt_<unionId前8位>`，可后续修改）
  - 填充 `display_name` = nick, `avatar` = avatarUrl, `phone` = mobile, `email` = email
  - `external_ids.dingtalk_union_id` = unionId, `external_ids.dingtalk_open_id` = openId
  - `type` = "normal", `status` = "active"
- 若已有匹配用户：直接签发 JWT 登录

### F2: 已有账号绑定钉钉

- 用户在"个人设置"页面可绑定/解绑钉钉账号
- 绑定流程：发起钉钉授权 → 获取 unionId → 写入 `external_ids`
- 解绑：清除 `external_ids` 中的钉钉字段（需要有密码才能解绑，防止锁死）

### F3: 组织自动关联（可选，Phase 2）

- 通过钉钉企业 accessToken 获取用户的 corpId 和部门信息
- 自动关联到 SoulStore 中对应的 organization
- 需要额外 API：`POST /v1.0/oauth2/accessToken`（企业 Token）+ `POST /topapi/user/getbyunionid` + `POST /topapi/v2/user/get`

---

## 5. 技术方案

### 5.1 后端改动 (soulstore-core)

#### 5.1.1 配置新增

**`app/config.py`** — Settings 类新增字段：

```python
# 钉钉 SSO
dingtalk_app_key: str = ""         # 钉钉应用 AppKey (client_id)
dingtalk_app_secret: str = ""      # 钉钉应用 AppSecret (client_secret)
dingtalk_redirect_uri: str = ""    # 钉钉授权回调 URI
```

环境变量：`SOULSTORE_DINGTALK_APP_KEY`, `SOULSTORE_DINGTALK_APP_SECRET`, `SOULSTORE_DINGTALK_REDIRECT_URI`

#### 5.1.2 新增服务 `app/services/dingtalk_service.py`

```python
import httpx

DINGTALK_TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/userAccessToken"
DINGTALK_USER_URL = "https://api.dingtalk.com/v1.0/contact/users/me"

async def exchange_auth_code(auth_code: str) -> dict:
    """authCode → accessToken"""
    async with httpx.AsyncClient() as client:
        resp = await client.post(DINGTALK_TOKEN_URL, json={
            "clientId": settings.dingtalk_app_key,
            "clientSecret": settings.dingtalk_app_secret,
            "code": auth_code,
            "grantType": "authorization_code",
        })
        resp.raise_for_status()
        return resp.json()  # {"accessToken": ..., "refreshToken": ..., "expireIn": ...}

async def get_user_info(access_token: str) -> dict:
    """accessToken → 用户信息"""
    async with httpx.AsyncClient() as client:
        resp = await client.get(DINGTALK_USER_URL, headers={
            "x-acs-dingtalk-access-token": access_token,
        })
        resp.raise_for_status()
        return resp.json()  # {"nick": ..., "unionId": ..., "openId": ..., "mobile": ..., ...}
```

#### 5.1.3 Schema 新增

**`app/schemas/auth.py`**:

```python
class DingtalkLoginRequest(BaseModel):
    auth_code: str   # 前端传来的钉钉 authCode

class DingtalkBindRequest(BaseModel):
    auth_code: str   # 绑定时的 authCode
```

#### 5.1.4 路由改造 `app/api/auth.py`

替换现有 `/dingtalk` 占位路由：

```python
@router.post("/dingtalk", response_model=TokenResponse)
async def auth_dingtalk(body: DingtalkLoginRequest, db: AsyncSession = Depends(get_db)):
    """钉钉扫码登录/注册"""
    # 1. authCode → accessToken
    token_data = await exchange_auth_code(body.auth_code)
    # 2. accessToken → 用户信息
    dt_user = await get_user_info(token_data["accessToken"])
    # 3. 通过 unionId 查找已有用户
    user = await find_user_by_dingtalk_union_id(db, dt_user["unionId"])
    if not user:
        # 4. 自动注册
        user = await create_user_from_dingtalk(db, dt_user)
    # 5. 签发 JWT
    return create_token_response(user)
```

#### 5.1.5 用户查找/创建逻辑

**`app/services/user_service.py`** 新增方法：

```python
async def find_user_by_external_id(db, provider: str, external_id: str) -> User | None:
    """通过 external_ids 中的指定 provider 查找用户"""
    # SQL: WHERE external_ids->>'dingtalk_union_id' = :external_id
    from sqlalchemy import text
    result = await db.execute(
        select(User).where(
            text(f"external_ids->>'{provider}' = :eid")
        ).params(eid=external_id)
    )
    return result.scalar_one_or_none()

async def create_user_from_dingtalk(db, dt_user: dict) -> User:
    """从钉钉用户信息自动创建 SoulStore 用户"""
    union_id = dt_user["unionId"]
    user = User(
        username=f"dt_{union_id[:8]}",
        display_name=dt_user.get("nick", ""),
        email=dt_user.get("email"),
        phone=dt_user.get("mobile"),
        avatar=dt_user.get("avatarUrl"),
        password_hash="",  # 钉钉登录用户无密码，需设置密码后才能用密码登录
        type="normal",
        status="active",
        external_ids={
            "dingtalk_union_id": union_id,
            "dingtalk_open_id": dt_user.get("openId", ""),
        },
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
```

#### 5.1.6 绑定/解绑端点

**`app/api/users.py`** 新增：

```python
@router.post("/me/bindDingtalk", response_model=UserInfo)
async def bind_dingtalk(body: DingtalkBindRequest, ...):
    """已登录用户绑定钉钉"""

@router.delete("/me/bindDingtalk", response_model=UserInfo)
async def unbind_dingtalk(...):
    """解绑钉钉（需已设置密码）"""
```

#### 5.1.7 数据库变更

**无需 migration** — `User.external_ids` 已是 JSON 字段，直接存储钉钉标识：

```json
{
  "dingtalk_union_id": "xxxx",
  "dingtalk_open_id": "yyyy"
}
```

可考虑为 `external_ids->>'dingtalk_union_id'` 添加函数索引以加速查找：

```sql
CREATE INDEX ix_users_dingtalk_union_id
ON users ((external_ids->>'dingtalk_union_id'))
WHERE external_ids->>'dingtalk_union_id' IS NOT NULL;
```

### 5.2 前端改动 (soul-ui)

#### 5.2.1 引入钉钉登录 SDK

**`soul-ui/index.html`** 添加：

```html
<script src="https://g.alicdn.com/dingding/h5-dingtalk-login/0.21.0/ddlogin.js"></script>
```

或通过 npm 包 `dingtalk-jsapi` 引入（如有）。

#### 5.2.2 LoginView.vue 改造

```vue
<template>
  <div class="flex min-h-screen items-center justify-center bg-gray-100">
    <NCard class="w-full max-w-md" title="SoulStore 登录">
      <!-- 切换 Tab: 账号密码 / 钉钉扫码 -->
      <NTabs v-model:value="loginTab" type="line">
        <NTabPane name="password" tab="账号密码">
          <!-- 现有表单 -->
        </NTabPane>
        <NTabPane name="dingtalk" tab="钉钉扫码">
          <div id="dingtalk-qr-container" class="flex justify-center py-4" />
          <p class="text-center text-gray-400 text-sm">
            请使用钉钉 App 扫描二维码登录
          </p>
        </NTabPane>
      </NTabs>
    </NCard>
  </div>
</template>

<script setup lang="ts">
// 切换到钉钉 tab 时初始化扫码组件
watch(loginTab, (val) => {
  if (val === 'dingtalk') {
    nextTick(() => initDingtalkQR())
  }
})

function initDingtalkQR() {
  window.DTFrameLogin(
    { id: 'dingtalk-qr-container', width: 300, height: 300 },
    {
      redirect_uri: encodeURIComponent(DINGTALK_REDIRECT_URI),
      client_id: DINGTALK_APP_KEY,
      scope: 'openid',
      response_type: 'code',
      state: 'soulstore',
      prompt: 'consent',
    },
    async (loginResult: { redirectUrl: string; authCode: string; state: string }) => {
      // authCode 回调 → 调用后端
      await auth.loginWithDingtalk(loginResult.authCode)
      message.success('登录成功')
      router.replace(redirect)
    },
    (errorMsg: string) => {
      message.error('钉钉登录失败: ' + errorMsg)
    }
  )
}
</script>
```

#### 5.2.3 API & Store 扩展

**`soul-ui/src/api/auth.ts`** 新增：

```typescript
export function dingtalkLogin(authCode: string) {
  return post<TokenResponse>('/auth/dingtalk', { auth_code: authCode })
}
```

**`soul-ui/src/stores/auth.ts`** 新增：

```typescript
async function loginWithDingtalk(authCode: string) {
  await dingtalkLogin(authCode)
  await loadUser()
}
```

#### 5.2.4 前端配置传递

钉钉 AppKey 和 redirect_uri 需传递到前端。两种方式：

- **方案 A（推荐）**: 后端新增 `GET /api/v1/auth/dingtalk/config` 返回公开配置
  ```json
  { "app_key": "xxx", "redirect_uri": "https://..." }
  ```
- **方案 B**: 前端环境变量 `VITE_DINGTALK_APP_KEY`, `VITE_DINGTALK_REDIRECT_URI`

推荐方案 A，统一由后端管理配置，前端启动时请求一次即可。

#### 5.2.5 个人设置页面

新增"第三方账号"区域，显示钉钉绑定状态，提供绑定/解绑按钮。

---

## 6. 安全考量

| 风险 | 措施 |
|------|------|
| authCode 重放攻击 | 钉钉 authCode 5 分钟有效且只能使用一次（平台侧保证） |
| AppSecret 泄露 | 仅存后端环境变量，永不传前端 |
| CSRF | `state` 参数校验（前端生成随机值，后端/前端回调时比对） |
| 自动注册滥用 | 可配置开关 `dingtalk_auto_register: bool = True`，关闭后未绑定用户扫码会提示"请联系管理员" |
| 无密码用户风险 | `password_hash` 为空时禁止密码登录；解绑钉钉前必须先设置密码 |
| redirect_uri 劫持 | 后端校验 redirect_uri 必须与配置一致 |

---

## 7. 配置项汇总

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `SOULSTORE_DINGTALK_APP_KEY` | `""` | 钉钉应用 AppKey |
| `SOULSTORE_DINGTALK_APP_SECRET` | `""` | 钉钉应用 AppSecret |
| `SOULSTORE_DINGTALK_REDIRECT_URI` | `""` | 授权回调 URI |
| `SOULSTORE_DINGTALK_AUTO_REGISTER` | `true` | 是否允许扫码自动注册 |

> 当 `DINGTALK_APP_KEY` 为空时，前端隐藏钉钉扫码入口，后端 `/auth/dingtalk` 返回 501。

---

## 8. 改动文件清单

### 后端 (soulstore-core)

| 文件 | 操作 | 说明 |
|------|------|------|
| `app/config.py` | 修改 | 新增 4 个钉钉配置字段 |
| `app/schemas/auth.py` | 修改 | 新增 `DingtalkLoginRequest`, `DingtalkBindRequest` |
| `app/services/dingtalk_service.py` | **新建** | 钉钉 API 调用封装 |
| `app/services/user_service.py` | 修改 | 新增 `find_user_by_external_id`, `create_user_from_dingtalk` |
| `app/services/auth_service.py` | 修改 | 新增 `login_with_dingtalk` 组合逻辑 |
| `app/api/auth.py` | 修改 | 替换 `/dingtalk` 占位路由，新增 `/dingtalk/config` |
| `app/api/users.py` | 修改 | 新增 `/me/bindDingtalk` 绑定/解绑 |
| `tests/test_dingtalk.py` | **新建** | 钉钉登录单元测试（mock 钉钉 API） |

### 前端 (soul-ui)

| 文件 | 操作 | 说明 |
|------|------|------|
| `index.html` | 修改 | 引入钉钉登录 JS SDK |
| `src/views/auth/LoginView.vue` | 修改 | 新增钉钉扫码 Tab |
| `src/api/auth.ts` | 修改 | 新增 `dingtalkLogin()`, `getDingtalkConfig()` |
| `src/stores/auth.ts` | 修改 | 新增 `loginWithDingtalk()` |
| `src/types/index.ts` | 修改 | 新增 `DingtalkConfig` 类型 |
| `src/views/settings/` | 修改 | 个人设置页新增钉钉绑定区域 |

### 数据库

| 变更 | 说明 |
|------|------|
| 无 schema 变更 | 复用 `users.external_ids` JSON 字段 |
| 可选索引 | `ix_users_dingtalk_union_id` 函数索引 |

---

## 9. 依赖新增

### 后端
- `httpx` — 异步 HTTP 客户端（调用钉钉 API）。项目已有此依赖则无需新增。

### 前端
- 钉钉登录 JS SDK（CDN 引入，无 npm 包依赖）

---

## 10. 测试策略

1. **单元测试**: mock 钉钉 API 响应，测试 `exchange_auth_code` / `get_user_info` / 用户创建/查找逻辑
2. **集成测试**: mock httpx，测试 `POST /auth/dingtalk` 端到端流程（新用户自动注册 + 已有用户登录）
3. **手动测试**: 需真实钉钉企业应用 + 测试账号，验证扫码全流程
4. **边界场景**:
   - authCode 无效/过期 → 返回 401
   - 钉钉 API 超时 → 返回 502
   - `dingtalk_auto_register=false` 且用户不存在 → 返回 403
   - 同一 unionId 重复扫码 → 直接登录（幂等）
   - 已绑定的 unionId 被另一个用户尝试绑定 → 返回 409

---

## 11. 实施阶段

| 阶段 | 内容 | 预估工作量 |
|------|------|-----------|
| **Phase 1** | 核心扫码登录（F1）：后端 API + 前端扫码组件 + 自动注册 | 后端 4h + 前端 3h |
| **Phase 2** | 账号绑定/解绑（F2）：个人设置页面 + 绑定/解绑 API | 后端 2h + 前端 2h |
| **Phase 3** | 组织关联（F3）：企业 Token + 部门同步（可选） | 后端 4h + 前端 2h |

---

## 12. 参考资料

- [钉钉开放平台 — 扫码登录第三方网站](https://open.dingtalk.com/document/orgapp/scan-qr-code-to-log-on-to-third-party-websites)
- [钉钉 SSO 概述](https://open.dingtalk.com/document/orgapp/sso-overview)
- [钉钉 OAuth2.0 鉴权](https://open.dingtalk.com/document/connector/oauth2-authentication)
- [新版 API 实现钉钉扫码登录 (CSDN)](https://blog.csdn.net/weixin_43260238/article/details/126855205)
- [钉钉扫码登录对接 NodeJS (腾讯云)](https://cloud.tencent.com/developer/article/2390483)

---

## 13. 多供应商 SSO 扩展方案（飞书 / 企业微信等）

当前钉钉实现是「直接编码」模式。若后续接入飞书、企业微信等，需要将 SSO 逻辑抽象为**供应商（Provider）模式**，避免每加一个供应商就复制一套代码。

### 13.1 核心抽象：OAuthProvider 协议

```python
# app/services/oauth/base.py
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class OAuthUserInfo:
    """各供应商统一的用户信息结构。"""
    provider: str          # "dingtalk" | "feishu" | "wecom"
    union_id: str          # 供应商侧唯一标识
    open_id: str           # 应用内标识
    nick: str
    avatar: str | None = None
    email: str | None = None
    mobile: str | None = None

class OAuthProvider(ABC):
    """第三方 OAuth 登录供应商接口。"""

    @property
    @abstractmethod
    def name(self) -> str:
        """供应商标识，如 "dingtalk", "feishu"。"""

    @abstractmethod
    def is_configured(self) -> bool:
        """是否已配置（app_key/secret 非空）。"""

    @abstractmethod
    def get_client_config(self) -> dict:
        """返回前端初始化扫码组件所需的公开参数（不含 secret）。"""

    @abstractmethod
    async def exchange_code(self, auth_code: str) -> str:
        """authCode → 供应商 accessToken。"""

    @abstractmethod
    async def get_user_info(self, access_token: str) -> OAuthUserInfo:
        """accessToken → 统一用户信息。"""
```

### 13.2 各供应商实现

```
app/services/oauth/
├── base.py              # OAuthProvider 抽象 + OAuthUserInfo
├── dingtalk.py           # 钉钉实现（从现有 dingtalk_service.py 迁移）
├── feishu.py             # 飞书实现
├── wecom.py              # 企业微信实现（未来）
└── registry.py           # 供应商注册表
```

**飞书实现要点** — 与钉钉的差异对比：

| 维度 | 钉钉 | 飞书 |
|------|------|------|
| 换 Token URL | `api.dingtalk.com/v1.0/oauth2/userAccessToken` | `open.feishu.cn/open-apis/authen/v1/oidc/access_token` |
| 用户信息 URL | `api.dingtalk.com/v1.0/contact/users/me` | `open.feishu.cn/open-apis/authen/v1/user_info` |
| Token 传递方式 | 自定义 Header `x-acs-dingtalk-access-token` | 标准 `Authorization: Bearer` |
| 前端扫码 SDK | `DTFrameLogin` (专有 JS) | 标准 OAuth2 redirect 或 飞书 JS SDK |
| 唯一标识字段 | `unionId` | `union_id` |
| 换 Token 需 app_access_token | 否，直接用 clientId/Secret | 是，先获取 app_access_token，再用它换 user_access_token |

```python
# app/services/oauth/feishu.py （示意）
class FeishuProvider(OAuthProvider):
    name = "feishu"

    def is_configured(self) -> bool:
        return bool(settings.feishu_app_id and settings.feishu_app_secret)

    async def exchange_code(self, auth_code: str) -> str:
        # 1. 先获取 app_access_token
        app_token = await self._get_app_access_token()
        # 2. 用 app_access_token + code 换 user_access_token
        resp = await httpx_client.post(
            "https://open.feishu.cn/open-apis/authen/v1/oidc/access_token",
            headers={"Authorization": f"Bearer {app_token}"},
            json={"grant_type": "authorization_code", "code": auth_code},
        )
        return resp.json()["data"]["access_token"]

    async def get_user_info(self, access_token: str) -> OAuthUserInfo:
        resp = await httpx_client.get(
            "https://open.feishu.cn/open-apis/authen/v1/user_info",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        data = resp.json()["data"]
        return OAuthUserInfo(
            provider="feishu",
            union_id=data["union_id"],
            open_id=data["open_id"],
            nick=data.get("name", ""),
            avatar=data.get("avatar_url"),
            email=data.get("email"),
            mobile=data.get("mobile"),
        )
```

### 13.3 供应商注册表

```python
# app/services/oauth/registry.py
from app.services.oauth.dingtalk import DingtalkProvider
from app.services.oauth.feishu import FeishuProvider

_PROVIDERS: dict[str, OAuthProvider] = {}

def _init():
    for cls in [DingtalkProvider, FeishuProvider]:
        p = cls()
        if p.is_configured():
            _PROVIDERS[p.name] = p

def get_provider(name: str) -> OAuthProvider | None:
    if not _PROVIDERS:
        _init()
    return _PROVIDERS.get(name)

def get_all_providers() -> list[OAuthProvider]:
    if not _PROVIDERS:
        _init()
    return list(_PROVIDERS.values())
```

### 13.4 统一路由设计

当前路由按供应商硬编码（`/auth/dingtalk`）。引入多供应商后，改为**路径参数**模式：

```
GET    /api/v1/auth/sso/providers            → 列出所有已启用供应商
GET    /api/v1/auth/sso/{provider}/config     → 某供应商的前端公开配置
POST   /api/v1/auth/sso/{provider}            → 用 authCode 登录
POST   /api/v1/auth/sso/{provider}/bind       → 绑定
DELETE /api/v1/auth/sso/{provider}/bind       → 解绑
```

**保持向后兼容**：原有 `/auth/dingtalk` 路由保留为别名，内部转发到 `/auth/sso/dingtalk`。

```python
# app/api/auth_sso.py
@router.post("/sso/{provider}", response_model=TokenResponse)
async def sso_login(provider: str, body: SSOLoginRequest, db = Depends(get_db)):
    p = get_provider(provider)
    if not p:
        raise HTTPException(404, f"SSO provider '{provider}' not found or not configured")
    access_token = await p.exchange_code(body.auth_code)
    user_info = await p.get_user_info(access_token)
    user = await find_or_create_by_oauth(db, user_info)
    return issue_jwt(user)
```

### 13.5 用户模型 `external_ids` 扩展

`User.external_ids` 已是 JSON 字段，天然支持多供应商。约定 key 格式 `{provider}_union_id`：

```json
{
  "dingtalk_union_id": "xxx",
  "dingtalk_open_id": "yyy",
  "feishu_union_id": "zzz",
  "feishu_open_id": "www"
}
```

统一查找方法：

```python
async def find_user_by_oauth(db, provider: str, union_id: str) -> User | None:
    key = f"{provider}_union_id"
    result = await db.execute(
        select(User).where(text(f"external_ids->>'{key}' = :uid")).params(uid=union_id)
    )
    return result.scalar_one_or_none()
```

### 13.6 前端扩展

前端登录页从 `/api/v1/auth/sso/providers` 获取已启用的供应商列表，动态渲染 Tab：

```typescript
// 启动时获取
const providers = await getSSOProviders()
// → [{ name: "dingtalk", label: "钉钉扫码" }, { name: "feishu", label: "飞书扫码" }]
```

每个供应商对应一个前端组件（扫码方式不同）：

```
src/components/sso/
├── DingtalkQR.vue     # DTFrameLogin
├── FeishuQR.vue       # 飞书 JS SDK 或 OAuth redirect
└── SSOPanel.vue       # 根据 provider.name 动态加载对应组件
```

LoginView 改为动态渲染：

```vue
<NTabs v-model:value="loginTab">
  <NTabPane name="password" tab="账号密码">...</NTabPane>
  <NTabPane v-for="p in providers" :key="p.name" :name="p.name" :tab="p.label">
    <SSOPanel :provider="p" @success="onSSOSuccess" />
  </NTabPane>
</NTabs>
```

### 13.7 配置扩展

```python
# app/config.py — 飞书配置
feishu_app_id: str = ""
feishu_app_secret: str = ""
feishu_redirect_uri: str = ""
feishu_auto_register: bool = True
```

环境变量：`SOULSTORE_FEISHU_APP_ID`, `SOULSTORE_FEISHU_APP_SECRET`, `SOULSTORE_FEISHU_REDIRECT_URI`

### 13.8 迁移路径

从当前钉钉直接编码到多供应商模式的演进路径：

| 阶段 | 做什么 | 影响 |
|------|--------|------|
| **当前** | 钉钉已实现，直接编码 | 无需改动，已能工作 |
| **加飞书时** | 抽象 OAuthProvider + registry，钉钉代码迁入 `oauth/dingtalk.py`，新建 `oauth/feishu.py` | 重构一次，路由保持兼容 |
| **更多供应商** | 只需新增 `oauth/xxx.py` + 配置项 + 前端组件 | 纯增量，无需改已有代码 |

> **原则：在第二个供应商到来时再做抽象，不过早设计。** 当前钉钉的直接编码方式足够清晰，待飞书需求确认后再执行重构，避免 YAGNI。
