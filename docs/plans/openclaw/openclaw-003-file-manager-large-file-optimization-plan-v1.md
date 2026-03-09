# OpenClaw 文件管理器 - 大文件预览性能优化方案

**文档编号**：openclaw-003  
**版本**：v1.1  
**日期**：2026-03-09  
**状态**：阶段一 ✅ 已完成 · 阶段二 ✅ 已完成 · 阶段三前端部分 ✅ 已完成

---

## 一、问题背景

在 OpenClaw 文件管理器（`OpenClawFileManager.vue`）中，用户点击文件树中的任意文件时，组件会立即调用 `getOpenClawFile` 以 `responseType: 'text'` 将文件全量下载并绑定到 `NInput textarea`。

针对大文件（如 10MB 的 `.pdf`），此行为会触发以下三个连锁问题：

| 问题 | 表现 | 根因 |
|------|------|------|
| 加载时间长 | 点击文件后长时间等待，无任何进度反馈 | 全量下载，无进度回调 |
| 窗口无响应 | 下载完成后页面短暂或长时间卡死 | Vue 响应式系统将 10MB 字符串绑定到 `textarea` DOM，主线程长时间占用 |
| 预览内容错误 | PDF / 图片等二进制文件显示为乱码 | 所有文件统一以 `text` 类型加载，不区分文件类型 |

---

## 二、根因分析

### 2.1 `loadFileContent` 无类型判断

```typescript
// 优化前：所有文件一律走文本加载
const content = await getOpenClawFile(props.instanceId, node.path)
fileContent.value = content   // ← 10MB PDF 变成乱码字符串塞进 textarea
```

### 2.2 `getOpenClawFile` 无进度回调

```typescript
// 优化前：普通 GET，无 onDownloadProgress
const { data } = await apiClient.get<string>(url, { responseType: 'text' })
```

用户看到的是一个没有进度的旋转图标，直到请求完成才更新 DOM，期间无任何感知。

### 2.3 `NInput textarea` 不适合渲染大文本

`NInput` 是全量 DOM 渲染，将 10MB 字符串一次性交给 Vue 响应式系统，会导致：
- 字符串 diff 计算耗时
- 浏览器单帧渲染时间超过 100ms，触发掉帧
- 严重时出现"页面无响应"提示

---

## 三、优化方案与实施情况

### ✅ 阶段一：文件类型识别 + 大小守卫 + 进度展示

**解决问题**：PDF 乱码、无进度、二进制文件导致窗口卡死

#### 文件类型分类

| 类型 | 扩展名示例 | 处理策略 |
|------|-----------|----------|
| `text` | `.txt` `.md` `.json` `.py` `.sh` 等 | 文本方式加载，`NInput` 展示 |
| `image` | `.png` `.jpg` `.gif` `.webp` `.svg` 等 | Blob 加载，`<img>` 展示 |
| `pdf` | `.pdf` | Blob 加载，`<iframe>` 展示，浏览器 PDF 引擎渲染 |
| `binary` | `.zip` `.exe` `.tar` 等 | 不加载内容，展示文件信息 + 下载按钮 |

#### 大文本文件尺寸守卫

- 阈值：**2 MB**（依赖 `node.size`）
- 超过阈值不自动加载，显示警告卡片，用户可选择「加载预览」或「下载」

#### 实时下载进度条

- axios `onDownloadProgress` 回调 → `NProgress` 进度条，0-100% 实时展示
- 服务端未返回 `Content-Length` 时降级为旋转图标

#### PDF / 图片预览

```
getOpenClawFileBlob() + URL.createObjectURL()
  → <iframe> / <img>  → 浏览器原生渲染，零主线程阻塞
```

#### API 层改动

- `getOpenClawFile`：新增 `onProgress?: (percent: number) => void`
- 新增 `getOpenClawFileBlob`：以 `responseType: 'blob'` 下载，同样支持进度回调

---

### ✅ 阶段二：展示截断 + 分帧渲染

**解决问题**：文本文件（即使 < 2MB）绑定大字符串到 textarea 仍会卡顿

#### 展示截断（100 KB）

```typescript
const DISPLAY_TRUNCATION_LIMIT = 100 * 1024   // 100 KB

// 下载后：
fileFullContent.value = content               // 始终保留完整内容
if (content.length > DISPLAY_TRUNCATION_LIMIT) {
  fileContent.value = content.slice(0, DISPLAY_TRUNCATION_LIMIT)
  fileContentTruncated.value = true           // 触发提示条
} else {
  fileContent.value = content
}
```

- 只将前 100KB 绑定到 `NInput`，渲染速度提升 10-100×
- 顶部显示**琥珀色提示条**：`仅显示前 100 KB，完整文件 X MB，编辑前请先加载全部内容`
- 提示条提供「显示全部」和「下载」两个按钮
- **截断状态下禁用编辑按钮**，防止用户只保存截断部分

#### 分帧渲染（`nextTick` 方案）

```typescript
// 文本内容赋值后，等 textarea DOM 真正渲染完成，再隐藏 spinner
fileContent.value = truncatedContent
await nextTick()   // ← Vue diff + DOM 更新在此完成
// finally: loadingContent = false → spinner 消失

// 效果：spinner 完整覆盖渲染过程，消除"内容出现但界面冻结"的用户感知
```

#### "显示全部"分帧渲染

