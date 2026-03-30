# DingTalk Gateway Deployment Records

## Active Target

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Last Status: `success`
- Last Checked At: `2026-03-30 09:32:06 +0800`
## History

### 2026-03-25 19:24:05 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `failed`
- Healthz: `Image dingtalk-gateway-dingtalk-gateway Building 
Dockerfile:1

--------------------

   1 | >>> FROM python:3.12-slim

   2 |     

   3 |     WORKDIR /app

--------------------

failed to solve: python:3.12-slim: failed to resolve source metadata for docker.io/library/python:3.12-slim: failed to do request: Head "https://registry-1.docker.io/v2/library/python/manifests/3.12-slim": dial tcp 104.244.43.208:443: i/o timeout`
- Notes: initial vertex deploy

### 2026-03-25 19:27:17 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: retry deploy using cached core image; env_initialized=False

### 2026-03-25 20:02:30 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `failed`
- Healthz: `time="2026-03-25T20:02:30+08:00" level=warning msg="Found orphan containers ([dingtalk-gateway]) for this project. If you removed or renamed this service in your compose file, you can run this command with the --remove-orphans flag to clean it up."
 Container dingtalk-gateway-api Creating 
 Container dingtalk-gateway-stream Creating 
 Container dingtalk-gateway-stream Created 
 Container dingtalk-gateway-api Created 
 Container dingtalk-gateway-stream Starting 
 Container dingtalk-gateway-api Starting 
 Container dingtalk-gateway-stream Started 
Error response from daemon: failed to set up container networking: driver failed programming external connectivity on endpoint dingtalk-gateway-api (57333f88fd5c96dbf39029762a3c360c2a6d5478270866af9627740aade6d940): Bind for 0.0.0.0:8096 failed: port is already allocated`
- Notes: add stream worker

### 2026-03-25 20:03:46 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: add stream worker and orphan cleanup; env_initialized=False

### 2026-03-25 21:19:55 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: fix stream threadKey coercion and container db path; env_initialized=False

### 2026-03-25 21:21:32 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: sync remote env and fix stream ingest; env_synced=True

### 2026-03-25 22:59:34 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: fix reply errcode handling and session expiry fallback; env_synced=True

### 2026-03-26 11:23:54 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: rotate internal token and wire root gateway env; env_synced=True

### 2026-03-26 17:59:43 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: serve cool-app assets and manifest for workbook smoke; env_synced=True

### 2026-03-26 19:00:41 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: launch_token bootstrap flow; env_synced=True

### 2026-03-26 22:27:26 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: workbook manifest shape for docs cool-app; env_synced=True

### 2026-03-27 10:18:16 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":false,"docs_read_meta_scope_present":false,"docs_create_folder_scope_present":false,"docs_overwrite_scope_present":false,"docs_auth_ready":false}}`
- Notes: docs scope readiness and alias support; env_synced=True

### 2026-03-27 13:47:42 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_auth_ready":true}}`
- Notes: add docs auth scopes; env_synced=True

### 2026-03-27 14:00:30 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: add workbook docs scopes; env_synced=True

### 2026-03-27 19:47:15 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: switch back to dingtalk cool-app branch 17d48a5; env_synced=True

### 2026-03-27 20:49:23 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: add manual launch bootstrap input for dingtalk cool-app; env_synced=True

### 2026-03-27 22:32:14 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: guard cool-app initView and fallback to manual bootstrap mode; env_synced=True

### 2026-03-27 22:44:22 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null}}`
- Notes: fallback stale cool-app hashed assets to current dist files; env_synced=True

### 2026-03-29 09:56:32 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: set external https base url via soulstore reverse proxy; env_synced=True

### 2026-03-29 10:21:19 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: fix cool-app launch bootstrap for browser Location objects; env_synced=True

### 2026-03-29 10:31:52 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: disable cool-app caching for sidebar debug; env_synced=True

