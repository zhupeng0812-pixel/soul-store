---
id: sec-003
title: OpenClaw Image Governance Requirement
type: requirement
status: draft
track: sec
owner: damon
created: 2026-03-08
updated: 2026-03-10
related_docs:
  - docs/requirements/sec/sec-001-access-control-and-authorization-requirement.md
  - docs/requirements/sec/sec-002-access-control-matrix-and-api-checklist.md
  - docs/plans/openclaw/openclaw-001-image-management-plan-v1.md
---

# OpenClaw 镜像治理与分发安全需求

> 版本定位：`Release 1.0.x`
> 文档角色：为 `OpenClaw` 镜像上传、地址引用、实例绑定和部署分发提供独立安全边界
> 适用范围：`soulstore-core`、`soul-ui`、`OpenClaw` 实例创建与部署链路

## 背景

`OpenClaw` 实例当前默认固定使用 `ghcr.io/openclaw/openclaw:latest`，缺少以下能力：

1. 管理员无法统一管理企业可用镜像清单
2. 无法把本地导出的镜像归档上传到 Core 再分发到 ECS
3. 无法登记外部镜像归档地址并纳入平台治理
4. 实例创建时没有“可选镜像”这一层受控配置

一旦把镜像管理开放出来，风险点会明显增加：

1. 非管理员上传恶意镜像或替换现有镜像
2. 通过文件名、路径、URL、镜像引用拼接命令导致注入
3. 上传文件越权写入任意磁盘路径
4. 普通用户看到未启用或跨组织的镜像资产
5. 删除正在使用的镜像导致实例下次部署失败

因此需要在功能开发前冻结一份独立安全需求。

## 目标

本需求必须保证以下目标：

1. `OpenClaw` 镜像资产只能由管理员维护
2. 普通用户只能读取当前组织内已启用的镜像，以及平台内置镜像
3. 上传文件只能落在 Core 预设目录下，不能由前端直接指定真实落盘路径
4. 地址引用、镜像名、文件名和部署命令参数都必须经过服务端校验与收口
5. 正在被实例引用的镜像不得被直接删除
6. 默认内置一条官方 `latest` 镜像记录，保证新环境可直接创建实例

## 非目标

本文件不覆盖：

1. 镜像内容的恶意代码扫描
2. 容器运行时沙箱与 seccomp 策略
3. 镜像签名验证、SBOM、漏洞库联动
4. 多版本灰度发布和自动回滚

## 镜像来源模型

平台只允许以下三类来源：

| 类型 | 含义 | 部署方式 |
| --- | --- | --- |
| `registry` | 直接使用镜像引用，如 `ghcr.io/openclaw/openclaw:latest` | compose 直接使用 `image` |
| `uploaded_archive` | 管理员上传到 Core 的镜像归档，如 `.tar/.tar.gz/.tgz` | Core 分发到 ECS 后 `docker load` |
| `remote_archive` | 管理员登记远程 HTTP/HTTPS 归档地址 | ECS 下载后 `docker load` |

额外要求：

1. 三类来源都必须显式保存 `image_ref`，作为部署时实际使用的镜像引用
2. `uploaded_archive` 必须保存服务端生成的存储路径、文件大小、摘要等元数据
3. `remote_archive` 必须保存标准化后的 `http/https` 地址

## 权限与数据范围

### 管理写权限

以下操作只允许 `admin / superadmin`：

1. 创建镜像记录
2. 上传镜像归档
3. 更新镜像元数据
4. 替换上传文件
5. 启用 / 停用镜像
6. 删除镜像

### 读取权限

1. `normal` 只能读取：
   - 当前组织 `org_id` 下 `enabled=true` 的镜像
   - `org_id is null` 且 `enabled=true` 的内置镜像
2. `admin` 可读取：
   - 当前组织镜像
   - 平台内置镜像
   - 当前组织内已停用镜像
3. `superadmin` 可跨组织读取全部镜像

## 输入校验要求

### 1. 镜像引用

`image_ref` 必须满足 Docker 镜像引用的安全字符约束。

最低要求：

1. 不允许空值
2. 不允许换行、回车、制表符
3. 不允许空格和 shell 特殊拼接字符
4. 服务端在写入 compose 和 shell 命令前必须再次校验，而不是仅信任前端

### 2. URL 引用

`remote_archive` 的地址必须满足：

1. 只允许 `http://` 或 `https://`
2. 不允许 `file://`、`scp://`、`ssh://`、`data:` 等其他协议
3. 不允许换行和控制字符
4. 部署时必须经过 shell 安全转义

### 3. 上传文件

上传文件必须满足：

1. 只允许 `.tar`、`.tar.gz`、`.tgz`
2. 真实文件名只作为展示元数据保存，不能直接决定最终落盘路径
3. 服务端必须自行生成目标目录和文件名
4. 落盘后返回的相对路径只能位于统一存储根目录下

## 存储与路径边界

镜像归档在 Core 上的存储必须满足：

1. 所有文件统一存放在配置项指定的根目录下
2. 存储路径由服务端生成，不能接收前端自定义绝对路径
3. 删除镜像记录时，如存在上传文件，应同步删除受控目录下对应文件
4. 任何路径拼接都必须经过归一化校验，确保最终路径仍位于根目录内

## 部署安全要求

### `registry`

1. compose 直接使用已校验的 `image_ref`
2. 不允许把任意用户输入原样拼进 shell 命令
3. 当前默认行为下，部署不会在每次实例部署时自动执行 `docker pull`
4. 因此像 `ghcr.io/openclaw/openclaw:latest` 这类引用，实际使用的是目标 ECS 本地缓存中的镜像版本，而不是每次部署时自动刷新远端最新内容
5. 如果管理员希望更新到 registry 中的最新版本，必须先在目标 ECS 上显式拉取，再重新部署实例

### `uploaded_archive`

1. 只能从 Core 受控存储目录读取归档
2. 分发到 ECS 时必须使用受控临时路径
3. 远端执行 `docker load` 后应清理临时文件

### `remote_archive`

1. 只能下载服务端已登记并校验通过的 URL
2. 远端下载命令中的 URL 和路径必须做 shell 安全转义
3. 下载失败、加载失败时必须明确记录部署错误，不能静默降级为其他镜像

## 生命周期约束

1. 平台必须内置一条官方默认镜像：
   - 名称：`official-latest`
   - 来源类型：`registry`
   - 镜像引用：`ghcr.io/openclaw/openclaw:latest`
   - `is_builtin=true`
   - `enabled=true`
2. 内置镜像不能删除
3. 若镜像已被任一 `OpenClaw` 实例引用，则删除请求必须被拒绝
4. 实例创建默认选中官方内置镜像；若用户主动选择其他镜像，则显式保存 `image_id`

## 最低验收标准

1. 普通用户无法访问镜像管理写接口
2. 普通用户在实例创建页只能看到本组织可用镜像与内置镜像
3. 上传文件无法写出受控目录之外
4. 地址引用与镜像引用中的恶意字符不能进入部署命令
5. 删除正在使用或内置镜像时返回明确错误
