# 国仪量子数字员工三层记忆系统需求文档

**版本**：V1.0  
**日期**：2026年3月2日  
**作者**：贺羽（最高管理员）  
**目标读者**：IT部门、安全团队、开发团队

---

## 1. 背景与目标

### 1.1 背景
为支持国仪量子全员数字员工部署，需要设计一个清晰、安全、可扩展的记忆（Memory）系统，实现：
- 公司级安全规范的强制执行
- 岗位技能的标准化与部门自治
- 员工个人偏好的个性化存储
- 三层之间的有效协同与权限隔离

### 1.2 目标
构建一个三层记忆架构：
- **第一层（宪法层）**：公司统一维护，全员只读，强制约束
- **第二层（岗位技能层）**：部门owner维护，岗位专属，只读使用
- **第三层（本地记忆层）**：员工个人控制，完全自主，可读写

确保：安全合规、权责清晰、易于扩展、性能可控。

---

## 2. 三层架构定义

### 2.1 第一层：宪法层（Constitution Layer）

**内容**：
- 《国仪数字员工宪法》全文（10条极简版）
- 宪法版本号（V1.0、V1.1...）
- 生效日期

**存储位置**：
```
/data/openclaw/constitution/constitution.md
/data/openclaw/constitution/versions/v1.0.md
/data/openclaw/constitution/versions/v1.1.md
```

**维护权限**：
- 仅最高管理员（贺羽）可修改
- 修改流程：提案 → 安全委员会+技术委员会联合审批 → 批准 → 提交git → 更新版本号

**使用方式**：
- 每个数字员工会话（session）启动时，自动将当前宪法版本注入到system prompt
- 会话执行中，宪法版本固定，不随修改而改变（老会话继续用旧版）
- 新会话自动加载最新版宪法

**技术实现要求**：
- 提供 `read_constitution(version=None)` 接口，不传则返回当前生效版
- 提供 `list_constitution_versions()` 接口，列出所有版本
- 会话创建时，中间件自动调用 `read_constitution()` 并附加到prompt
- 日志记录每次会话加载的宪法版本（审计追溯）

---

### 2.2 第二层：岗位技能层（Skill Layer）

**内容**：
- 技能元数据（SKILL.md）：名称、描述、权限、版本、owner
- 标准模板文件（如FMEA表格、PSP流程图）
- 部门最佳实践（历史案例、行业指南）
- 专用工具代码（`tools/` 目录）
- 专用prompt模板（`prompts/` 目录）

**存储结构**：
```
/data/openclaw/skills/
├── registry.yaml          # 技能注册表（所有技能清单）
├── fmea/                  # 示例：FMEA技能包
│   ├── SKILL.md
│   ├── templates/
│   ├── prompts/
│   ├── tools/
│   └── tests/
├── psp/
└── email/
```

**技能注册表（registry.yaml）示例**：
```yaml
skills:
  - id: "fmea"
    name: "FMEA失效分析"
    description: "基于ISO 13849标准的失效模式与影响分析"
    owner: "quality-dept"          # 部门owner（钉钉/企业微信部门ID）
    permissions:                  # 哪些角色/部门可见
      - "rd"
      - "quality"
      - "founder"
    version: "1.2.0"
    path: "skills/fmea/"
    model: "gemini-3-pro"         # 可选指定模型
    tags: ["质量", "风险"]
    created_at: "2025-03-02"
    updated_at: "2025-03-02"
```

**维护权限**：
- 部门owner：可修改本部门技能包（Git PR + IT审核）
- IT安全团队：审核安全合规性后合并
- 最高管理员：可强制覆盖任何技能

**使用方式**：
- 员工在主入口技能市场看到权限内的技能图标
- 点击图标 → 系统读取对应技能包 → 创建subagent会话
- 会话的system prompt = 宪法 + 技能描述 + 用户个人记忆摘要

