# DingTalk Gateway Deployment Records

## Active Target

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Last Status: `success`
- Last Checked At: `2026-03-30 09:32:06 +0800`

## Current Scope

- Gateway 当前只承载：
  - DingTalk 消息回调接收
  - Stream 接入
  - 工作通知发送
  - session webhook 回复
  - 内部事件 / 消息审计与运维接口
- 之前探索过的 docs / cool-app / workbook 自研执行链已停止维护，不再作为当前实现的一部分。
- 后续如需接入文档能力，按“官方 CLI 优先”处理，等待官方 `dws` 覆盖对应能力。

## Retained History

### 2026-03-25 19:24:05 +0800

- Status: `failed`
- Notes: initial vertex deploy; remote docker image pull timeout on `python:3.12-slim`

### 2026-03-25 19:27:17 +0800

- Status: `success`
- Notes: retry deploy using cached core image

### 2026-03-25 20:03:46 +0800

- Status: `success`
- Notes: add stream worker and orphan cleanup

### 2026-03-25 21:21:32 +0800

- Status: `success`
- Notes: sync remote env and fix stream ingest

### 2026-03-25 22:59:34 +0800

- Status: `success`
- Notes: fix reply errcode handling and session expiry fallback

### 2026-03-26 11:23:54 +0800

- Status: `success`
- Notes: rotate internal token and wire root gateway env

### 2026-03-29 09:56:32 +0800

- Status: `success`
- Notes: set external https base url via soulstore reverse proxy

## Archived Note

- 2026-03-26 到 2026-03-29 期间的 docs / cool-app / workbook 探索性部署明细已从主记录中移除。
- 如需考古，请改查 git 历史，不再把这段试验记录保留为当前运行文档。
