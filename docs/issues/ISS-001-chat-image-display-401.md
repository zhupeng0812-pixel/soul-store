# ISS-001：聊天气泡图片无法显示

> 状态：**已修复（二次修复）**
> 发现日期：2026-03-04
> 修复日期：2026-03-04
> 影响版本：Phase-7 Sprint-2 初始实现
> 修复版本：Phase-7 Sprint-5 收尾期间
> 二次修复：2026-03-04（SSH proxy 数据丢失问题）

---

## 一、问题描述

用户在聊天界面上传图片后发送，消息气泡中图片区域空白（无法渲染），仅显示文件名文本。

**复现路径**：

1. 进入聊天页面（`/chat/:instanceId`）
2. 粘贴图片 / 点击 📎 上传图片
3. 发送消息
4. 消息气泡中图片不显示，只有文件名

**DOM 表现**：

```html
<!-- 气泡内预期渲染图片，实际只显示了文字内容 -->
<div class="... bg-blue-500 text-white">
  tell me what is in this image mascot-no-bg.png 2026/03/04 10:07
</div>
```

---

## 二、根本原因（双层问题）

本 issue 实际包含两层问题，第一层修复后暴露第二层。

### 问题层 1：`<img src>` 不携带 `Authorization` Header

**原始代码**（`soul-ui/src/components/chat/ChatFileCard.vue`）：

```typescript
// 直接用 REST API URL 作为 <img> 的 src
const imageUrl = computed(() => {
  const base = apiClient.defaults.baseURL || ''
  return `${base}/api/v1/openclaw/${instanceId}/files/${attachment.path}`
})
```

```html
<img :src="imageUrl" :alt="attachment.name" />
```

### 原因链路

```
<img src="http://127.0.0.1:8000/api/v1/openclaw/{id}/files/uploads/xxx.png">
        ↓
  浏览器发起 GET 请求（裸 HTTP，不携带任何自定义 Header）
        ↓
  FastAPI 端点：GET /openclaw/{id}/files/{path}
  → current_user: User = Depends(get_current_user)  ← 强制鉴权
        ↓
  请求头中无 Authorization → 返回 HTTP 401 Unauthorized
        ↓
  浏览器无法加载图片 → img 破损 / 空白
```

### 涉及后端端点

**`soulstore-core/app/api/openclaw_files.py`**：

```python
@router.get("/{instance_id}/files/{path:path}")
async def get_instance_files(
    instance_id: uuid.UUID,
    path: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),  # ← 必须鉴权
):
    ...
```

所有文件（含图片）的读取接口均需 Bearer Token，这是正确的安全设计。问题出在前端的渲染方式。

### 问题层 2：SSH proxy `read()` + `write_eof()` 导致响应 body 丢失

第一层修复（Blob URL）落地后，前端改用 `fetch()` 携带 Authorization Header 请求图片。鉴权通过了（HTTP 200），但返回的 body 为空（`blob.size === 0`）。

**涉及后端**：`soulstore-core/app/services/ssh_service.py` → `proxy_file_request()`

```python
# 原始代码（有两个缺陷）
writer.write(request_bytes)
writer.write_eof()                                              # ← 缺陷 1
raw_response = await asyncio.wait_for(reader.read(16 * 1024 * 1024), timeout=30)  # ← 缺陷 2
```

**缺陷 1：`write_eof()` 导致 sidecar 提前关闭连接**

SSH channel 上调用 `write_eof()` 会发送 `SSH_MSG_CHANNEL_EOF`，某些 HTTP 服务器收到 EOF 后认为连接已完全关闭，会在发送响应之前（或发送 header 后、body 之前）提前断开。对于 HTTP/1.0 协议，服务端通过 `Content-Length` 就能判断请求结束，不需要 EOF 信号。

**缺陷 2：`read(16MB)` 只返回首批到达的数据**

`asyncssh.SSHReader.read(n)` 的语义是"读取**最多** n 字节"——当 SSH channel 缓冲区中只有 HTTP 响应头（约 200 字节）而图片 body 尚未到达时，`read(16MB)` 会立即返回仅包含 header 的数据。后续的 `split("\r\n\r\n")` 解析得到空 body。

**完整故障链路**：

