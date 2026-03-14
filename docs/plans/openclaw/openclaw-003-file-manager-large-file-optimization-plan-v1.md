# OpenClaw 文件管理器 - 大文件预览性能优化方案

**文档编号**：openclaw-003  
**版本**：v2.0  
**日期**：2026-03-09  
**状态**：全部阶段已完成 ✅

---

## 一、问题背景

在 OpenClaw 文件管理器（`OpenClawFileManager.vue`）中，点击文件树中的任意文件时，组件会立即调用 `getOpenClawFile` 以 `responseType: 'text'` 将文件全量下载并绑定到 `NInput textarea`。

针对大文件（如 10MB 的 `.pdf`）触发三个连锁问题：

| 问题 | 表现 | 根因 |
|------|------|------|
| 加载时间长 | 无进度反馈 | 全量下载，无进度回调 |
| 窗口无响应 | 卡死 | Vue 响应式绑定 10MB 字符串到 textarea，主线程阻塞 |
| 预览内容错误 | PDF 乱码 | 所有文件统一文本加载，不区分类型 |

---

## 二、完整优化方案与实施状态

### ✅ 阶段一：文件类型识别 + 大小守卫 + 进度展示

**解决**：PDF 乱码、无进度、binary 文件卡死

| 优化 | 实施方式 |
|------|----------|
| 文件类型分类 | `text` / `image` / `pdf` / `binary`，按类型分支渲染 |
| PDF 预览 | `getOpenClawFileBlob()` + `<iframe blob:>`，浏览器原生 PDF 引擎渲染，零主线程阻塞 |
| 图片预览 | `<img blob:>` |
| Binary 文件 | 展示信息卡片 + 下载按钮，不请求内容 |
| 2MB 大文本守卫 | 超过 2MB 不自动加载，显示警告卡片，用户确认后才加载 |
| 实时进度条 | axios `onDownloadProgress` → `NProgress`，有 `Content-Length` 时展示 0-100% |

**API 层改动**：
- `getOpenClawFile`：新增 `onProgress` 回调参数  
- 新增 `getOpenClawFileBlob`：以 `responseType: 'blob'` 下载，同样支持进度

---

### ✅ 阶段二：展示截断 + 分帧渲染（已由阶段三 CM6 方案覆盖）

**历史背景**：在引入 CodeMirror 之前的过渡方案：
- 文本展示截断至 100KB，完整内容缓存在 `fileFullContent`
- `await nextTick()` 分帧渲染：spinner 覆盖 textarea DOM 渲染过程
- 截断状态下禁用编辑按钮

**引入 CM6 后的变化**：
- 截断阈值提升至 **10MB**（CM6 虚拟滚动，实际无需截断）
- `nextTick` 机制保留（等待 CM6 挂载完成后隐藏 spinner）
- 代码逻辑不变，只是阈值不再被触及

---

### ✅ 阶段三：CodeMirror 6 + Web Worker + 预览缓存

**解决**：大文本渲染卡顿、代码可读性差、重复加载浪费网络

#### 3.1 CodeMirror 6 编辑器（`CodeMirrorEditor.vue`）

取代 `NInput textarea`，作为所有文本文件的查看/编辑器：

| 特性 | 说明 |
|------|------|
| **虚拟滚动** | 只渲染可视区域行，支持百万行文件流畅滚动 |
| **语法高亮** | 14 种语言（见下表），按扩展名动态 import，不影响初始 bundle 体积 |
| **动态重配** | 只读/编辑、换行切换通过 `Compartment` 实现，无需重建 EditorState |
| **Expose API** | `getContent()` 供保存使用；`setContent()` 供取消编辑/加载全部使用 |

**支持的语言高亮**：

| 语言包 | 覆盖扩展名 |
|--------|-----------|
| `@codemirror/lang-javascript` | `.js` `.ts` `.jsx` `.tsx` `.vue` `.mjs` `.cjs` |
| `@codemirror/lang-python` | `.py` |
| `@codemirror/lang-json` | `.json` |
| `@codemirror/lang-html` | `.html` `.htm` |
| `@codemirror/lang-css` | `.css` `.scss` `.less` |
| `@codemirror/lang-xml` | `.xml` |
| `@codemirror/lang-markdown` | `.md` `.mdx` `.rst` `.markdown` |
| `@codemirror/lang-sql` | `.sql` |
| `@codemirror/legacy-modes/yaml` | `.yaml` `.yml` |
| `@codemirror/legacy-modes/shell` | `.sh` `.bash` `.zsh` `.fish` |
| `@codemirror/legacy-modes/toml` | `.toml` |
| `@codemirror/legacy-modes/dockerfile` | `Dockerfile` |

#### 3.2 JSON 格式化 Web Worker（`workers/json-format.worker.ts`）

- 在独立线程中执行 `JSON.parse + JSON.stringify`，主线程零阻塞
- 编辑 `.json` 文件时，头部显示 `{ }` 格式化按钮
- Worker 懒创建，组件卸载时 `terminate()`

