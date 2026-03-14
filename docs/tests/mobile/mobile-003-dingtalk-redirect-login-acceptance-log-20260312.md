# mobile-003 钉钉跳转登录验收记录（2026-03-12）

## 范围

- 需求文档：`docs/requirements/mobile/mobile-003-dingtalk-redirect-login-requirement.md`
- 计划文档：`docs/plans/mobile/mobile-003-dingtalk-redirect-login-plan-v1.md`
- 验证目标：`soul-mobile` 首版钉钉跳转登录闭环可用，不依赖原生钉钉 SDK

## 已完成验证

### 代码级验证

- `cd soulstore-core && uv run pytest tests/test_dingtalk_mobile_login.py tests/test_dingtalk_desktop_login.py -q`
- `cd soul-ui && npm run build`
- `cd soul-mobile && npm test -- --runInBand`
- `cd soul-mobile && npm run lint`
- `git diff --check`

结果：全部通过。`soul-ui` 构建仅有既有 chunk warning，无新增报错。

### 部署验证

- 提交：`152e67d` `Add mobile DingTalk redirect login flow`
- 部署环境：`root@121.40.85.95`
- 当前 release：`20260312-163614-152e67d`
- 健康检查：`https://soulstore.ciqtek.com/health` 返回 `{"status":"ok","bridge_connections":9}`

### 服务端接口验证

- `GET /api/v1/auth/dingtalk/login-options`
  - 返回组织：`53c203f1-a827-4db6-897e-56c8e4ca7486 / 国仪量子`
- `POST /api/v1/auth/dingtalk/mobile/start`
  - 返回 `redirect_uri=https://soulstore.ciqtek.com/login`
  - 返回 `redirect=soulmobile://auth/dingtalk`
  - 返回有效 `state` 与 `auth_url`

结论：公网 HTTPS 环境已满足真机联调前置条件。

### Android 真机验证

- 设备：`V2303A`
- ADB 设备号：`10AE3G0LQL000SP`
- 已安装包名：`com.soulstore.mobile`

深链注册验证：

- 查询：
  - `adb shell cmd package query-activities -a android.intent.action.VIEW -d 'soulmobile://auth/dingtalk?authCode=test-code&state=test-state'`
- 结果：
  - 命中 `com.soulstore.mobile.MainActivity`

深链启动验证：

- 执行：
  - `adb shell am start -W -a android.intent.action.VIEW -d 'soulmobile://auth/dingtalk?authCode=test-code&state=test-state'`
- 结果：
  - `Status: ok`
  - `Activity: com.soulstore.mobile/.MainActivity`

结论：Android 端深链回流能力已验证可用。

### 完整登录链路人工验证

来源：2026-03-12 用户在真机上手动完成并确认。

执行结果：

1. 从 `soul-mobile` 登录页点击“钉钉登录”
2. 成功进入钉钉授权链路
3. 授权完成后成功回到 `soul-mobile`
4. App 成功完成 `mobile/exchange` 并进入登录态

结论：首版“后端事务启动 + HTTPS 回调桥 + App deep link 回流 + token exchange”完整闭环已通过真实设备人工验证。

## 当前结论

- 后端事务启动接口可用
- HTTPS 回调页地址正确
- App 已能接收 `soulmobile://auth/dingtalk`
- 人工真机已确认完整钉钉登录闭环可用
- 当前实现满足首版交付目标

## 后续优化项

1. 优化为优先唤起钉钉 App，而不是先进入钉钉 H5 登录页
2. 保留当前 H5 链路作为未安装钉钉或唤端失败时的兜底
3. 在回调桥页补更明确的“正在返回 App / 未自动返回请点击”提示
4. 为 `mobile/start`、回调桥和 `mobile/exchange` 增加结构化日志

## 风险与注意事项

- `soul-mobile/android` 目录被 git ignore，若本地原生工程未同步 Expo 配置，可能出现 manifest 与 `app.json` 不一致
- 若桌面图标或深链行为异常，需优先检查是否基于最新 prebuild 结果重新打包
- 真实授权仍依赖钉钉登录态与组织配置正确
