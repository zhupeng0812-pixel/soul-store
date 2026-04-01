# OpenClaw 办公网默认镜像 Runtime Skill 白名单 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 `base / devtools / browser` 三种 OpenClaw 运行镜像统一只保留办公环境需要的 `8` 个 bundled runtime skills，并用白名单重建替代对上游整包 `/app/skills` 的隐式继承。

**Architecture:** 在镜像构建阶段新增一条共享的“runtime skill 白名单重建”路径：先从上游镜像原始 `/app/skills` 中提取白名单，再清空并重建 `/app/skills`，最后覆盖本仓库本地 `openclaw-runtime-skills` 与 `metaso` 插件。验证分成两层：仓库内的静态契约测试负责锁定 Dockerfile / smoke 内容，真实 `docker build + smoke` 负责验证最终容器里只剩白名单 skill。

**Tech Stack:** Dockerfile, Bash, OpenClaw runtime image, `pytest`, shell smoke scripts

---

## Scope Notes

- 本 plan 只覆盖默认办公镜像 skill 集精简，不同时引入“办公版 / 全量版”双 profile。
- 本 plan 不修改 Core 的 bundled skill 存储机制，也不调整 `summarize` 默认注入逻辑。
- 本 plan 假设白名单中的除 `summarize` 外其他 skill 仍可从上游基础镜像原始 `/app/skills` 获得。

## File Structure

- Create: `/mnt/d/code/soul-store/docker/openclaw/runtime-skill-whitelist.txt`
  作为三种镜像共享的 skill 白名单源，避免目录名在多个 Dockerfile 中重复硬编码。
- Create: `/mnt/d/code/soul-store/docker/openclaw/rebuild-runtime-skills.sh`
  负责根据白名单从上游镜像原始 `/app/skills` 重建精简后的 `/app/skills`。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/base/Dockerfile`
  接入白名单重建脚本，并继续覆盖本地 `openclaw-runtime-skills` 与 `metaso` 插件。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/devtools/Dockerfile`
  接入相同的白名单重建逻辑，保持 `devtools` 工具层不变。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/browser/Dockerfile`
  接入相同的白名单重建逻辑，保留 `@steipete/summarize` CLI 安装和浏览器依赖。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/base/smoke.sh`
  保留正向校验并新增代表性负向断言。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/devtools/smoke.sh`
  保留正向校验并新增代表性负向断言。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/browser/smoke.sh`
  保留正向校验并新增代表性负向断言。
- Modify: `/mnt/d/code/soul-store/docker/openclaw/README.md`
  记录默认办公镜像 skill 白名单、构建逻辑和按需安装原则。
- Modify: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`
  锁定 Dockerfile 与 smoke 的静态契约，防止后续回退成“整包继承”。

### Task 1: Add Shared Whitelist Assets and Static Contract Tests

**Files:**
- Create: `/mnt/d/code/soul-store/docker/openclaw/runtime-skill-whitelist.txt`
- Create: `/mnt/d/code/soul-store/docker/openclaw/rebuild-runtime-skills.sh`
- Modify: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`

- [ ] **Step 1: Write the failing runtime image contract test**

```python
def test_runtime_whitelist_assets_exist_and_include_expected_skills():
    whitelist = _read(DOCKER_ROOT / "runtime-skill-whitelist.txt").splitlines()
    assert whitelist == [
        "coding-agent",
        "github",
        "gh-issues",
        "healthcheck",
        "session-logs",
        "skill-creator",
        "summarize",
        "tmux",
    ]

    script = _read(DOCKER_ROOT / "rebuild-runtime-skills.sh")
    assert "runtime-skill-whitelist.txt" in script
    assert "rm -rf /app/skills" in script
```

- [ ] **Step 2: Run the contract test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run pytest -q -s tests/test_openclaw_runtime_images.py -k whitelist
```

Expected: FAIL because the whitelist text file, rebuild script, and new assertions do not exist yet.

- [ ] **Step 3: Create the shared whitelist assets**

```text
coding-agent
github
gh-issues
healthcheck
session-logs
skill-creator
summarize
tmux
```

```bash
#!/usr/bin/env bash
set -euo pipefail

WHITELIST_FILE="${1:-/tmp/runtime-skill-whitelist.txt}"
SOURCE_ROOT="${2:-/app/skills}"
STAGING_ROOT="${3:-/tmp/office-runtime-skills}"
TARGET_ROOT="${4:-/app/skills}"

rm -rf "${STAGING_ROOT}"
mkdir -p "${STAGING_ROOT}"

