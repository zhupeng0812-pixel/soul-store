# OpenClaw 常用二进制烘焙与自建镜像方案

日期：2026-03-12

## 1. 适用场景

如果 OpenClaw 实例要承担代码执行、文件处理、CLI 调用或多语言工具链，不建议在容器启动后临时安装二进制。

更稳妥的方式是：

1. 在镜像构建阶段把常用二进制装好
2. 让实例选择受控镜像，而不是运行时 `apt install` / `curl | sh`
3. 把“镜像能力”作为实例治理的一部分，而不是临时手工操作

这和 `docs/helps/openclaw-docker-openclaw-json-optimization-report-20260312.md` 里的建议 9 一致。

## 2. 推荐分层

建议按能力把镜像拆成三层：

### 2.1 `openclaw-runtime-base`

用途：

1. 最小可运行 Gateway
2. 只保留 OpenClaw 必需依赖
3. 用作后续扩展镜像的统一父层

### 2.2 `openclaw-runtime-devtools`

用途：

1. 面向常见代码与运维类场景
2. 作为大多数实例的默认增强版

建议内置：

1. `bash`
2. `git`
3. `curl`
4. `jq`
5. `ripgrep`
6. `python3`
7. `zip`
8. `unzip`
9. `ca-certificates`
10. `procps`

### 2.3 `openclaw-runtime-<feature>`

用途：

1. 按能力继续加特定依赖
2. 避免把所有实例都堆成一个过大的全能镜像

典型扩展：

1. 浏览器自动化：`chromium`、字体、相关系统库
2. 图像/OCR：`imagemagick`、`tesseract`
3. 多语言构建：`nodejs`、`pnpm`、`go`、`rust`
4. 媒体处理：`ffmpeg`

## 3. 推荐交付路径

结合当前 SoulStore 的镜像治理模型，优先级建议如下：

### 3.1 首选：私有或组织镜像仓库

适用：

1. 有稳定 CI/CD
2. ECS 能访问镜像仓库
3. 希望快速回滚和版本对比

接入方式：

1. 构建并推送镜像
2. 在 `OpenClaw 镜像管理` 里创建 `source_type=registry`
3. 把 `image_ref` 填成明确版本 tag 或 digest
4. 在实例创建页或详情页选择该镜像

### 3.2 次选：上传归档

适用：

1. 目标 ECS 无法直接访问仓库
2. 内网或半离线环境
3. 需要平台统一分发镜像 tar 包

接入方式：

1. 本地 `docker save` 导出
2. 在 `OpenClaw 镜像管理` 里创建 `source_type=uploaded_archive`
3. 由 Core 保管归档并在部署时分发到 ECS

### 3.3 补充：远端归档地址

适用：

1. 已有可访问的对象存储或制品库
2. 不希望把大归档再上传到 Core

接入方式：

1. 在 `OpenClaw 镜像管理` 里创建 `source_type=remote_archive`
2. 填写受控的 `http/https` 归档地址
3. 部署时由 ECS 下载并 `docker load`

## 4. Dockerfile 方案

下面给一个“常用开发工具增强版”的参考方案。

注意：

1. 示例假设 OpenClaw 官方镜像底层可使用 `apt-get`
2. 真正落地前应先确认上游镜像的基础发行版和包管理器
3. 生产环境建议把上游基础镜像固定到明确 tag 或 digest

```dockerfile
FROM ghcr.io/openclaw/openclaw:latest

USER root

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      bash \
      ca-certificates \
      curl \
      git \
      jq \
      procps \
      python3 \
      python3-pip \
      ripgrep \
      unzip \
      zip \
    && rm -rf /var/lib/apt/lists/*

USER node
WORKDIR /app
```

如果你们要做更清晰的分层，建议目录结构类似：

```text
docker/
  openclaw/
    base/
      Dockerfile
    devtools/
      Dockerfile
    browser/
      Dockerfile
    ocr/
      Dockerfile
```

其中：

1. `devtools/Dockerfile` 基于 `base`
2. `browser/Dockerfile`、`ocr/Dockerfile` 再基于 `devtools`

## 5. 推荐构建与发布流程

### 5.1 本地或 CI 构建

```bash
docker build -t registry.example.com/soulstore/openclaw-runtime-devtools:2026.03.12 -f docker/openclaw/devtools/Dockerfile .
docker push registry.example.com/soulstore/openclaw-runtime-devtools:2026.03.12
```

### 5.2 基础 smoke test

每次发版前，至少验证镜像内关键二进制存在：

```bash
docker run --rm registry.example.com/soulstore/openclaw-runtime-devtools:2026.03.12 \
  bash -lc 'git --version && rg --version && jq --version && python3 --version'
```

### 5.3 在 SoulStore 中登记

如果走 `registry`：

1. 名称：`openclaw-runtime-devtools-20260312`
2. 来源类型：`registry`
3. 镜像引用：`registry.example.com/soulstore/openclaw-runtime-devtools:2026.03.12`
4. 备注里记录：
   - 基础镜像来源
   - 新增二进制清单
   - 适用实例类型

### 5.4 绑定实例并重部署

1. 在 OpenClaw 详情页切换镜像
2. 平台会把实例标记为待重新部署
3. 重新部署后，新镜像开始生效

## 6. 实操建议

### 6.1 不要把所有能力堆进一个镜像

原因：

1. 镜像过大，拉取和回滚慢
2. 每次加一个工具都要影响全部实例
3. 安全面和调试面一起扩大

### 6.2 优先固化“常用二进制”，不要固化业务配置

建议烘焙进镜像的是：

1. CLI
2. 语言运行时
3. 浏览器和系统库

不建议烘焙进镜像的是：

1. `gateway token`
2. `bridge token`
3. provider API key
4. 业务实例专属 `openclaw.json`

这些仍应走当前的运行时配置与 env 注入链路。

### 6.3 版本命名建议

建议镜像 tag 使用可读版本，而不是只保留 `latest`：

1. 日期版：`2026.03.12`
2. 语义版：`v1.2.0`
3. Git SHA 缩写：`20260312-abc1234`

### 6.4 把镜像能力写进备注或文档

至少记录：

1. 新增了哪些二进制
2. 用了哪个上游 OpenClaw 版本
3. 适合哪些实例
4. 不适合哪些实例

## 7. 和当前平台的关系

当前仓已经有 `OpenClaw 镜像管理` 能力，支持三类来源：

1. `registry`
2. `uploaded_archive`
3. `remote_archive`

所以“自建镜像”不需要额外改部署架构，推荐直接复用现有能力：

1. 镜像由管理员维护
2. 普通用户只选择可用镜像
3. 实例继续走现有部署链路

## 8. 最小可落地方案

如果只想先跑通建议 9，最小闭环就是：

1. 新建一个 `openclaw-runtime-devtools` Dockerfile
2. 先只内置 `git/curl/jq/rg/python3/bash/zip/unzip`
3. 构建后推到私有 registry
4. 在平台里登记为 `registry` 类型镜像
5. 选一个测试实例切换镜像并重新部署
6. 用实例内工具链做一次 smoke test

## 9. 参考资料

1. `docs/helps/openclaw-docker-openclaw-json-optimization-report-20260312.md`
2. `docs/requirements/sec/sec-003-openclaw-image-governance-requirement.md`
3. `docs/plans/openclaw/openclaw-001-image-management-plan-v1.md`
4. `https://docs.openclaw.ai/install/docker`