### 2026-03-29 10:52:44 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: version cool-app manifest urls to bust DingTalk cache; env_synced=True

### 2026-03-29 10:54:52 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: support query-style launch_token input and refresh cool-app dist; env_synced=True

### 2026-03-29 11:29:13 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: surface workbook runner unavailable instead of false success; env_synced=True

### 2026-03-29 11:35:42 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: add runtime diagnostics for unavailable DingTalk script runner; env_synced=True

### 2026-03-29 11:39:50 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: fallback to local workbook execution when DingTalk script runner returns null; env_synced=True

### 2026-03-29 13:07:27 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: refresh Dingdocs runtime on each sidebar action to avoid stale captured reference; env_synced=True

### 2026-03-29 13:12:38 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: navigate sidebar to pasted launch_url so page version actually switches during manual bootstrap; env_synced=True

### 2026-03-29 13:19:44 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: sequential rebuild then deploy so cool_app_dist picks up latest view-iPbtlLMv bundle; env_synced=True

### 2026-03-29 13:27:08 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: fallback to direct HTTP when DingTalk script runner times out during load/prepare/run; env_synced=True

### 2026-03-29 13:36:24 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: fallback workbook sheet resolution to active-or-only sheet; env_synced=True

### 2026-03-29 13:44:05 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: scan getSheets by name before failing workbook sheet resolution; env_synced=True

### 2026-03-29 18:03:21 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: include workbook lookup diagnostics in sheet-not-found error; env_synced=True

### 2026-03-29 18:30:13 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: script-service-only workbook execution path; env_synced=True

### 2026-03-29 19:02:25 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: surface invalid launch exchange errors clearly; env_synced=True

### 2026-03-29 19:16:05 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: fix script-service scriptUrl asset and stable manifest cool-app urls; env_synced=True

### 2026-03-29 19:25:59 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `failed`
- Healthz: `Connection closed by 116.62.87.16 port 22`
- Notes: inject script-functions asset into script-service route

### 2026-03-29 19:26:29 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: inject script-functions asset into script-service route retry; env_synced=True

### 2026-03-29 19:34:43 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: use absolute scriptUrl for script-service functions asset; env_synced=True

### 2026-03-29 19:36:17 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: fix absolute scriptUrl placeholder without assets prefix; env_synced=True

### 2026-03-29 19:49:20 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: add script-service runtime diagnostics beacons; env_synced=True

### 2026-03-29 21:53:44 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: use classic script functions asset for dingtalk initScript; env_synced=True

### 2026-03-29 22:41:04 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: flat script names for official minimal cool-app test; env_synced=True

### 2026-03-29 23:08:26 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: minimal script-service ping smoke; env_synced=True

### 2026-03-29 23:27:37 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: wait for DingdocsScript registerScript in classic script; env_synced=True

### 2026-03-30 08:47:03 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: switch sidebar workbook run to gateway openapi; env_synced=True

### 2026-03-30 08:55:38 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: surface dingtalk workbook api error details; env_synced=True

### 2026-03-30 09:32:06 +0800

- Server: `vertex阿里云转发`
- Host: `116.62.87.16`
- Remote Root: `/opt/dingtalk-gateway`
- Port: `8096`
- Script: `scripts/deploy/deploy-dingtalk-gateway-vertex.sh`
- Status: `success`
- Healthz: `{"ok":true,"service":"dingtalk-gateway","version":"0.1.0","storage":"ready","dingtalk":{"credentials_present":true,"app_key_present":true,"app_secret_present":true,"agent_id_present":true,"token_probe_ok":true,"work_notice_ready":true,"error_message":null,"docs_auth_redirect_uri_present":true,"docs_read_meta_scope_present":true,"docs_create_folder_scope_present":true,"docs_overwrite_scope_present":true,"docs_workbook_read_scope_present":true,"docs_workbook_write_scope_present":true,"docs_auth_ready":true}}`
- Notes: use app token and resolve workbook operator id; env_synced=True
