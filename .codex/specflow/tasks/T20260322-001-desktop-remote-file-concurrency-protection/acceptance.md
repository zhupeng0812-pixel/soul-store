# 验收记录（acceptance）

## 当前结论
- 状态：部分验收
- 结论：
  - Core 与 Desktop 的并发写保护主链路已落地，代码级验收通过。
  - 远程文本文件已具备 `versionToken -> baseVersionToken -> 409 conflict -> 冲突动作` 闭环。
  - 仍缺一次真实 Desktop 手工联调，用于确认在远程工作区里构造冲突时，UI 文案、动作顺序和静默保存阻断都符合预期。

## 验收证据
1. Core 并发接口验证
   - `cd /mnt/d/code/soul-store/soulstore-core && .venv/bin/pytest -q -s tests/test_openclaw_file_concurrency.py`
   - 结果：`4 passed in 0.23s`
2. Desktop 冲突链路验证
   - `cd /mnt/d/code/soul-store/soul-desktop && node --test tests/remote-file-concurrency.test.mjs tests/remote-preview-rename.test.mjs`
   - 结果：`6/6` 通过
3. Electron bridge 语法检查
   - `node --check /mnt/d/code/soul-store/soul-desktop/electron/cloud-manager.mjs`
   - `node --check /mnt/d/code/soul-store/soul-desktop/electron/main.mjs`
   - `node --check /mnt/d/code/soul-store/soul-desktop/electron/preload.mjs`
   - 结果：通过

## 验收项状态
1. 已通过：远程文本文件读取响应返回稳定的 `versionToken`
   - Core `?include_meta=true` 结构化读取已返回 `version_token`
   - Desktop 已消费并保存到 `DesktopFileContent.versionToken`
2. 已通过：保存时带 `baseVersionToken`，远端变更后返回 `409 conflict`
   - Core 已支持 `base_version_token` 与 `force`
   - Desktop 文本保存已带 `baseVersionToken`
3. 已通过：Desktop 能明确区分冲突与普通保存失败
   - `remote_file_conflict` 已映射为结构化冲突结果，不再只是普通错误字符串
4. 已通过：冲突后支持重新加载远端、覆盖保存、另存副本
   - 冲突条与 3 个动作已在 [DesktopRemotePreviewPane.vue](/mnt/d/code/soul-store/soul-desktop/src/desktop/components/DesktopRemotePreviewPane.vue) 落地
5. 已通过：冲突时本地草稿不丢失，静默保存不会静默覆盖远端
   - 冲突时会停留当前文件并保留草稿
   - 静默保存冲突会返回 `false`，阻断后续导航/切换

## 剩余风险
1. 尚未做真实 Desktop 手工联调
   - 需要在远程工作区里构造“用户本地草稿 + 远端文件被其他来源修改”的真实冲突，确认交互顺序
2. 第一版没有 diff / merge
   - 当前只支持重新加载、覆盖保存、另存副本
3. `DesktopRemotePreviewPane.vue` 仍是混合 `CRLF/LF` 风格文件
   - 本轮未重刷整文件换行符，避免扩大无关 diff

## 建议的下一次手工联调用例
1. 打开远程 `md` / `json` / `py` 文本文件并本地修改，不保存
2. 在远端用其他入口修改同一文件
3. 回到 Desktop 点击保存，确认出现冲突条
4. 依次验证：
   - 重新加载远端
   - 覆盖保存
   - 另存副本
