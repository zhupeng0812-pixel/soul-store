---
id: desktop-003-phase-c-page-shortcuts-rerun-20260313
title: Soul Desktop Phase C Page Shortcuts Rerun 2026-03-13
type: test
status: partial
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/tests/desktop/desktop-003-phase-c-shortcuts-rerun-20260313.md
  - docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md
  - docs/tests/desktop/desktop-003-desktop-experience-checklist-v1.md
  - soul-desktop/src/desktop/views/DesktopWorkspaceFilesView.vue
  - soul-desktop/src/desktop/views/DesktopWorkspaceCollaborateView.vue
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-c
---
# Soul Desktop Page Shortcuts Rerun

## 1. Execution
- Date: 2026-03-13
- Runner: Codex
- Environment: Windows local dev environment
- Method: `Playwright + Electron` real-window smoke
- Dev server: `http://127.0.0.1:7175`

## 2. Scope
- Re-run page-level shortcuts on a temporary `local_shell` workspace backed by a real local folder
- Verify Files page focus and refresh shortcuts
- Verify Collaborate page focus and refresh shortcuts
- Attempt `Ctrl/Cmd+Enter` on Collaborate and record whether the environment can form a valid send state
- Explicitly record remote-only file-tree mutation shortcuts that were not covered in this local-workspace pass

## 3. Results
| Module | Check | Result | Evidence |
| --- | --- | --- | --- |
| Files page | `Ctrl/Cmd+Shift+E` focuses the file tree | PASS | `document.activeElement` became the `div.desktop-panel-strong[tabindex="0"]` tree shell; route stayed at `#/desktop/workspaces/{id}/files`; visible modal mask count stayed `0` |
| Files page | `F5` refreshes the view without browser reload or overlay | PASS | Route stayed unchanged; in-window marker remained present; `.n-tree` and `README.md` stayed visible; visible modal mask count stayed `0` |
| Files page | `F2` rename selected entry | NOT RUN | This command is gated to `remote_shell` workspaces and needs a real selectable remote file entry |
| Files page | `Delete` delete selected entry | NOT RUN | This command is gated to `remote_shell` workspaces and needs a real selectable remote file entry |
| Collaborate page | `Ctrl/Cmd+Shift+L` focuses the composer | PASS | `document.activeElement` became the collaborate `TEXTAREA`; the textarea exposed the expected Ask-mode composer placeholder; visible modal mask count stayed `0` |
| Collaborate page | `F5` refreshes the view without browser reload or overlay | PASS | Route stayed unchanged; in-window marker remained present; composer textarea stayed visible; visible modal mask count stayed `0` |
| Collaborate page | `Ctrl/Cmd+Enter` sends the current message | BLOCKED | Current desktop settings expose `0` enabled models, so the page cannot form a valid send state for `submitCurrentMessage()` |

## 4. Notes
- The rerun created a temporary `local_shell` workspace record pointed at `D:\code\soul-store\output\playwright\desktop-remaining-shortcuts-smoke-20260313\workspace-fixture` and removed the workspace record after the script finished.
- The backing fixture folder was intentionally kept on disk for reproducibility; it contains `README.md`, `docs/notes.md`, and `src/index.ts`.
- No modal mask or abnormal overlay was observed in the four passing interactions in this rerun.
- The `Ctrl/Cmd+Enter` result is an environment blocker, not evidence of a shortcut regression.

## 5. Artifacts
- `D:\code\soul-store\output\playwright\desktop-remaining-shortcuts-smoke-20260313\files-focus-tree.png`
- `D:\code\soul-store\output\playwright\desktop-remaining-shortcuts-smoke-20260313\files-after-f5.png`
- `D:\code\soul-store\output\playwright\desktop-remaining-shortcuts-smoke-20260313\collaborate-focus-composer.png`
- `D:\code\soul-store\output\playwright\desktop-remaining-shortcuts-smoke-20260313\collaborate-after-f5.png`
- `D:\code\soul-store\output\playwright\desktop-remaining-shortcuts-smoke-20260313\collaborate-after-ctrl-enter.png`

## 6. Next
- Re-run input-focus conflict checks now that the page-level focus and refresh shortcuts have current evidence.
- Re-run `Ctrl/Cmd+Enter` after enabling at least one usable local model in Desktop settings.
- Cover the remote-only Files page shortcuts `F2` and `Delete` with a real `remote_shell` workspace and a selectable remote file entry.
