---
id: rls11-002-oss-note
title: Skill Alibaba OSS Integration Technical Note
type: plan
status: draft
track: release-1.1
owner: damon
created: 2026-03-10
updated: 2026-03-10
related_docs:
  - docs/requirements/rls11/rls11-002-cross-runtime-skills-management-requirement.md
  - docs/plans/rls11/rls11-002-cross-runtime-skills-management-plan-v1.md
  - docs/requirements/rls11/rls11-003-skill-automated-review-pipeline-requirement.md
  - docs/plans/rls11/rls11-003-skill-automated-review-pipeline-plan-v1.md
---

# Skill Artifact 阿里云 OSS 集成技术说明

> 文档角色：把 Skills artifact 使用阿里云 OSS 的 SDK 选型、endpoint 规划、配置项、上传下载链路和后续审核扩展收敛成一份可落地的技术说明。

## 1. 官方依据与落地结论

本方案基于阿里云 OSS 官方文档，做以下固定决策：

1. Python 侧统一使用阿里云官方 `OSS Python SDK V2`
2. 统一使用 `V4` 签名
3. `region` 为必填配置
4. `soulstore-core` 与 OSS 同地域部署时，优先使用 internal endpoint
5. 面向公网的下载地址统一走已映射的 OSS 自定义域名
6. `OpenClaw runtime` 和 `Desktop` 不直接持有长期 OSS 凭证

原因：

1. 官方 V2 文档已经以 `alibabacloud_oss_v2` 作为 Python 主 SDK
2. 官方明确推荐 `V4` 签名；旧 `V1` 签名已不适合作为新系统基线
3. 中国内地新 OSS 用户自 2025-03-20 起不能继续通过默认公网 endpoint 访问数据 API，公网访问必须走 CNAME
4. 官方明确区分 public endpoint、internal endpoint 和 custom domain，custom domain 不能替代 internal endpoint

## 2. SDK 选型

### 2.1 服务端依赖

`soulstore-core` 后续正式接入时，OSS 相关依赖固定为：

```toml
dependencies = [
  "alibabacloud-oss-v2>=1.2.4"
]
```

说明：

1. `alibabacloud-oss-v2` 用于对象上传、下载签名、元数据查询、复制和删除
2. 生产环境的角色凭证获取和自动刷新，按阿里云官方 credentials provider 机制接入，不在当前文档中写死额外 pip 包名

### 2.2 不选的方案

当前不建议把以下方案作为正式基线：

1. `oss2` / Python SDK V1
2. 手写 OSS REST 签名
3. 把长期 AccessKey 硬编码进配置文件或代码

## 3. 凭证策略

### 3.1 当前推荐顺序

1. 开发环境：
   - 使用环境变量 `OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET`
2. 生产环境运行在阿里云 ECS：
   - 优先使用 `ECSRAMRole`
3. 需要跨账号或更细粒度授权：
   - 使用 `RAMRoleARN / STS` 方案

### 3.2 生产环境要求

固定要求：

1. 不在代码中硬编码 AccessKey
2. 不把长期 AccessKey 下发给 Desktop 或 OpenClaw runtime
3. 如果底层使用临时凭证，必须具备自动刷新能力

当前版本建议：

1. `soulstore-core` 作为唯一 OSS 凭证持有者
2. runtime / desktop 只拿到短期下载地址

## 4. Endpoint 与网络规划

### 4.1 Core 到 OSS

如果 `soulstore-core` 与 OSS Bucket 在同一阿里云地域，固定走：

1. internal endpoint

示例：

```text
https://oss-cn-hangzhou-internal.aliyuncs.com
```

目的：

1. 降低公网流量成本
2. 提高同地域访问稳定性和速度

### 4.2 公网下载

对外下发给 `Desktop` 和远端 `OpenClaw` 实例的下载地址，固定走：

1. OSS 自定义域名
2. HTTPS

示例：

```text
https://skills-artifacts.example.com
```

原因：

1. 官方已对中国内地新 OSS 用户限制默认公网 endpoint 的数据 API
2. presigned URL 面向外部 runtime/desktop 时，需要一个稳定的公网访问域名
3. 自定义域名支持证书和品牌域名治理

### 4.3 不混用的边界

必须明确：

1. custom domain 只用于公网访问
2. internal endpoint 只用于阿里云内网访问
3. 不把 custom domain 当作 Core 的内网上传 endpoint

## 5. Bucket 与对象布局

### 5.1 当前版本

当前 `rls11-002` 推荐先落一个正式发布 bucket：

```text
<release-bucket>
  skills/releases/<slug>/<version>/main-bundle.zip
  skills/releases/<slug>/<version>/resource-pack-001.zip
  skills/releases/<slug>/<version>/docs-pack.zip
  skills/releases/<slug>/<version>/manifest.json
```

### 5.2 后续审核流水线

`rls11-003` 落地时，增加待审隔离 bucket 或隔离前缀：

```text
<quarantine-bucket>
  skills/quarantine/<release_id>/<artifact_id>.zip
```

建议：

1. 当前版本最简可先使用一个正式 bucket
2. 自动化审核上线后再增加 quarantine bucket，和 release bucket 分离

### 5.3 Bucket 基础配置

建议固定：

1. bucket 保持 private
2. 开启 versioning
3. 使用最小权限 RAM Policy 或 Bucket Policy
4. 如果走公网 CNAME，绑定 HTTPS 证书
5. 如在中国内地使用公网自定义域名，确保域名具备 ICP 备案

## 6. 上传与下载链路

### 6.1 当前版本上传主链路

当前版本建议固定为：

```text
Web -> SoulStore Core -> OSS
```

原因：

