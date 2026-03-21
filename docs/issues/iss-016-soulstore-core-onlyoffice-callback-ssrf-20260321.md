# ISS-016：OnlyOffice 回调文档下载存在不受控外部请求风险

> 状态：未修复  
> 发现日期：2026-03-21  
> 模块：`soulstore-core/app/api/openclaw_files.py`

---

## 发现路径

- `soulstore-core/app/api/openclaw_files.py:1163-1168`（`callback_instance_office_editor`）
- `soulstore-core/app/api/openclaw_files.py:280-290`（`_download_onlyoffice_callback_document`）

## 原因分析

`callback_instance_office_editor` 直接信任回调负载中的 `url` 字段，取值后交给 `_download_onlyoffice_callback_document`，在该函数中直接 `httpx.AsyncClient.get(download_url)` 发起请求。  
没有对 `download_url` 做白名单、Scheme、Host、网络段、重定向目标等限制，若 ONLYOFFICE 回调链路可被污染或请求被劫持，可能被用于访问任意可达地址并返回内容写入实例文件。

## 解决方案

- 约束下载地址来源：只允许来自 ONLYOFFICE 域名或通过配置的固定 callback 域，拒绝私有网段、`file://`、`gopher://` 等非期望协议。
- 禁用/限制重定向上限，或在重定向链路中对每一跳目标再次校验。
- 对下载结果加签名元数据校验（如 `Content-Length`、`Content-Type` 白名单和最大体积限制），异常时直接拒绝落盘。
- 为 callback URL 与实例实例化路径添加独立追踪 ID，便于审计回调来源是否可信。

