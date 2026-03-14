# mobile-003 钉钉跳转登录测试总结（2026-03-12）

## 结论

`mobile-003` 已达到首版可交付状态。自动化验证通过，Android 真机深链验证通过，用户手动完成的真实钉钉登录链路也已通过。

## 测试范围

- `soulstore-core` 移动端钉钉登录事务接口
- `soul-ui` HTTPS 回调桥
- `soul-mobile` 钉钉登录入口、deep link 回流、exchange 登录

## 自动化测试结果

- `cd soulstore-core && uv run pytest tests/test_dingtalk_mobile_login.py tests/test_dingtalk_desktop_login.py -q`
- `cd soul-ui && npm run build`
- `cd soul-mobile && npm test -- --runInBand`
- `cd soul-mobile && npm run lint`
- `git diff --check`

结果：

- 全部通过
- `soul-ui` 构建仅有既有 chunk warning，无新增错误

## 手工测试结果

### 设备与环境

- 设备：`V2303A`
- 服务环境：`https://soulstore.ciqtek.com`
- 发布版本：`20260312-163614-152e67d`

### 已完成项

1. `soul-mobile` 安装成功
2. `soulmobile://auth/dingtalk` deep link 注册成功
3. `mobile/start` 可返回有效 `state`、`redirect_uri`、`auth_url`
4. 用户手动完成钉钉授权后，App 可自动回流并登录成功

## 现阶段质量判断

- 功能正确性：满足首版需求
- 安全边界：事务态、TTL、组织校验、重复消费保护已覆盖核心风险
- 体验完整性：可用，但仍有明显优化空间

## 遗留问题

1. 当前体验仍偏 H5 跳转，不够“App-first”
2. 回调桥页面缺少更明确的失败兜底提示
3. Android 原生工程若未重新 prebuild，可能与 Expo 配置漂移

## 建议

1. 下一阶段优先推进“钉钉 App 优先唤起 + 自动回跳 Soul Mobile”
2. 保留当前 H5 链路作为 fallback，避免因为唤端失败导致登录不可用
3. 在联调环境补更细的登录链路日志，便于定位真实设备偶发问题
