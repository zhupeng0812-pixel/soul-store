---
id: desktop-003-phase-c-shortcuts-rerun-20260313
title: Soul Desktop Phase C Shortcuts Rerun 2026-03-13
type: test
status: passed
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/tests/desktop/desktop-003-phase-c-smoke-results-20260313.md
  - docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md
  - docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md
  - soul-desktop/src/desktop/commands/default-commands.ts
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-c
---
# Soul Desktop Shortcuts Rerun

## 1. Execution
- Date: 2026-03-13
- Runner: Codex
- Environment: Windows local dev environment
- Method: `Playwright + Electron` real-window smoke
- Dev server: `http://127.0.0.1:7175`

## 2. Scope
- Verify the remapped sidebar shortcut `Ctrl/Cmd+B`
- Re-run the previously blocked workspace shortcuts `Ctrl/Cmd+1 / 2 / 3`
- Verify that remote workspaces still do not jump to an unsupported Runtime page on `Ctrl/Cmd+3`

## 3. Results
| Module | Check | Result | Evidence |
| --- | --- | --- | --- |
| Sidebar | `Ctrl+B` on `#/desktop/workspaces` toggles the sidebar | PASS | Sidebar class changed from `w-[78px]` to `w-[236px]`; visible modal mask count stayed `0` before and after |
| Local workspace | `Ctrl+2` opens Files | PASS | Route changed to `#/desktop/workspaces/{id}/files` |
| Local workspace | `Ctrl+3` opens Runtime | PASS | Route changed to `#/desktop/workspaces/{id}/runtime` |
| Local workspace | `Ctrl+1` returns to Collaborate | PASS | Route changed back to `#/desktop/workspaces/{id}` |
| Remote workspace guard | `Ctrl+3` on a `remote_shell` workspace does not jump to Runtime | PASS | Route stayed at `#/desktop/workspaces/{id}` |

## 4. Notes
- This rerun used a temporary local workspace created during the script, then cleaned up.
- The remote-workspace guard check used a temporary `remote_shell` workspace record to validate route behavior without relying on a specific existing instance.
- The earlier `Ctrl+Shift+A` mask issue is no longer an active shortcut-path failure after the default binding moved to `Ctrl/Cmd+B`.

## 5. Artifacts
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\workspaces-before-toggle.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\workspaces-after-toggle.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\local-workspace-collaborate.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\local-workspace-files.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\local-workspace-runtime.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\local-workspace-collaborate-return.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\remote-workspace-before-ctrl3.png`
- `D:\code\soul-store\output\playwright\desktop-shortcuts-smoke-20260313\remote-workspace-after-ctrl3.png`

## 6. Next
- Continue with file-page shortcuts: `Cmd/Ctrl+Shift+E`, `F5`, `F2`, `Delete`
- Continue with collaborate-page shortcuts: `Cmd/Ctrl+Shift+L`, `Cmd/Ctrl+Enter`, `F5`
- Re-run the input-focus conflict checks after those page-level shortcuts are covered
