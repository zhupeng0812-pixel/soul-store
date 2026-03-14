---
id: soul-ui-002
title: Soul UI Introduce Landing Page Plan
type: plan
status: draft
track: soul-ui
owner: damon
created: 2026-03-11
updated: 2026-03-11
related_docs:
  - docs/requirements/soul-ui/soul-ui-002-introduce-landing-page-requirement.md
  - docs/pmm/product-strategy-report-20260225.md
  - docs/pmm/product-roadmap-20260307.md
  - docs/pmm/soul-desktop-competitor-research-report.md
  - soul-ui/src/router/index.ts
  - soul-ui/src/views/auth/LoginView.vue
  - deploy/env/soul-ui.env.example
---

# Soul UI Introduce 落地页实施计划

> 目标：在 `soul-ui` 中交付一个公开可访问的 `Introduce` H5 页面，并把文案、注册 / 开通入口、客户端下载入口收口为可配置实现。

## 1. 需求结论

本次实施聚焦一个可直接上线的首版落地页，不把范围扩展成完整营销站点。

首版需要完成的交付点如下：

1. 新增公开路由 `/introduce`
2. 实现独立的宣传落地页视图
3. 按 requirement 和 PMM 文案落一套可直接使用的页面文本
4. 提供登录、注册 / 开通、客户端下载三类 CTA
5. 将下载地址和注册入口做成配置化能力
6. 保证已登录用户仍可访问页面，但主 CTA 自动切换为“进入工作台”

## 2. 当前现状与目标差异

### 2.1 当前现状

1. `soul-ui` 公开入口主要是 `/login`
2. 现有路由对 `meta.public` 页面统一做“已登录即跳转首页”处理，不适合落地页
3. 项目内没有统一的客户端下载中心
4. 当前环境变量只覆盖 API 地址，没有公开页相关配置
5. 产品定义和核心价值已经写在 requirement 与 `docs/pmm/` 中，但尚未进入前端页面

### 2.2 目标状态

1. 用户可直接访问 `/introduce`
2. 未登录用户可通过页面进入登录或注册 / 开通链路
3. 已登录用户仍可浏览页面，并可一键进入工作台
4. 桌面端和移动端下载区具备“可下载 / 内测中 / 即将上线”状态
5. 文案和链接集中配置，不需要到组件里逐处修改

## 3. 实施范围

### 3.1 本轮包含

1. `soul-ui-002` plan 文档
2. 路由守卫调整，支持“公开但不强制已登录跳转”的页面
3. `Introduce` 页面视图开发
4. 落地页静态配置与环境变量接入
5. 最小分享元信息设置
6. 构建验证

### 3.2 本轮不包含

1. 新增公开注册后端接口
2. 新增客户端下载后台管理系统
3. 二维码生成服务
4. SEO 深度优化与投放页体系
5. CMS 化运营编辑能力

## 4. 前端实现方案

### 4.1 路由策略

新增一类“公开但允许已登录用户继续访问”的页面。

处理原则：

1. `/login` 继续保持“已登录自动跳回工作台”
2. `/introduce` 为公开页，但已登录用户不自动跳转
3. 路由守卫改为读取独立标记，例如：
   - `public`
   - `redirectIfAuth`
4. 不影响现有后台受保护路由逻辑

涉及文件：

1. `soul-ui/src/router/index.ts`

### 4.2 页面配置层

新增独立配置文件，统一管理：

1. Hero 文案
2. 核心价值卡片
3. 角色与场景文案
4. 三端入口说明
5. 注册 / 开通入口
6. 下载地址与状态

配置来源分两层：

1. 代码内默认值：保证开箱即用
2. `VITE_*` 环境变量：覆盖注册链接与下载链接

涉及文件：

1. `soul-ui/src/config/introduce.ts`
2. `soul-ui/env.d.ts`
3. `deploy/env/soul-ui.env.example`

### 4.3 页面结构

页面采用单页长滚动结构，模块如下：

1. 顶部极简导航
2. Hero 首屏
3. 项目介绍
4. 核心价值卡片
5. 目标用户与典型场景
6. Web / Desktop / Mobile 三端协同
7. 注册 / 登录引导
8. 下载中心
9. 页脚

实现原则：

1. 页面样式与后台管理台解耦
2. 移动端优先
3. CTA 在首屏和中段都能触达
4. 文案直接复用 requirement 第 14 章的文本草案

涉及文件：

1. `soul-ui/src/views/public/IntroduceView.vue`

### 4.4 CTA 与状态逻辑

登录与进入工作台逻辑：

1. 未登录时主 CTA 指向 `/login`
2. 已登录时主 CTA 指向当前用户默认首页
3. 注册 / 开通入口读取配置，如果未配置公开注册地址，则回退为“联系管理员开通”口径

下载区逻辑：

1. 有 URL 时默认为“可下载”
2. 可通过环境变量显式标记为“内测中”
3. 无 URL 时显示“即将上线”
4. 移动端浏览器优先高亮当前设备对应下载卡片

### 4.5 分享元信息

首版不引入额外 head 管理库，直接在页面挂载时设置：

1. `document.title`
2. `meta[name="description"]`
3. `meta[property="og:title"]`
4. `meta[property="og:description"]`

保证分享卡片和浏览器标题至少具备基础信息。

## 5. 文案与视觉实现原则

### 5.1 文案原则

1. 使用“面向团队的智能体工作平台”作为主定义
2. 保留“灵魂 / 技能 / 工作区”品牌词，但要配合通俗解释
3. 不直接使用过重的技术表达
4. 不承诺当前不存在的公开注册能力

### 5.2 视觉原则

1. 与后台管理页面明显区分
2. 使用独立的色彩变量和模块卡片
3. 首屏采用更强的品牌氛围和设备协同视觉
4. 避免做成模板化 SaaS 首页

## 6. 实施顺序

### Phase A：文档与索引

1. 新增 `soul-ui-002` plan 文档
2. 更新 `docs/README.md`

### Phase B：路由与配置骨架

1. 调整路由守卫的 `public / redirectIfAuth` 逻辑
2. 新增 `Introduce` 页面配置文件
3. 扩展环境变量类型和示例

### Phase C：页面实现

1. 新增 `IntroduceView.vue`
2. 实现 Hero、价值卡片、场景模块、三端模块
3. 实现注册 / 登录 CTA 和下载区
4. 加入最小分享元信息设置

### Phase D：验证

1. 运行 `soul-ui` 构建
2. 检查公开访问、已登录访问、移动端布局和 CTA 状态

## 7. 验收建议

至少验证以下场景：

1. 未登录访问 `/introduce` 可正常看到宣传页
2. 已登录访问 `/introduce` 不会被强制跳转
3. 未登录点击主 CTA 能进入 `/login`
4. 已登录点击主 CTA 能进入默认首页
5. 注册 / 开通入口会根据配置显示真实状态
6. 下载区能区分桌面端和移动端
7. 没有下载链接的入口会显示“即将上线”
8. 页面在手机宽度下仍保持完整结构

## 8. 风险与回滚

### 8.1 主要风险

1. 如果继续沿用“所有公开页都自动跳走”的路由逻辑，落地页会失效
2. 如果下载链接不做配置化，后续每次发布都会改代码
3. 如果落地页继续沿用后台气质，宣传页转化效果会很弱

### 8.2 回滚方式

若首版页面需要紧急回滚：

1. 保留配置文件与文档
2. 回退 `/introduce` 路由入口
3. 不影响现有 `/login` 和后台主链路