**技术实现要求**：
- 提供 `list_skills(user_role)` 接口，返回用户可用的技能列表
- 提供 `get_skill_package(skill_id, version=None)` 接口，读取技能包内容
- 提供 `validate_skill_package(skill_path)` 接口，安全检查（扫描恶意代码、权限声明）
- 技能包热加载：修改registry.yaml后，无需重启服务（或1分钟内生效）

---

### 2.3 第三层：本地记忆层（Local Memory Layer）

**内容**：
- 对话历史（当前会话 + 历史会话摘要）
- 个人偏好（格式、术语、常用设备型号）
- 自定义规则（"我的报告必须包含风险矩阵"）
- 私有草稿（未完成的FMEA、邮件模板）
- 技能定制（基于岗位技能的个性化变体）

**存储结构**：
```
/data/openclaw/memory/
├── emp_001/                    # 员工ID（与SSO账号映射）
│   ├── conversations/          # 完整对话历史（JSON，按会话ID）
│   │   ├── session_abc123.json
│   │   └── session_def456.json
│   ├── preferences.md          # 个人偏好（Markdown，可编辑）
│   ├── skills-personal/        # 个人定制的技能变体
│   │   └── fmea-custom/
│   └── index/                  # 个人RAG向量索引（Qdrant collection）
├── emp_002/
└── ...
```

**维护权限**：
- 员工本人：完全控制（读、写、删除、导出）
- 系统：自动清理超过2年的未使用会话（可配置）
- 其他任何人：无权访问（包括管理员，除非法律要求）

**使用方式**：
- 每次会话开始时，自动从 `memory/emp_{id}/` 加载摘要（最近5条对话 + preferences.md）
- 会话中，AI可自然学习用户偏好并写入 `preferences.md`（需用户确认）
- 员工可手动编辑 `preferences.md`，定义自己的规则
- 员工可导出整个 `emp_{id}/` 目录为zip，用于迁移或备份

**技术实现要求**：
- 提供 `load_user_memory(user_id, limit=5)` 接口，返回摘要（最近对话 + 偏好）
- 提供 `save_conversation(user_id, session_id, messages)` 接口，会话结束时自动调用
- 提供 `update_preferences(user_id, key, value)` 接口，更新偏好
- 提供 `export_user_memory(user_id)` 接口，导出zip
- 提供 `import_user_memory(user_id, zip_file)` 接口，导入（覆盖或合并）
- RAG索引：个人会话自动向量化，collection名 `emp_{user_id}`，支持语义检索"我之前说过的..."

---

## 3. 三层协同机制

### 3.1 会话创建流程
```python
def create_skill_session(user_id, skill_id):
    # 1. 读取宪法（当前生效版）
    constitution = read_constitution()
    
    # 2. 读取岗位技能包
    skill = get_skill_package(skill_id)
    if user.role not in skill.permissions:
        raise PermissionError("无权访问此技能")
    
    # 3. 读取用户本地记忆摘要
    user_memory = load_user_memory(user_id, limit=5)
    
    # 4. 构建system prompt
    system_prompt = f"""{constitution}

【技能：{skill.name}】
{skill.description}

模板：
{skill.templates['default']}

用户历史摘要：
{user_memory.summary}

用户偏好：
{user_memory.preferences}
"""
    
    # 5. 创建subagent会话
    session = sessions_spawn(
        runtime="subagent",
        task=system_prompt,
        model=skill.model or default_model,
        label=f"skill-{skill_id}-{user_id}"
    )
    
    # 6. 记录会话元数据（哪个技能、哪个用户、宪法版本）
    log_session_start(session.id, user_id, skill_id, constitution.version)
    
    return session.id
```

### 3.2 记忆更新策略
- **会话中**：AI可自然提取用户偏好 → 写入 `preferences.md`（需用户确认："是否保存此偏好？"）
- **会话结束时**：完整对话历史 → 保存到 `conversations/`
- **定期**：每天凌晨，系统自动为每个用户生成 `summary.md`（最近20条对话摘要），用于快速加载