```
前端 fetch(url, {Authorization})
  ↓
FastAPI → proxy_file_request() → SSH direct-tcpip → sidecar:8081
  ↓
writer.write(HTTP/1.0 GET ...) + writer.write_eof()
  ↓
sidecar 收到请求 + EOF
  ↓
sidecar 返回 HTTP 200 + headers，body 可能未发完就被 EOF 打断
  ↓
reader.read(16MB) 只读到 headers（~200B），body 为空
  ↓
FastAPI 返回 Response(content=b"", media_type="image/png", status_code=200)
  ↓
前端收到 200 + image/png + 0 字节 → blob.size === 0 → "Empty blob"
```

---

## 三、修复方案

### 修复 1（前端）：Blob URL + content-type 校验 + @error 兜底

**文件**：`soul-ui/src/components/chat/ChatFileCard.vue`

**思路**：不再将 API URL 直接赋给 `<img src>`，改为在组件挂载时用 `fetch` 手动携带 `Authorization` Header 下载图片数据，转换为 `blob:` URL，再赋给 `<img src>`。

```typescript
const blobUrl = ref<string | null>(null)
const imageLoading = ref(false)
const imageError = ref(false)

async function fetchBlobUrl() {
  imageLoading.value = true
  imageError.value = false
  try {
    const response = await fetch(buildFileUrl(), {
      headers: {
        Authorization: apiClient.defaults.headers.common['Authorization'] || '',
      },
    })
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    const blob = await response.blob()
    blobUrl.value = URL.createObjectURL(blob)
  } catch {
    imageError.value = true
  } finally {
    imageLoading.value = false
  }
}

onMounted(() => {
  if (isImage.value) fetchBlobUrl()
})

onUnmounted(() => {
  if (blobUrl.value) {
    URL.revokeObjectURL(blobUrl.value)  // 释放内存
    blobUrl.value = null
  }
})
```

**三态 UI**：

| 状态 | 显示内容 |
|------|---------|
| 加载中（`imageLoading = true`） | 灰色占位块 + "加载中…" |
| 加载失败（`imageError = true`） | 错误提示 + 点击重试 |
| 加载成功（`blobUrl != null`） | 正常显示图片 |

**关键特性**：
- `onUnmounted` 时调用 `URL.revokeObjectURL()` 防止内存泄漏
- 加载失败时提供点击重试（重新调用 `fetchBlobUrl()`）
- 复用已有 `downloadFile()` 的 fetch 鉴权逻辑，代码内聚
- 校验响应 `content-type` 是否为 `image/*`，非图片类型直接进入错误状态
- `<img>` 标签添加 `@error="onImgError"` 兜底：blob 数据无法渲染时也能正确切换到错误 UI

### 修复 2（后端）：SSH proxy 分块循环读取 + 移除 write_eof()

**文件**：`soulstore-core/app/services/ssh_service.py` → `proxy_file_request()`

```python
writer.write(request_bytes)
# 不调用 write_eof()：HTTP/1.0 服务端根据 Content-Length 判断请求结束

# 分块循环读取直到 EOF
chunks: list[bytes] = []
try:
    async with asyncio.timeout(30):
        while True:
            chunk = await reader.read(65536)
            if not chunk:
                break
            chunks.append(chunk)
except TimeoutError:
    if not chunks:
        raise HTTPException(status_code=503, detail="soul-agent request timed out")
raw_response = b"".join(chunks)
```

**修复要点**：

| 原始代码 | 修复后 | 原因 |
|---------|-------|------|
| `writer.write_eof()` | 移除 | 避免 SSH EOF 导致 sidecar 提前关闭连接 |
| `reader.read(16MB)` 单次读取 | `while` 循环分块读取至 EOF | 确保所有 TCP 分包数据都被收集 |
| `asyncio.wait_for(..., timeout=30)` | `asyncio.timeout(30)` 包裹循环 | 30s 总超时，已收集到部分数据时不丢弃 |

### 修复 3（前端 CSS）：防止 `<img>` 被行高压扁

```html
<img class="block max-w-[240px] max-h-[180px] w-auto h-auto rounded-lg cursor-pointer" />
```

`display: block` 防止被父级 `text-sm` 的 `line-height` 压扁到 20px；`w-auto h-auto` 保持原始宽高比。

---

## 四、测试变更

**文件**：`soul-ui/src/components/__tests__/ChatFileCard.spec.ts`

