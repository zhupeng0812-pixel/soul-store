# 钉钉 SSO 扫码登录接入 — 已迁移

> 文档状态: superseded
> 迁移日期: 2026-03-10

本文档原为钉钉扫码登录草案，现已收敛到正式需求与计划中：

1. 需求：[docs/requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md](../../requirements/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-requirement.md)
2. 计划：[docs/plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md](../../plans/rls11/rls11-004-dingtalk-enterprise-identity-and-directory-sync-plan-v1.md)

本草案不再作为当前有效需求依据。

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