### 3.3 跨会话数据引用
- 禁止直接访问其他员工的本地记忆
- 通过共享技能包或公司知识库（RAG）实现协作
- 示例：FMEA分析完成 → 保存到部门知识库 → 邮件助手可从知识库读取

---

## 4. 权限控制矩阵

| 操作 | 宪法层 | 岗位技能层 | 本地记忆层 |
|------|--------|-----------|-----------|
| **员工读取** | ✅ 自动加载 | ✅ 按权限显示技能 | ✅ 仅自己的 |
| **员工修改** | ❌ 禁止 | ❌ 禁止（可申请定制副本） | ✅ 完全自主 |
| **部门owner修改** | ❌ 禁止 | ✅ 本部门技能包（Git PR） | ❌ 不能改别人 |
| **最高管理员修改** | ✅ 宪法修订 | ✅ 任何技能（紧急覆盖） | ❌ 不能改个人 |
| **IT安全审核** | ❌ 不适用 | ✅ 审核安全合规 | ❌ 不涉及 |
| **跨员工共享** | ❌ 不适用 | ✅ 技能包本身共享 | ✅ 用户主动分享 |

**强制约束**：
- 所有AI输出必须遵守宪法层（系统中间件拦截违规）
- 技能包加载前必须通过安全检查（扫描恶意代码、权限声明）
- 本地记忆访问必须验证 `user_id == session.user_id`

---

## 5. 接口规范

### 5.1 宪法管理API
| 接口 | 方法 | 权限 | 说明 |
|------|------|------|------|
| `GET /constitution/current` | 获取当前生效宪法 | 全员只读 | 返回markdown + 版本号 |
| `GET /constitution/versions` | 列出所有版本 | 管理员 | 返回版本历史 |
| `POST /constitution/propose` | 提案修改 | 管理员 | 需提交diff、理由、影响评估 |
| `POST /constitution/approve/{version}` | 批准版本 | 安全委员会+技术委员会 | 双签生效 |

### 5.2 技能管理API
| 接口 | 方法 | 权限 | 说明 |
|------|------|------|------|
| `GET /skills/list` | 列出可用技能 | 全员 | 返回当前用户权限内的技能 |
| `GET /skills/{id}` | 获取技能包 | 有权限员工 | 返回SKILL.md、模板、工具 |
| `POST /skills/validate` | 安全校验 | IT安全团队 | 扫描技能包，返回合规报告 |
| `POST /skills/register` | 注册新技能 | 部门owner | 提交技能包路径，进入审核 |

### 5.3 个人记忆API
| 接口 | 方法 | 权限 | 说明 |
|------|------|------|------|
| `GET /memory/{user_id}/summary` | 加载记忆摘要 | 仅自己 | 返回最近对话+偏好 |
| `POST /memory/{user_id}/conversation` | 保存会话 | 系统自动 | 会话结束时调用 |
| `PUT /memory/{user_id}/preferences` | 更新偏好 | 仅自己 | 键值对更新 |
| `GET /memory/{user_id}/export` | 导出zip | 仅自己 | 导出全部记忆 |
| `POST /memory/{user_id}/import` | 导入zip | 仅自己 | 覆盖或合并 |

---

## 6. 非功能性需求

### 6.1 性能
- 宪法加载：< 50ms（本地文件）
- 技能包加载：< 200ms（包含模板读取）
- 个人记忆摘要加载：< 100ms（最近5条对话）
- 会话创建端到端：< 1秒

### 6.2 可用性
- 宪法服务：99.99%（核心基础设施）
- 技能注册表：99.9%
- 个人记忆存储：99.95%
- 支持水平扩展（无状态服务）

### 6.3 安全
- 宪法文件：只读，不可篡改（文件系统权限600）
- 技能包：上传前病毒扫描，代码静态分析
- 个人记忆：传输加密（TLS），存储加密（AES-256）
- 审计日志：所有API调用记录（谁、何时、做了什么）