新增/修改 3 个测试用例：

| 测试用例 | 验证内容 |
|---------|---------|
| `fetches image with Authorization header and renders via blob URL` | fetch 携带 Token，`<img src>` 为 blob URL |
| `shows loading placeholder while fetching image` | 加载中状态显示占位块 |
| `shows error placeholder when fetch fails` | 网络失败显示错误提示 |
| `shows error when server returns non-image content-type` | content-type 校验拦截非图片响应 |

测试结果：**53/53 通过**（原 9 项 → 12 项，新增 3 项）。

---

## 五、为何不选择其他方案

| 方案 | 描述 | 未选原因 |
|------|------|---------|
| **方案 B：Token in Query** | 后端支持 `?token=xxx` 跳过 Header 鉴权 | Token 暴露在 URL / 浏览器历史 / 服务器日志中，存在安全风险；需改后端 |
| **方案 C：Intersection Observer + 全局缓存** | 滚入视口时才 fetch，全局 Map 缓存 blob URL | 实现复杂，当前规模无必要；可作为后续优化 |

---

## 六、未来优化建议

### 建议 1：全局 Blob URL 缓存（方案 C 升级）

当对话消息很多（50+ 条含图片）时，每个 `ChatFileCard` 组件挂载都会独立 fetch 一次，同一张图片重复上传后会重复请求。

**建议**：在 `composables/` 目录建立全局 `useImageBlobCache` composable：

```typescript
// composables/useImageBlobCache.ts
const cache = new Map<string, string>() // path → blobUrl

export function useImageBlobCache() {
  async function getBlobUrl(path: string, fetchFn: () => Promise<Blob>): Promise<string> {
    if (cache.has(path)) return cache.get(path)!
    const blob = await fetchFn()
    const url = URL.createObjectURL(blob)
    cache.set(path, url)
    return url
  }
  return { getBlobUrl }
}
```

### 建议 2：Intersection Observer 懒加载

对于长对话，大量图片不在视口内时不需要立即加载。在 `ChatFileCard` 中用 `IntersectionObserver` 监控可见性，只有气泡滚入视口时才触发 `fetchBlobUrl()`。

### 建议 3：图片压缩预览 + 原图按需加载

后端在接收上传图片时，可生成一份缩略图（如 `uploads/thumb_xxx.png`，尺寸 400px 以内），前端 `<img>` 优先加载缩略图，点击后再 fetch 原图下载。可大幅减少聊天记录滚动时的带宽消耗。

### 建议 4：Service Worker 拦截注入 Token（长期）

通过 Service Worker 拦截对 `/api/v1/openclaw/*/files/*` 的请求，自动从 localStorage 读取 token 并注入 Authorization Header。这样可以恢复 `<img src>` 的直接使用，无需 Blob URL 转换。但实现复杂，且需要处理 token 刷新同步问题，不推荐短期内实施。

---

## 七、相关文件

| 文件 | 变更类型 | 说明 |
|------|---------|------|
| `soul-ui/src/components/chat/ChatFileCard.vue` | 修复 | Blob URL + content-type 校验 + @error 兜底 + CSS block 防压扁 |
| `soul-ui/src/components/__tests__/ChatFileCard.spec.ts` | 修复 | 新增 fetch mock（含 headers.get）+ 4 个新测试 |
| `soulstore-core/app/services/ssh_service.py` | 修复 | SSH proxy 移除 write_eof() + 改用分块循环读取 |

---

## 八、修复时间线

| 时间 | 动作 | 效果 |
|------|------|------|
| 第 1 次修复 | 前端改用 Blob URL + Authorization fetch | 解决 401 鉴权问题，但发现 body 为空 |
| 第 2 次修复 | 前端 CSS `block w-auto h-auto` | 解决图片被行高压扁到 20px 的问题 |
| 第 3 次修复 | 前端 content-type 校验 + `<img @error>` 兜底 | 增强错误诊断和用户体验 |
| 第 4 次修复 | 后端 SSH proxy 移除 `write_eof()` + 分块读取 | **根本修复**：解决图片数据在 SSH channel 传输中丢失的问题 |

---

*Issue 记录时间：2026-03-04*
*最后更新：2026-03-04（二次修复完成）*
*记录人：AI Assistant*
