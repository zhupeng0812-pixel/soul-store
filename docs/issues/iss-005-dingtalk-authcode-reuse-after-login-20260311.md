# ISS-005：钉钉扫码登录成功后弹出授权码无效错误

> 状态：**已修复**
> 发现日期：2026-03-11
> 修复日期：2026-03-11
> 影响范围：所有使用钉钉扫码登录的用户
> 修复 commit：1246a44
> 关联历史：ceeebf3（首次修复，未彻底解决）

---

## 一、问题描述

普通用户钉钉扫码登录成功后，进入个人中心页面时弹出错误提示：

> 钉钉授权码无效或已过期: {"requestid":"...","code":"invalidParameter.authCode.notFound","message":"不合法的..."}

随后被重定向回登录页。

**复现路径**：

1. 访问 `/login`，切换到钉钉扫码 Tab
2. 使用钉钉 App 扫描二维码
3. 登录成功，短暂看到"登录成功"提示
4. 随即弹出"钉钉授权码无效或已过期"错误
5. 被重定向回 `/login`

## 二、根因分析

### DTFrameLogin 回调与页面重载的竞争

DingTalk `DTFrameLogin` SDK 的工作方式：
1. 在 iframe 中渲染二维码
2. 用户扫码后，DingTalk 将 iframe 重定向到 `redirect_uri?authCode=XXX&state=YYY`
3. SDK 拦截 iframe 重定向，调用 success callback 传回 `authCode`

**竞争条件**：SDK 的 success callback 触发后，iframe 重定向有时会"泄漏"到父页面（`window.top.location`），导致整个页面重载到 `/login?authCode=XXX&state=YYY`。

### 时序分析

```
DTFrameLogin callback 触发
  → completeDingtalkLogin(authCode)
    → await auth.loginWithDingtalk(authCode)  ← 后端消费 authCode，返回 token
    → dingtalkConsumedCode = authCode          ← 仅存在组件内存中
    → router.replace(redirect)                 ← 开始导航
                                                  ↕ 竞争
iframe 重定向泄漏到父帧
  → 整页重载 /login?authCode=XXX
    → LoginView 重新挂载（组件状态丢失）
      → handleDingtalkCallback() 发现 URL 中有 authCode
        → completeDingtalkLogin(同一个 authCode)
          → 后端: authCode 已被消费 → 返回错误
            → "钉钉授权码无效或已过期"
```

### 首次修复（ceeebf3）为何不彻底

commit `ceeebf3` 添加了：
- `dingtalkConsumedCode` / `dingtalkProcessingCode` 组件级去重
- `invalidParameter.authCode.notFound` 静默处理

**不彻底的原因**：这些状态都在 Vue 组件的 `ref()` 中，页面重载后组件重新挂载，状态全部丢失，去重逻辑失效。

## 三、修复方案

三层防御，覆盖所有场景：

### 1. URL 立即清理

`handleDingtalkCallback()` 入口处立即剥离 `authCode`/`state` 参数：

```typescript
if (route.query.authCode || route.query.code || route.query.state) {
  await router.replace({ path: route.path, query: cleanQuery })
}
```

即使页面重载，URL 中也不会残留 authCode。

### 2. sessionStorage 持久化去重

用 `sessionStorage` 记录已消费的 authCode（跨页面重载存活，Tab 关闭后自动清除）：

```typescript
const CONSUMED_CODE_KEY = 'soul_dingtalk_consumed_code'

function isAuthCodeConsumed(code: string): boolean {
  if (dingtalkConsumedCode.value === code || dingtalkProcessingCode.value === code) return true
  try { return sessionStorage.getItem(CONSUMED_CODE_KEY) === code } catch { return false }
}

function markAuthCodeConsumed(code: string) {
  dingtalkConsumedCode.value = code
  try { sessionStorage.setItem(CONSUMED_CODE_KEY, code) } catch {}
}
```

### 3. 已认证静默恢复

- 进入 callback 处理前，先检查 `ensureAccessToken()`，已登录则直接跳转
- 捕获 `authCode.notFound` 错误时，检查是否持有有效 token，有则静默跳转而非报错

## 四、修复文件

| 文件 | 变更 |
|---|---|
| `soul-ui/src/views/auth/LoginView.vue` | 添加 sessionStorage 去重、URL 清理、已认证短路逻辑 |

## 五、验证

- 钉钉扫码登录成功后直接进入目标页面，无错误弹窗
- 登录后刷新页面不会重触发 authCode 处理
- 管理员和普通用户均正常