### 6.4 可扩展性
- 支持1000+并发会话
- 支持100+技能包注册
- 支持10000+员工个人记忆
- 技能包大小限制：< 100MB（避免性能下降）

---

## 7. 实施路线图

### Phase 1（2周）：基础设施
- 搭建 `/data/openclaw/` 目录结构
- 实现宪法层注入（自动加载到prompt）
- 实现技能注册表（registry.yaml）解析
- 实现个人记忆存储API（读写）

### Phase 2（2周）：权限与安全
- 实现RBAC权限检查（用户角色 → 技能可见性）
- 实现技能包安全扫描（恶意代码检测）
- 实现个人记忆访问控制中间件
- 实现审计日志（所有三层操作）

### Phase 3（1周）：RAG集成
- 个人记忆RAG索引（Qdrant）
- 中央知识库RAG（公司/部门级）
- 会话开始时自动检索相关历史

### Phase 4（1周）：测试与试点
- 单元测试：三层API
- 集成测试：完整会话创建流程
- 小范围试点：10人，3个技能（FMEA、PSP、邮件）
- 修复问题，优化性能

### Phase 5（持续）：推广
- 逐步增加技能包（按部门需求）
- 全员培训（三层架构使用）
- 收集反馈，迭代优化

---

## 8. 验收标准

### 8.1 宪法层
- [ ] 每个会话的system prompt包含完整宪法
- [ ] 修改宪法后，新会话自动加载新版，老会话不变
- [ ] 审计日志记录每个会话使用的宪法版本

### 8.2 岗位技能层
- [ ] 技能注册表可动态添加，无需改代码
- [ ] 员工只能看到权限内的技能
- [ ] 技能包加载前通过安全检查（自动拒绝危险代码）
- [ ] 部门owner可提交技能更新PR，IT审核后生效

### 8.3 本地记忆层
- [ ] 员工可查看、编辑自己的偏好文件
- [ ] 会话历史自动保存，可检索
- [ ] 个人RAG支持语义搜索"我之前..."
- [ ] 导出/导入功能正常，数据完整性校验

### 8.4 协同工作
- [ ] 员工A创建FMEA会话 → B无权访问A的会话历史
- [ ] 技能包更新后，员工可选择"继续用旧版"或"升级"
- [ ] 宪法修改不影响正在运行的会话

---

## 9. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 宪法层注入失败 | 会话无法创建 | 降级：使用默认宪法，告警 |
| 技能包恶意代码 | 系统被入侵 | 上传前安全扫描 + 沙箱测试 |
| 个人记忆泄露 | 隐私事故 | 严格权限控制 + 加密存储 + 审计 |
| 性能瓶颈（RAG） | 会话创建慢 | 缓存常用技能包 + 异步索引 |
| 技能权限配置错误 | 越权访问 | 定期权限审计 + 最小权限原则 |

---

## 10. 附录

### A. 目录结构总览
```
/data/openclaw/
├── constitution/              # 宪法层
│   ├── constitution.md       # 当前生效版
│   └── versions/
├── skills/                    # 岗位技能层
│   ├── registry.yaml
│   ├── fmea/
│   └── psp/
├── memory/                    # 本地记忆层
│   ├── emp_001/
│   └── emp_002/
└── rag-index/                # RAG向量库（Qdrant数据）
```

### B. 三层数据流示例
```
用户点击"FMEA" 
→ 读取宪法（V1.0） 
→ 读取技能包（fmea/1.2.0） 
→ 读取用户摘要（emp_001最近5条） 
→ 合并为system prompt 
→ 创建subagent会话 
→ 返回会话ID给前端
```

### C. 术语表
- **Subagent**：临时创建的AI会话，独立上下文
- **Skill**：可插拔的功能模块（FMEA、PSP等）
- **RAG**：检索增强生成，向量化存储与检索
- **RBAC**：基于角色的访问控制

---

**文档结束**  
**下一步**：IT部门评估可行性，分配资源，按路线图实施。