while IFS= read -r skill || [[ -n "${skill}" ]]; do
  [[ -z "${skill}" ]] && continue
  test -d "${SOURCE_ROOT}/${skill}"
  cp -a "${SOURCE_ROOT}/${skill}" "${STAGING_ROOT}/${skill}"
done < "${WHITELIST_FILE}"

rm -rf "${TARGET_ROOT}"
mkdir -p "${TARGET_ROOT}"
cp -a "${STAGING_ROOT}/." "${TARGET_ROOT}/"
```

- [ ] **Step 4: Run the contract test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run pytest -q -s tests/test_openclaw_runtime_images.py -k whitelist
```

Expected: PASS with whitelist file content and rebuild script contract covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/docker/openclaw/runtime-skill-whitelist.txt /mnt/d/code/soul-store/docker/openclaw/rebuild-runtime-skills.sh /mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py
git commit -m "feat: add openclaw runtime skill whitelist assets"
```

### Task 2: Wire the Shared Whitelist Rebuild into All Three Dockerfiles

**Files:**
- Modify: `/mnt/d/code/soul-store/docker/openclaw/base/Dockerfile`
- Modify: `/mnt/d/code/soul-store/docker/openclaw/devtools/Dockerfile`
- Modify: `/mnt/d/code/soul-store/docker/openclaw/browser/Dockerfile`
- Modify: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`

- [ ] **Step 1: Extend the failing contract test for all Dockerfiles**

```python
def test_runtime_dockerfiles_use_shared_whitelist_rebuild():
    for name in ("base", "devtools", "browser"):
        content = _read(DOCKER_ROOT / name / "Dockerfile")
        assert "COPY docker/openclaw/runtime-skill-whitelist.txt /tmp/runtime-skill-whitelist.txt" in content
        assert "COPY docker/openclaw/rebuild-runtime-skills.sh /tmp/rebuild-runtime-skills.sh" in content
        assert "RUN bash /tmp/rebuild-runtime-skills.sh /tmp/runtime-skill-whitelist.txt" in content
        assert "COPY --chown=node:node openclaw-runtime-skills/ /app/skills/" in content
```

- [ ] **Step 2: Run the Dockerfile contract test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run pytest -q -s tests/test_openclaw_runtime_images.py -k dockerfiles_use_shared_whitelist
```

Expected: FAIL because the Dockerfiles still only overlay `openclaw-runtime-skills/` onto the upstream `/app/skills`.

- [ ] **Step 3: Update the three Dockerfiles to rebuild `/app/skills` from the whitelist**

```dockerfile
COPY docker/openclaw/runtime-skill-whitelist.txt /tmp/runtime-skill-whitelist.txt
COPY docker/openclaw/rebuild-runtime-skills.sh /tmp/rebuild-runtime-skills.sh

RUN bash /tmp/rebuild-runtime-skills.sh /tmp/runtime-skill-whitelist.txt

COPY --chown=node:node openclaw-runtime-skills/ /app/skills/
COPY --chown=node:node docker/openclaw/plugins/metaso/ /app/plugins/metaso/
```

Notes:

- 保持各镜像原有 apt 包和 browser 的 `summarize` CLI 安装不变
- 不要把 whitelist 重建逻辑在三个 Dockerfile 中各写一份 shell 片段

- [ ] **Step 4: Run the Dockerfile contract test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run pytest -q -s tests/test_openclaw_runtime_images.py -k "whitelist or dockerfiles_use_shared_whitelist"
```

Expected: PASS with all three Dockerfiles switched to the shared rebuild path.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/docker/openclaw/base/Dockerfile /mnt/d/code/soul-store/docker/openclaw/devtools/Dockerfile /mnt/d/code/soul-store/docker/openclaw/browser/Dockerfile /mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py
git commit -m "feat: rebuild openclaw runtime skills from whitelist"
```

### Task 3: Tighten Smoke Scripts and Document the Office Default Skill Set

**Files:**
- Modify: `/mnt/d/code/soul-store/docker/openclaw/base/smoke.sh`
- Modify: `/mnt/d/code/soul-store/docker/openclaw/devtools/smoke.sh`
- Modify: `/mnt/d/code/soul-store/docker/openclaw/browser/smoke.sh`
- Modify: `/mnt/d/code/soul-store/docker/openclaw/README.md`
- Modify: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`
- Test: `/mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py`

- [ ] **Step 1: Extend the failing smoke contract test**

```python
def test_runtime_smoke_scripts_check_absent_non_office_skills():
    for name in ("base", "devtools", "browser"):
        content = _read(DOCKER_ROOT / name / "smoke.sh")
        assert "test ! -d /app/skills/apple-notes" in content
        assert "test ! -d /app/skills/spotify-player" in content
```

