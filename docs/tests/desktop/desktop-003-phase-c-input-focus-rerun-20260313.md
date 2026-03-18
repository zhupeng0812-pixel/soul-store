---
id: desktop-003-phase-c-input-focus-rerun-20260313
title: Soul Desktop Phase C Input Focus Rerun 2026-03-13
type: test
status: partial
track: desktop
owner: codex
created: 2026-03-13
updated: 2026-03-13
related_docs:
  - docs/tests/desktop/desktop-003-phase-c-page-shortcuts-rerun-20260313.md
  - docs/tests/desktop/desktop-003-phase-c-smoke-checklist-v1.md
  - soul-desktop/src/desktop/commands/default-commands.ts
  - soul-desktop/tests/desktop-commands.test.mjs
module: workbench-and-workspace
mainline_stage: efficiency
source_tasks:
  - .codex/specflow/tasks/20260313-desktop-workbench-phase-c
---
# Soul Desktop Input Focus Rerun

## 1. Execution
- Date: 2026-03-13
- Runner: Codex
- Environment: Windows local dev environment
- Method: `Playwright + Electron` real-window smoke
- Dev server: `http://127.0.0.1:7175`

## 2. Scope
- Verify that text inputs suppress the global shortcut layer
- Cover both collaborate `textarea` and a regular `input` on the Skills page
- Re-check collaborate `Enter` and `Ctrl/Cmd+Enter` behavior in the current environment
- Record any remaining blockers that still require remote-shell or model-enabled setup

## 3. Regression And Fix
- The first input-focus smoke in this turn exposed a real regression: `Ctrl/Cmd+P`, `Ctrl/Cmd+Shift+P`, `Ctrl/Cmd+K`, `Ctrl/Cmd+Shift+F`, and `Ctrl/Cmd+,` still opened palettes or routed away while a text input was focused.
- Root cause: several global shortcut commands in `default-commands.ts` used `when: () => true`, which bypassed the command system's `isTextInput` guard.
- Fix: introduced `whenNotTextInput` and applied it to the global default-shortcut commands, then added a regression assertion in `tests/desktop-commands.test.mjs`.

## 4. Results
| Module | Check | Result | Evidence |
| --- | --- | --- | --- |
| Collaborate textarea | Plain typing stays in the composer | PASS | Text changed from `focus smoke` to `focus smoke xyz`; route stayed unchanged; visible modal mask count stayed `0` |
| Collaborate textarea | `Ctrl/Cmd+P` does not open Quick Open | PASS | Route stayed at `#/desktop/workspaces/{id}`; no modal mask appeared; focus stayed on the same `TEXTAREA` |
| Collaborate textarea | `Ctrl/Cmd+Shift+P` and `Ctrl/Cmd+K` do not open Command Palette | PASS | Route stayed unchanged; no modal mask appeared; focus stayed on the same `TEXTAREA` |
| Collaborate textarea | `Ctrl/Cmd+Shift+F` does not open Search entry | PASS | Route stayed unchanged; no modal mask appeared; focus stayed on the same `TEXTAREA` |
| Collaborate textarea | `Ctrl/Cmd+,` does not jump to Settings | PASS | Route stayed unchanged; no modal mask appeared; focus stayed on the same `TEXTAREA` |
| Skills search input | `Ctrl/Cmd+P`, `Ctrl/Cmd+Shift+P`, `Ctrl/Cmd+K`, `Ctrl/Cmd+Shift+F`, `Ctrl/Cmd+,` are all suppressed | PASS | Route stayed at `#/desktop/skills`; no modal mask appeared; focus stayed on the same search `INPUT`; input value stayed `skills smoke` |
| Collaborate send | `Enter` and `Ctrl/Cmd+Enter` send semantics | BLOCKED | Current desktop settings expose `0` enabled models, so send semantics cannot be validated in a real sendable state |
| Files rename input | Rename-input conflict against `F2 / Delete` | NOT RUN | Still requires a real `remote_shell` workspace with a selectable remote file entry |

## 5. Verification
- `cd soul-desktop && node --test tests/desktop-commands.test.mjs`
- `cd soul-desktop && npm run build`
- `Playwright + Electron` rerun after the fix showed the previously failing global shortcuts were suppressed in both tested input types

## 6. Artifacts
- `D:\code\soul-store\output\playwright\desktop-input-focus-smoke-20260313\collaborate-textarea-focus-conflict.png`
- `D:\code\soul-store\output\playwright\desktop-input-focus-smoke-20260313\skills-search-input-focus-conflict.png`

## 7. Next
- Re-run collaborate `Enter` / `Ctrl/Cmd+Enter` once Desktop settings have at least one usable local model enabled.
- Cover the Files rename-input conflict case with a real `remote_shell` workspace and a selectable remote file entry.
