# ISS-019：技能详情页未消毒渲染 Markdown 内容

> 状态：未修复  
> 发现日期：2026-03-21  
> 模块：`soul-ui/src/views/skills/SkillDetail.vue`

---

## 发现路径

- `soul-ui/src/views/skills/SkillDetail.vue:94-99`（`renderedContent`）
- `soul-ui/src/views/skills/SkillDetail.vue:323`（`v-html="renderedContent"`）

## 原因分析

从 API 返回的 `skill_content`（含 release 快照）直接经过 `marked.parse` 转为 HTML 后渲染，缺少 sanitize 处理。  
技能内容可能由上传/提交路径产生，若存在不受控字段，攻击者可在内容中嵌入脚本或危险属性，导致查看技能详情页面时触发脚本执行。

## 解决方案

- 在渲染前对 Markdown 产物执行 DOMPurify 清洗，并设置白名单策略（允许标题、列表、代码块、链接、图片等必要节点）。
- 对 `skill_content` 及 `skill_content_snapshot` 建立上传/保存时预清洗校验，前后端双重校验减少持久化污染。
- 为技能内容展示新增安全回归测试，覆盖事件属性与 `javascript:` URL 的注入拦截。

