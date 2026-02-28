# soulstore-core 为什么没有 requirements.txt？—— uv 介绍与使用指南

## 一、为什么没有 requirements.txt？

soulstore-core 使用 **uv** 作为 Python 依赖与项目管理工具，依赖定义在 **PEP 621** 标准规定的 **`pyproject.toml`** 中，而不是传统的 `requirements.txt`。

### 1. 现代 Python 项目的标准做法

- **`pyproject.toml`**：统一存放项目元数据、依赖声明、构建配置、工具配置（如 ruff、pytest）。这是当前 Python 生态推荐的方式。
- **`uv.lock`**：由 uv 根据 `pyproject.toml` 自动生成的**锁文件**，记录每个依赖的精确版本和哈希，保证任何人、任何环境安装结果一致（类似 npm 的 `package-lock.json`）。

因此：

- **依赖列表**：在 `soulstore-core/pyproject.toml` 的 `[project]` → `dependencies` 和可选的 `[project.optional-dependencies]` 里。
- **可复现安装**：由 `uv.lock` + `uv sync` 保证，不需要再维护一份 `requirements.txt`。

若你需要在**没有 uv** 的环境里用 pip 安装（例如某些 CI 或老环境），可以临时导出：

```bash
cd soulstore-core
# 导出全部依赖（含开发依赖）
uv export -o requirements.txt
# 仅生产依赖（部署时常用）
uv export --no-dev -o requirements.txt
```

日常开发请直接使用 uv，无需维护 `requirements.txt`。

---

## 二、uv 是什么？

**uv** 是由 Astral（Ruff 同一团队）用 Rust 编写的 **Python 包与项目管理器**，目标是**一个工具替代** pip、pip-tools、pipx、poetry、pyenv、virtualenv 等。

### 特点概览

| 特点 | 说明 |
|------|------|
| **速度** | 比 pip 快一个数量级以上（约 10～100 倍） |
| **一体化** | 创建虚拟环境、安装依赖、锁依赖、运行脚本/命令、管理 Python 版本等都能做 |
| **锁文件** | 自动维护 `uv.lock`，保证可复现安装 |
| **无需预装 Python** | 可自动下载并管理 Python 解释器 |
| **跨平台** | macOS、Linux、Windows 均支持 |

---

## 三、安装 uv

### macOS / Linux

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 其他方式

- **Homebrew (macOS)**：`brew install uv`
- **pip**：`pip install uv`

安装后终端中应能执行 `uv --version`。

---

## 四、在 soulstore-core 中的常用用法

以下命令均建议在 **soulstore-core** 目录下执行（该目录下有 `pyproject.toml` 和 `uv.lock`）。

### 1. 同步依赖（首次克隆或拉代码后必做）

根据 `pyproject.toml` + `uv.lock` 创建/更新虚拟环境并安装依赖：

```bash
cd soulstore-core
uv sync
```

- 若没有虚拟环境，uv 会先创建再安装。
- 若 lock 与 toml 不一致，可先执行 `uv lock` 再 `uv sync`。

### 2. 运行项目命令（推荐方式）

不手动激活虚拟环境，直接用 `uv run` 在项目环境中执行：

```bash
# 数据库迁移
uv run alembic upgrade head

# 种子数据
uv run python -m seeds.seed

# 启动 API
uv run uvicorn app.main:app --reload

# 运行测试
uv run pytest tests/ -v
```

这样能保证用的是当前项目锁定的依赖和 Python 版本。

### 3. 添加 / 删除依赖

添加生产依赖：

```bash
uv add fastapi
uv add "httpx>=0.28"
```

添加开发依赖（会写入 `[project.optional-dependencies]` 的 dev 等）：

```bash
uv add --dev pytest ruff
```

删除依赖：

```bash
uv remove 某包名
```

添加/删除后，uv 会更新 `pyproject.toml` 和 `uv.lock`，再执行一次 `uv sync` 即可生效。

### 4. 仅更新锁文件（不安装）

只根据 `pyproject.toml` 重新解析并更新 `uv.lock`：

```bash
uv lock
```

适合在只改了依赖声明、想先提交 lock 再让别人/CI 安装时使用。

### 5. 使用指定 Python 版本

项目要求 Python >= 3.12（见 `pyproject.toml` 的 `requires-python`）。若本机没有 3.12，可让 uv 自动安装：

```bash
uv python install 3.12
uv sync
```

---

## 五、常用命令速查

| 目的 | 命令 |
|------|------|
| 安装/同步依赖 | `uv sync` |
| 在项目环境运行命令 | `uv run <命令>`，如 `uv run pytest` |
| 添加依赖 | `uv add <包名>`，开发依赖加 `--dev` |
| 删除依赖 | `uv remove <包名>` |
| 更新锁文件 | `uv lock` |
| 安装 Python 版本 | `uv python install 3.12` |
| 导出为 requirements.txt | `uv export -o requirements.txt`（加 `--no-dev` 可仅生产依赖） |

---

## 六、和 pip / requirements.txt 的对应关系

| 传统方式 (pip) | uv 方式 |
|----------------|---------|
| `python -m venv .venv` 再 `source .venv/bin/activate` | `uv sync`（自动建 venv） |
| `pip install -r requirements.txt` | `uv sync`（读 pyproject.toml + uv.lock） |
| `pip install 某包` | `uv add 某包` |
| `pip freeze > requirements.txt` | 由 `uv.lock` 自动维护，无需手写 |
| `python main.py` 或 `pytest`（在激活的 venv 里） | `uv run python main.py` / `uv run pytest` |

---

## 七、小结

- soulstore-core **故意不提供** `requirements.txt`，依赖由 **`pyproject.toml` + `uv.lock`** 管理，用 **uv** 安装和运行。
- 新克隆项目后：进入 `soulstore-core`，执行 **`uv sync`**，然后用 **`uv run ...`** 跑迁移、seed、API、测试即可。
- 需要临时给纯 pip 环境用的话，可用 **`uv export`** 生成一份 `requirements.txt`。

更多 uv 文档：<https://docs.astral.sh/uv/>。