#### 3.3 预览缓存（FIFO Map）

```typescript
const previewCache = new Map<string, string>()  // 最多 30 条
```

- 切换已访问过的文件：**零网络请求**，直接从 Map 读取
- 保存文件后：自动更新缓存（以最新内容覆盖）
- instanceId 切换时清空缓存
- 组件卸载时清空缓存

#### 3.4 交互体验增强（延续阶段三前端部分）

| 功能 | 按钮 | 说明 |
|------|------|------|
| 行数 / 字节展示 | 文件头部 | 截断状态下显示完整文件的行数和大小 |
| 自动换行切换 | `↵` | 实时切换 CM6 `EditorView.lineWrapping` |
| 复制到剪贴板 | `⎘` | 截断状态下复制完整内容 |
| JSON 格式化 | `{ }` | 编辑 .json 时显示，Web Worker 执行 |

---

## 三、改动文件汇总

| 文件 | 类型 | 说明 |
|------|------|------|
| `soul-ui/src/api/openclaw.ts` | 修改 | `getOpenClawFile` 增加 `onProgress`；新增 `getOpenClawFileBlob` |
| `soul-ui/src/components/CodeMirrorEditor.vue` | **新增** | CM6 编辑器封装，虚拟滚动 + 懒加载语言 |
| `soul-ui/src/workers/json-format.worker.ts` | **新增** | JSON 格式化 Web Worker |
| `soul-ui/src/components/OpenClawFileManager.vue` | 修改 | 集成 CM6、预览缓存、JSON 格式化、分类预览全套优化 |

**新增 npm 依赖**（懒加载，不影响初始包大小）：

```
codemirror
@codemirror/lang-javascript  @codemirror/lang-python
@codemirror/lang-json        @codemirror/lang-html
@codemirror/lang-css         @codemirror/lang-xml
@codemirror/lang-markdown    @codemirror/lang-sql
@codemirror/legacy-modes
```

---

## 四、优化效果对比（完整版）

| 场景 | 优化前 | 优化后 |
|------|--------|--------|
| 点击 10MB PDF | 全量下载文本 → 乱码 → 主线程卡死 | 进度条 → `<iframe>` 渲染，零主线程阻塞 |
| 点击 .zip / .exe | 同上 | 立即显示说明卡片，零网络请求 |
| 点击 5MB 文本 | 无感知等待 → 渲染卡顿 | 警告卡片 → 用户确认 → CM6 虚拟滚动，无卡顿 |
| 点击 500KB Python/JSON | 旋转图标 → 渲染卡顿 | 进度条 → CM6 渲染（带语法高亮），流畅 |
| 重复点击同一文件 | 重复下载 | **缓存命中，零请求** |
| 下载 PDF | 文件损坏（text 编码） | 正确二进制 Blob |
| 查看日志长行 | 溢出不可读 | 一键自动换行 |
| 编辑大 JSON | 手动缩进 | `{ }` 按钮 → Worker 格式化 |

---

## 五、已知限制

1. **`<iframe>` PDF 预览**：依赖浏览器内置 PDF 阅读器；Safari 体验有差异，可后续引入 `pdf.js` 统一。

2. **服务端无 `Content-Length` 时无进度**：进度条降级为旋转图标（正常降级）。

3. **CM6 初始挂载延迟**：首次加载语言包（动态 import）有约 50-200ms 延迟；二次及以后因模块缓存，几乎瞬时。

4. **缓存未持久化**：页面刷新后缓存清空，属预期行为。

---

## 六、下一步建议

### 高优先级

#### 6.1 后端 HTTP Range 支持（最高价值）

- **收益**：10MB 文本文件只下载前 50KB，彻底解决大文件下载耗时（当前 CM6 虽然渲染快，但下载仍需等待）
- **实施**：soul-agent 文件 API 响应 `Range: bytes=0-N` 请求头；前端在 `getOpenClawFile` 中传 `{ headers: { Range: '...' } }`，加载更多时追加请求
- **复杂度**：后端 1-2天，前端 0.5天

### 中优先级

#### 6.2 CM6 主题支持

- 当前使用 CM6 默认浅色主题，后续可引入 `@codemirror/theme-one-dark` 支持深色模式切换
- 配合应用整体主题联动

#### 6.3 CM6 搜索快捷键

- CM6 的 `basicSetup` 已内置 Ctrl+F 搜索，但当前被外层容器拦截
- 需要给 CM6 容器设置 `tabIndex` 或处理 focus 策略

### 低优先级

#### 6.4 缓存持久化

- 当前 `previewCache` 是内存 Map，刷新后清空
- 可用 `sessionStorage` 缓存小文件（< 100KB），提升跨页面切换体验

#### 6.5 Diff 视图

- 保存前展示修改内容的 diff，借助 CM6 的 `MergeView`（`@codemirror/merge` 包）