1. 权限和审计集中在 Core
2. 不需要让浏览器直接接触 OSS 上传策略
3. 与当前后台上传、导入和审核流程更一致

服务端上传方法选择：

1. 小文件或 manifest：
   - `client.put_object`
2. bundle / resource_pack：
   - `Uploader.upload_file`

选择依据：

1. 官方 upload manager 会在简单上传和分片上传之间做封装
2. 支持大文件、断点续传和并发配置，更适合 artifact 上传

### 6.2 为什么当前不把 presigned PUT 作为主方案

当前版本不建议把“浏览器直传 OSS”作为主链路，原因：

1. 当前核心需求是先把 skills 的治理闭环跑通
2. presigned URL 上传更适合后续大文件前端直传优化
3. 官方文档明确，带时效的上传 URL 在有效期内可重复使用，因此必须额外设计一次性 key 和覆盖防护

如果未来需要前端直传，再单独引入：

1. 表单上传 `POST Policy`
2. 或 presigned `PUT`

### 6.3 下载主链路

固定方案：

1. Core 校验当前用户或实例是否有权访问指定 release artifact
2. Core 使用 OSS SDK 生成短期 presigned `GET` URL
3. `Desktop` 或 `OpenClaw runtime` 使用该 URL 下载
4. 下载完成后，本地按数据库记录校验 `sha256`

### 6.4 URL 有效期

当前版本建议：

1. 默认下载 URL 过期时间 `10 分钟`
2. 大文件资源包可按需放宽，但不超过业务实际需要

说明：

1. 官方文档说明 V4 presigned URL 最长可到 7 天
2. 平台层不应使用过长时效，避免 URL 扩散带来的风险

## 7. `soulstore-core` 配置建议

建议新增以下配置项：

```env
SOULSTORE_SKILL_OSS_ENABLED=1
SOULSTORE_SKILL_OSS_REGION=cn-hangzhou
SOULSTORE_SKILL_OSS_BUCKET_RELEASE=soulstore-skills-release
SOULSTORE_SKILL_OSS_BUCKET_QUARANTINE=soulstore-skills-quarantine
SOULSTORE_SKILL_OSS_INTERNAL_ENDPOINT=https://oss-cn-hangzhou-internal.aliyuncs.com
SOULSTORE_SKILL_OSS_PUBLIC_CNAME_ENDPOINT=https://skills-artifacts.example.com
SOULSTORE_SKILL_OSS_USE_INTERNAL_ENDPOINT=1
SOULSTORE_SKILL_DOWNLOAD_PRESIGN_TTL_SECONDS=600
SOULSTORE_SKILL_OSS_UPLOAD_PART_SIZE_MB=16
SOULSTORE_SKILL_OSS_UPLOAD_CONCURRENCY=4
```

说明：

1. `SOULSTORE_SKILL_OSS_BUCKET_QUARANTINE` 当前版本可先不启用，但字段先保留
2. `SOULSTORE_SKILL_OSS_PUBLIC_CNAME_ENDPOINT` 是给 presigned URL 使用的公网域名
3. `SOULSTORE_SKILL_OSS_INTERNAL_ENDPOINT` 只用于 Core 自己访问 OSS

## 8. 服务层落地建议

后续代码中建议新增统一存储服务，例如：

```text
app/services/storage/oss_storage_service.py
```

最小接口建议：

1. `upload_release_file(local_path, object_key, content_type, metadata)`
2. `put_manifest_bytes(object_key, body, content_type)`
3. `head_object(bucket, key)`
4. `delete_object(bucket, key)`
5. `generate_download_url(bucket, key, expires_in)`
6. `copy_object(src_bucket, src_key, dst_bucket, dst_key)` 供后续 promote 使用

要求：

1. 业务层不直接散落 OSS SDK 调用
2. 所有 bucket、endpoint、签名时效和 metadata 策略统一走该服务

## 9. 与后续自动化审核流水线的关系

`rls11-003` 不会推翻本方案，只会在此基础上增加：

1. quarantine bucket
2. 扫描作业输出
3. 审核通过后的对象 promote
4. 审核摘要和 findings 记录

也就是说，当前版本先把：

1. 正式 bucket
2. 官方 SDK
3. 上传/签名下载
4. checksum 校验

做实，后续再叠加待审隔离和自动扫描。

## 10. 官方参考资料

1. OSS Python SDK V2 manual
   - https://www.alibabacloud.com/help/en/oss/developer-reference/2-0-manual-preview-version/
2. Upload files using OSS SDK for Python V2
   - https://www.alibabacloud.com/help/en/oss/developer-reference/upload-files-using-oss-sdk-for-python-v2/
3. File upload manager (Python SDK V2)
   - https://www.alibabacloud.com/help/en/oss/developer-reference/large-file-upload-manager-using-oss-sdk-for-python-v2
4. Presigned download URL (Python SDK V2)
   - https://www.alibabacloud.com/help/en/oss/developer-reference/download-an-object-using-a-signed-url-generated-with-oss-sdk-for-python-v2
5. OSS regions and endpoints
   - https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints
6. Access OSS using a custom domain name
   - https://www.alibabacloud.com/help/en/oss/user-guide/access-buckets-via-custom-domain-names
7. PublicEndpointForbidden troubleshooting
   - https://www.alibabacloud.com/help/en/oss/publicendpointforbidden-error-when-upload-object
8. Manage versioning (Python SDK V2)
   - https://www.alibabacloud.com/help/en/oss/developer-reference/manage-versioning-using-oss-sdk-for-python-v2
9. Bucket policy (Python SDK V2)
   - https://www.alibabacloud.com/help/en/oss/developer-reference/put-bucket-policy-python-sdk-2-0
10. Use temporary credentials provided by STS to access OSS
   - https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss
