# Soul-UI

SoulStore 的 Web 管理界面，基于 Vue 3 + TypeScript + Naive UI，对接 SoulStore Core REST API。

## 功能

- **认证**：账号密码登录、JWT 刷新、登出
- **总览**：Dashboard 统计灵魂/模板/壳数量与最近灵魂
- **灵魂**：列表、详情、创建（从模板/空白）、导出、保存为模板、删除、版本历史
- **模板**：卡片列表、详情、从模板创建灵魂、派生、删除（非内置）
- **壳**：列表、详情、文件管理（浏览/预览/下载/删除）
- **设置**：用户列表、组织与部门、角色、API Key 管理

## 开发

```bash
# 安装依赖
npm install

# 启动开发服务器（默认 http://127.0.0.1:7174）
npm run dev
```

开发时请求会通过 Vite 代理转发到 Core：`/api` → `http://127.0.0.1:8000`。请先启动 soulstore-core（见仓库根目录或 soulstore-core/README.md）。

环境变量（可选）：

- `VITE_API_BASE_URL`：留空则走代理；设为 `http://127.0.0.1:8000` 则直连 Core。

## 构建

```bash
npm run build
```

产物在 `dist/`。部署时配置 Nginx 等将 `/api` 反向代理到 SoulStore Core。

## 技术栈

- Vue 3、TypeScript、Vite
- Vue Router 4、Pinia
- Naive UI、Tailwind CSS v4
- Axios（API 客户端，带 401 刷新与登出跳转）