```typescript
async function loadFullContent() {
  loadingFullContent.value = true
  fileContent.value = fileFullContent.value     // 全量赋值（可能较慢）
  await nextTick()                              // 等待 DOM 渲染完成
  fileContentTruncated.value = false            // 提示条消失
  loadingFullContent.value = false
}
```

---

### ✅ 阶段三（前端可行部分）：交互体验增强

**行数 / 字节展示**
- 内容区头部实时显示：`X 行 · Y KB/MB`
- 截断状态下显示完整文件的行数和大小（来自 `fileFullContent`）

**自动换行切换（`↵` 按钮）**
- 切换 `white-space: pre-wrap` / `white-space: pre`
- 对 `.log`、长 URL 文件特别实用，关闭时支持横向滚动

**复制到剪贴板（`⎘` 按钮）**
- 截断状态下复制**完整**内容（来自 `fileFullContent`）
- 使用 `navigator.clipboard.writeText()`，失败时提示错误

---

## 四、改动文件汇总

| 文件 | 改动类型 |
|------|----------|
| `soul-ui/src/api/openclaw.ts` | `getOpenClawFile` 增加 `onProgress`；新增 `getOpenClawFileBlob` |
| `soul-ui/src/components/OpenClawFileManager.vue` | 文件类型检测、大小守卫、进度条、分类预览、展示截断、分帧渲染、换行切换、复制按钮、行数展示 |

---

## 五、优化效果对比

| 场景 | 优化前 | 优化后 |
|------|--------|--------|
| 点击 10MB PDF | 全量下载文本 → 乱码 → 主线程卡死 | 进度条 → `<iframe>` 渲染，主线程不阻塞 |
| 点击 .zip / .exe | 同上 | 立即显示说明卡片，零网络请求 |
| 点击 5MB 文本（超过 2MB 守卫） | 无感知等待 → 渲染卡顿 | 警告卡片，用户主动确认后加载，截断至 100KB 展示 |
| 点击 500KB 文本 | 旋转图标 → 渲染卡顿 | 进度条 → spinner 覆盖渲染 → 100KB 截断展示，其余可按需加载 |
| 点击 50KB 文本 | 旋转图标（无进度） | 进度条（有进度）→ 全量展示，无截断 |
| 下载 PDF | 文件损坏（text 编码） | 正确的二进制 Blob 下载 |
| 查看长行日志 | 横向内容溢出，不可读 | 一键切换自动换行 |

---

## 六、已知限制

1. **"显示全部"后若内容 > 2MB 仍会有短暂渲染延迟**：`nextTick` 等待 Vue DOM 更新，但 2MB+ textarea 本身渲染就需要时间；已通过 spinner 遮盖减轻体验问题。

2. **服务端无 `Content-Length` 时无进度**：部分代理或流式响应不含此头，进度条降级为旋转图标，属正常降级。

3. **`<iframe>` PDF 预览依赖浏览器内置阅读器**：Safari 和部分旧版浏览器体验有差异。

4. **文本截断阈值（100KB）硬编码**：可后续提取为用户设置项。

---

## 七、下一步建议

以下优化需要**额外依赖或后端配合**，前端单独无法实现，按优先级排列：

### 高优先级

#### 7.1 后端支持 HTTP Range（分页加载）

- **收益**：对于 10MB 文本文件，前端只需请求前 50KB，彻底解决大文件下载耗时
- **实施**：soul-agent 文件 API 支持 `Range: bytes=0-51200` 请求头；前端传 `{ headers: { Range: 'bytes=0-51200' } }`，加载更多时追加请求
- **复杂度**：中（后端 1-2天，前端 0.5天）

#### 7.2 代码语法高亮

- **收益**：`.py` `.json` `.yaml` 等代码文件阅读体验大幅提升
- **实施**：引入 [CodeMirror 6](https://codemirror.net/) 或 [Monaco Editor](https://microsoft.github.io/monaco-editor/)，替换 `NInput textarea`；Monaco 自带虚拟滚动，可同时解决大文件渲染问题
- **复杂度**：高（Monaco bundle 约 2MB，需按需加载；CodeMirror 更轻量，约 200KB）
- **注意**：Monaco 本身就是虚拟化 + 分帧渲染的，引入后阶段二的手动优化可以大部分移除

### 中优先级

#### 7.3 虚拟滚动替代 textarea

- **收益**：对 > 5000 行文件，只渲染可见行，彻底解决大文本渲染卡顿
- **实施**：只读模式下，用 `naive-ui` 的 `NVirtualList` 配合 `<pre>` 逐行渲染；编辑模式保留 textarea
- **复杂度**：中

#### 7.4 Web Worker 处理 CPU 密集型任务

- **适用场景**：大 JSON 格式化、文件内容 diff、全文搜索
- **实施**：将处理逻辑移入 `worker.ts`，通过 `postMessage` 通信，主线程零阻塞
- **复杂度**：中（Vite 原生支持 `new Worker(new URL('./worker.ts', import.meta.url))`）

### 低优先级

#### 7.5 流式渲染（Streaming）

- **实施**：使用 Fetch Streams API + `ReadableStream` 逐块接收并追加文本，首字节可见时间（TTFB）极短
- **复杂度**：高（需放弃 axios，直接用 fetch + 手动处理 auth header）
- **建议**：等 Monaco Editor 引入后，此项优先级降低

#### 7.6 预览缓存

- **实施**：已加载的文件内容缓存到 `Map<path, content>`，切回已浏览文件时免重复下载
- **复杂度**：低（1 天前端开发）
- **注意**：需要有缓存失效机制（文件保存后清除对应缓存）
