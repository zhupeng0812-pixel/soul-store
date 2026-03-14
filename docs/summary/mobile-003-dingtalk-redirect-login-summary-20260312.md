# mobile-003 钉钉跳转登录开发总结（2026-03-12）

## 目标

为 `soul-mobile` 增加首版钉钉跳转登录能力，不集成原生钉钉 SDK，采用“后端事务启动 + HTTPS 回调桥 + App deep link 回流 + token exchange”方案完成移动端登录闭环。

## 本次交付

### soulstore-core

- 新增移动端钉钉登录事务服务
- 新增 `mobile/start` 与 `mobile/exchange` 接口
- 复用已有钉钉身份解析与发 token 能力
- 复用既有登录事务表，不新增迁移

### soul-ui

- 登录页支持识别移动端钉钉登录 `state`
- 在 `https://.../login` 回调页尝试唤起 `soulmobile://auth/dingtalk`
- 为移动端回流保留必要查询参数

### soul-mobile

- 新增钉钉登录入口与组织选择
- 新增移动端钉钉登录 API 调用
- 新增 deep link 回调处理与 pending 事务管理
- 新增 exchange 完成登录、保存 token、恢复用户态
- `app.json` 增加 `scheme: soulmobile`

## 联调结果

- 自动化验证已通过
- Android 真机 deep link 验证已通过
- 用户已在真机手动确认完整钉钉登录链路可用
- 当前线上验证版本为 `152e67d / 20260312-163614-152e67d`

## 关键实现选择

- 首版不接原生 SDK，减少 Expo 与原生集成复杂度
- JWT 不经过浏览器回调 URL，降低泄露风险
- 通过后端事务状态控制一次性消费、过期和组织绑定
- 通过 HTTPS 回调桥兼容钉钉仅回调网页地址的限制

## 已知约束

- 体验不如原生 SDK 顺滑，依赖浏览器和 deep link 跳转
- 冷启动、重复回调、取消授权等场景需要额外兜底
- 本地 Android 原生工程若未重新 prebuild，可能与 Expo 配置不同步

## 下一步建议

1. 下一阶段优先推进 `mobile-004`，目标是“优先唤起钉钉 App，失败再回退 H5”
2. 保持当前 `mobile/start -> callback bridge -> mobile/exchange` 事务闭环不变，优先做体验优化而不是重写协议
3. 给移动端登录链路补结构化日志，便于定位回调与 exchange 失败
4. 在回调桥页面增加更明确的“正在返回 App / 若未自动跳转请点击”提示
5. 若 App-first 方案仍不足以满足体验目标，再评估原生钉钉 SDK