- [ ] **Step 2: Run the smoke contract test to verify it fails**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run pytest -q -s tests/test_openclaw_runtime_images.py -k "smoke and absent_non_office"
```

Expected: FAIL because current smoke scripts only校验 `summarize` 和 `metaso`，没有负向断言。

- [ ] **Step 3: Update smoke scripts and README**

```bash
test -d /app/skills/summarize
test ! -d /app/skills/apple-notes
test ! -d /app/skills/spotify-player
openclaw plugins list --json | grep -q '"metaso"'
```

README 应补充：

- 默认办公镜像只保留 8 个 runtime skills
- 非白名单 skill 统一通过后续按需安装获得
- 三种镜像共用同一份 whitelist 和 rebuild 脚本

- [ ] **Step 4: Run the smoke contract test to verify it passes**

Run:

```bash
cd /mnt/d/code/soul-store/soulstore-core
TMPDIR=/tmp TMP=/tmp TEMP=/tmp uv run pytest -q -s tests/test_openclaw_runtime_images.py -k "whitelist or smoke"
```

Expected: PASS with positive and negative smoke contracts both covered.

- [ ] **Step 5: Commit**

```bash
git add /mnt/d/code/soul-store/docker/openclaw/base/smoke.sh /mnt/d/code/soul-store/docker/openclaw/devtools/smoke.sh /mnt/d/code/soul-store/docker/openclaw/browser/smoke.sh /mnt/d/code/soul-store/docker/openclaw/README.md /mnt/d/code/soul-store/soulstore-core/tests/test_openclaw_runtime_images.py
git commit -m "docs: document office runtime skill whitelist"
```

### Task 4: Build and Smoke-Test the Images End-to-End

**Files:**
- Verify only: `/mnt/d/code/soul-store/docker/openclaw/base/Dockerfile`
- Verify only: `/mnt/d/code/soul-store/docker/openclaw/devtools/Dockerfile`
- Verify only: `/mnt/d/code/soul-store/docker/openclaw/browser/Dockerfile`
- Verify only: `/mnt/d/code/soul-store/docker/openclaw/base/smoke.sh`
- Verify only: `/mnt/d/code/soul-store/docker/openclaw/devtools/smoke.sh`
- Verify only: `/mnt/d/code/soul-store/docker/openclaw/browser/smoke.sh`

- [ ] **Step 1: Build the base image**

Run:

```bash
cd /mnt/d/code/soul-store
docker build -f docker/openclaw/base/Dockerfile -t soulstore/openclaw-base:office-slim .
```

Expected: PASS with whitelist rebuild step and `metaso` plugin installation both succeeding.

- [ ] **Step 2: Run the base smoke script inside the image**

Run:

```bash
docker run --rm -v /mnt/d/code/soul-store:/workspace -w /workspace --entrypoint /bin/bash soulstore/openclaw-base:office-slim docker/openclaw/base/smoke.sh
```

Expected: PASS with `summarize` present, `apple-notes` / `spotify-player` absent, and `metaso` listed.

- [ ] **Step 3: Build and smoke the devtools image**

Run:

```bash
cd /mnt/d/code/soul-store
docker build -f docker/openclaw/devtools/Dockerfile -t soulstore/openclaw-devtools:office-slim .
docker run --rm -v /mnt/d/code/soul-store:/workspace -w /workspace --entrypoint /bin/bash soulstore/openclaw-devtools:office-slim docker/openclaw/devtools/smoke.sh
```

Expected: PASS with toolchain checks, whitelist checks, and plugin checks all green.

- [ ] **Step 4: Build and smoke the browser image**

Run:

```bash
cd /mnt/d/code/soul-store
docker build -f docker/openclaw/browser/Dockerfile -t soulstore/openclaw-browser:office-slim .
docker run --rm -v /mnt/d/code/soul-store:/workspace -w /workspace --entrypoint /bin/bash soulstore/openclaw-browser:office-slim docker/openclaw/browser/smoke.sh
```

Expected: PASS with Chromium, summarize CLI, whitelist checks, and `metaso` plugin all green.

- [ ] **Step 5: Verify the final `/app/skills` contents explicitly**

Run:

```bash
docker run --rm --entrypoint /bin/bash soulstore/openclaw-base:office-slim -lc 'ls -1 /app/skills | sort'
```

Expected:

```text
coding-agent
github
gh-issues
healthcheck
session-logs
skill-creator
summarize
tmux
```

- [ ] **Step 6: Commit**

```bash
git status --short
```

Expected: no new source changes from verification. Do not create a verification-only commit.
