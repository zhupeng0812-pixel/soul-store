import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop code editor uses CodeMirror 6 packages', async () => {
  const packageSource = await fs.readFile(
    new URL('../package.json', import.meta.url),
    'utf8',
  )
  const componentSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopCodeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(packageSource, /"@codemirror\/lang-markdown"/)
  assert.match(packageSource, /"@codemirror\/view"/)
  assert.match(packageSource, /"@codemirror\/state"/)
  assert.match(packageSource, /"@codemirror\/commands"/)
  assert.doesNotMatch(packageSource, /"codemirror-editor-vue3"/)
  assert.doesNotMatch(packageSource, /"@types\/codemirror"/)
  assert.match(componentSource, /from '@codemirror\/state'/)
  assert.match(componentSource, /from '@codemirror\/view'/)
  assert.match(componentSource, /from '@codemirror\/commands'/)
  assert.doesNotMatch(componentSource, /codemirror-editor-vue3/)
  assert.doesNotMatch(componentSource, /from 'codemirror'/)
  assert.doesNotMatch(componentSource, /\bbasicSetup\b/)
  assert.doesNotMatch(componentSource, /import type \{ Editor \} from 'codemirror'/)
  assert.match(componentSource, /markdownLivePreviewExtension/)
  assert.match(componentSource, /cm-markdown-live-preview-editor/)
  assert.match(componentSource, /createMarkdownInteractionExtension/)
  assert.match(componentSource, /desktopApi\.app\.openExternal/)
  assert.match(componentSource, /normalizeSafeExternalUrl/)
  assert.match(componentSource, /data-md-link-target/)
  assert.match(componentSource, /emit\('open-link', resolvedTarget\)/)
  assert.match(componentSource, /if \(!event\.metaKey && !event\.ctrlKey\) return null/)
  assert.match(componentSource, /mousedown\(event, view\)/)
})

test('markdown preview sync uses the shared editor controller instead of CM5 editor APIs', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/utils/markdown-preview-sync.ts', import.meta.url),
    'utf8',
  )

  assert.match(source, /DesktopCodeEditorController/)
  assert.match(source, /editor\.getSourceLine\(\)/)
  assert.match(source, /editorRef\.value\.scrollBy\(event\.deltaY\)/)
  assert.doesNotMatch(source, /getScrollInfo\(/)
  assert.doesNotMatch(source, /lineAtHeight\(/)
  assert.doesNotMatch(source, /heightAtLine\(/)
  assert.doesNotMatch(source, /from 'codemirror'/)
})

test('markdown editor exposes a persistent icon toolbar, save hook, and image paste handler for local and remote previews', async () => {
  const editorSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopCodeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(editorSource, /desktop-markdown-toolbar/)
  assert.match(editorSource, /props\.kind === 'markdown' && !props\.readonly/)
  assert.match(editorSource, /emit\('request-save'\)/)
  assert.match(editorSource, /DesktopIcon :name="action\.icon"/)
  assert.match(editorSource, /aria-label="action\.title"/)
  assert.match(editorSource, /icon: 'format-bold'/)
  assert.match(editorSource, /icon: 'save'/)
  assert.match(editorSource, /wrapSelection\('\*\*', '\*\*', '粗体'\)/)
  assert.match(editorSource, /replaceSelectedLines/)
  assert.match(editorSource, /pasteImageHandler/)
  assert.match(editorSource, /desktopApi\.app\.saveClipboardImage/)
  assert.match(editorSource, /insertMarkdownImage\(/)
  assert.match(editorSource, /clipboardIncludesImageData/)
  assert.match(editorSource, /undo\(view\)/)
  assert.match(editorSource, /redo\(view\)/)
})

test('desktop code editor keeps gutter colors aligned with the editor surface in dark theme', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopCodeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /\.cm-content': \{[\s\S]*caretColor: 'var\(--desktop-text\)'/)
  assert.match(source, /\.cm-cursor, \.cm-dropCursor': \{[\s\S]*borderLeftColor: 'var\(--desktop-text\)'/)
  assert.match(source, /\.cm-gutters': \{[\s\S]*borderRight: '1px solid var\(--desktop-border\)'/)
  assert.match(source, /\.cm-gutters': \{[\s\S]*backgroundColor: 'var\(--desktop-panel-strong\)'/)
  assert.match(source, /\.cm-gutterElement': \{[\s\S]*color: 'var\(--desktop-soft\)'/)
  assert.match(source, /\.cm-gutterElement': \{[\s\S]*backgroundColor: 'var\(--desktop-panel-strong\)'/)
  assert.match(source, /\.cm-activeLineGutter': \{[\s\S]*color: 'var\(--desktop-text\)'/)
  assert.match(source, /\.cm-activeLineGutter': \{[\s\S]*color-mix\(in srgb, var\(--desktop-highlight\) 24%, var\(--desktop-panel-strong\)\)/)
  assert.match(source, /\.cm-activeLine': \{[\s\S]*color-mix\(in srgb, var\(--desktop-highlight\) 16%, transparent\)/)
  assert.match(source, /\.cm-placeholder': \{[\s\S]*color: 'var\(--desktop-soft\)'/)
})

test('markdown files use BlockSuite editor while other text files stay on CM6', async () => {
  const packageSource = await fs.readFile(
    new URL('../package.json', import.meta.url),
    'utf8',
  )
  const localPreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remotePreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const blockSuiteSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopBlockSuiteMarkdownEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(packageSource, /"@blocksuite\/blocks"/)
  assert.match(packageSource, /"@blocksuite\/presets"/)
  assert.match(packageSource, /"@blocksuite\/store"/)
  assert.match(packageSource, /"@toeverything\/theme"/)
  assert.match(localPreviewSource, /DesktopBlockSuiteMarkdownEditor/)
  assert.match(localPreviewSource, /v-if="isMarkdownDocument"/)
  assert.match(remotePreviewSource, /DesktopBlockSuiteMarkdownEditor/)
  assert.match(remotePreviewSource, /v-if="isMarkdownDocument"/)
  assert.match(blockSuiteSource, /MarkdownTransformer\.importMarkdownToDoc/)
  assert.match(blockSuiteSource, /MarkdownAdapter/)
  assert.match(blockSuiteSource, /AffineEditorContainer/)
  assert.match(blockSuiteSource, /emit\('request-save'\)/)
  assert.match(blockSuiteSource, /emit\('quote-selection', quoteSelection\.value\)/)
  assert.match(blockSuiteSource, /emit\('open-link', target\)/)
  assert.match(blockSuiteSource, /desktopApi\.app\.openExternal/)
  assert.match(blockSuiteSource, /class="desktop-blocksuite-host data-view-popup-container h-full w-full overflow-hidden"/)
  assert.match(blockSuiteSource, /\.desktop-blocksuite-host :deep\(editor-host\) \{\s*position: relative;/)
})

test('workspace file quote flow is wired from CM6 editor to workbench assistant composer', async () => {
  const editorSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopCodeEditor.vue', import.meta.url),
    'utf8',
  )
  const localPreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remotePreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const remoteAssistantSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const localAssistantSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopAssistantPanel.vue', import.meta.url),
    'utf8',
  )
  const quoteUtilSource = await fs.readFile(
    new URL('../src/desktop/utils/workspace-file-quote.ts', import.meta.url),
    'utf8',
  )

  assert.match(editorSource, /quote-selection/)
  assert.match(editorSource, /createQuoteSelectionExtension/)
  assert.match(editorSource, /引用选中内容到对话/)
  assert.match(editorSource, /emit\('quote-selection', quoteSelection\.value\)/)
  assert.match(localPreviewSource, /handleEditorQuoteSelection/)
  assert.match(localPreviewSource, /inferWorkspaceFileQuoteLanguage/)
  assert.match(localPreviewSource, /@quote-selection="handleEditorQuoteSelection"/)
  assert.match(remotePreviewSource, /handleEditorQuoteSelection/)
  assert.match(remotePreviewSource, /inferWorkspaceFileQuoteLanguage/)
  assert.match(remotePreviewSource, /@quote-selection="handleEditorQuoteSelection"/)
  assert.match(workbenchSource, /handleWorkspaceFileQuote/)
  assert.match(workbenchSource, /insertWorkspaceQuote/)
  assert.match(workbenchSource, /@quote-selection="handleWorkspaceFileQuote"/)
  assert.match(workbenchSource, /if \(!String\(request\.filePath \|\| ''\)\.trim\(\)\) return/)
  assert.match(remoteAssistantSource, /function insertWorkspaceQuote/)
  assert.match(remoteAssistantSource, /formatWorkspaceFileQuote/)
  assert.match(remoteAssistantSource, /formatWorkspaceFileQuotePreview/)
  assert.match(remoteAssistantSource, /pendingWorkspaceQuotes/)
  assert.match(remoteAssistantSource, /buildComposerPayload/)
  assert.match(remoteAssistantSource, /已添加文件引用/)
  assert.match(localAssistantSource, /function insertWorkspaceQuote/)
  assert.match(localAssistantSource, /formatWorkspaceFileQuote/)
  assert.match(localAssistantSource, /formatWorkspaceFileQuotePreview/)
  assert.match(localAssistantSource, /pendingWorkspaceQuotes/)
  assert.match(localAssistantSource, /buildComposerPayload/)
  assert.match(quoteUtilSource, /formatWorkspaceFileQuote/)
  assert.match(quoteUtilSource, /formatWorkspaceFileQuotePreview/)
  assert.match(quoteUtilSource, /inferWorkspaceFileQuoteLanguage/)
  assert.match(quoteUtilSource, /describeWorkspaceFileQuoteSubject/)
  assert.match(quoteUtilSource, /Word 文档/)
  assert.match(quoteUtilSource, /Excel 表格/)
  assert.match(quoteUtilSource, /PowerPoint 演示文稿/)
  assert.match(quoteUtilSource, /引用\$\{subject\} \\`/)
})

test('workspace file reference fallback is wired from file tree and preview panes into split chat', async () => {
  const localPreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remotePreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const localTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileTree.vue', import.meta.url),
    'utf8',
  )
  const remoteTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )
  const workbenchSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )
  const filesViewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const commandEventsSource = await fs.readFile(
    new URL('../src/desktop/commands/command-events.ts', import.meta.url),
    'utf8',
  )
  const quoteUtilSource = await fs.readFile(
    new URL('../src/desktop/utils/workspace-file-quote.ts', import.meta.url),
    'utf8',
  )

  assert.match(quoteUtilSource, /createWorkspaceFileReferenceRequest/)
  assert.match(localPreviewSource, /quoteCurrentFile/)
  assert.match(localPreviewSource, /引用到对话/)
  assert.match(remotePreviewSource, /quoteCurrentFile/)
  assert.match(remotePreviewSource, /引用到对话/)
  assert.match(localTreeSource, /quote-file/)
  assert.match(localTreeSource, /handleContextMenuAction\('quote'\)/)
  assert.match(remoteTreeSource, /quote-file/)
  assert.match(remoteTreeSource, /handleContextMenuAction\('quote'\)/)
  assert.match(localPreviewSource, /@quote-selection="handleEditorQuoteSelection"/)
  assert.match(remotePreviewSource, /@quote-selection="handleEditorQuoteSelection"/)
  assert.match(workbenchSource, /DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST/)
  assert.match(workbenchSource, /handleWorkspaceChatQuoteRequest/)
  assert.match(workbenchSource, /handleFileReferenceQuote/)
  assert.doesNotMatch(workbenchSource, /if \(!request\.selectionText\.trim\(\)\) return/)
  assert.match(filesViewSource, /dispatchDesktopCommandEvent\(DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST/)
  assert.match(filesViewSource, /@quote-selection="dispatchQuoteToWorkbench"/)
  assert.match(commandEventsSource, /DESKTOP_WORKSPACE_CHAT_QUOTE_REQUEST/)
  assert.match(commandEventsSource, /DesktopWorkspaceChatQuoteRequestDetail/)
  assert.match(localPreviewSource, /DesktopCodeEditor/)
  assert.match(remotePreviewSource, /DesktopCodeEditor/)
  assert.match(localPreviewSource, /DesktopBlockSuiteMarkdownEditor/)
  assert.match(remotePreviewSource, /DesktopBlockSuiteMarkdownEditor/)
  assert.match(localTreeSource, /引用到对话/)
  assert.match(remoteTreeSource, /引用到对话/)
})

test('quote popovers close on left click outside the action button', async () => {
  const codeEditorSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopCodeEditor.vue', import.meta.url),
    'utf8',
  )
  const blocksuiteSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopBlockSuiteMarkdownEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(codeEditorSource, /if \(event\.button !== 0\) return/)
  assert.match(codeEditorSource, /if \(target && contextMenuRef\.value\?\.contains\(target\)\) return/)
  assert.match(codeEditorSource, /hideQuoteMenu\(\)/)
  assert.match(blocksuiteSource, /if \(event\.button !== 0\) return/)
  assert.match(blocksuiteSource, /if \(target instanceof Node && quoteMenuRef\.value\?\.contains\(target\)\) return/)
  assert.doesNotMatch(blocksuiteSource, /containerRef\.value\?\.contains\(target\) \|\| quoteMenuRef\.value\?\.contains\(target\)/)
})

test('markdown live preview extension is driven by CM6 decorations', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/editor/markdown-live-preview.ts', import.meta.url),
    'utf8',
  )

  assert.match(source, /ViewPlugin/)
  assert.match(source, /Decoration/)
  assert.match(source, /matchAll/)
  assert.match(source, /cm-md-live-heading-line-1/)
  assert.match(source, /cm-md-live-strong/)
  assert.match(source, /cm-md-live-code/)
  assert.match(source, /cm-md-live-link/)
  assert.match(source, /cm-md-live-code-block-line/)
  assert.match(source, /cm-md-live-table-line/)
  assert.match(source, /cm-md-live-table-line--body-alt/)
  assert.match(source, /cm-md-live-table-line--body-last/)
  assert.match(source, /cm-md-live-table-row-content/)
  assert.match(source, /splitMarkdownTableCells/)
  assert.match(source, /alignments/)
  assert.match(source, /cm-md-live-hr-line/)
  assert.match(source, /cm-md-live-paragraph-line/)
  assert.match(source, /cm-md-live-quote-line--first/)
  assert.match(source, /cm-md-live-list-line--first/)
  assert.match(source, /cm-md-live-callout-line/)
  assert.match(source, /cm-md-live-callout-line--body/)
  assert.match(source, /cm-md-live-image-alt/)
  assert.match(source, /cm-md-live-reference-line/)
  assert.match(source, /cm-md-live-code-keyword/)
  assert.match(source, /cm-md-live-task-line--checked/)
  assert.match(source, /cm-md-live-math/)
  assert.match(source, /cm-md-live-highlight/)
  assert.match(source, /wikilinkPattern/)
  assert.match(source, /cm-md-live-wikilink-widget/)
  assert.match(source, /cm-md-live-embed-widget/)
  assert.match(source, /cm-md-live-setext-underline/)
  assert.match(source, /cm-md-live-frontmatter-body/)
  assert.match(source, /cm-md-live-frontmatter-fence/)
  assert.match(source, /htmlCommentPattern/)
  assert.match(source, /autolinkPattern/)
  assert.match(source, /referenceLinkPattern/)
  assert.match(source, /resolveMarkdownLinkAtPosition/)
  assert.match(source, /collectReferenceDefinitions/)
  assert.match(source, /parseCalloutLine/)
  assert.match(source, /resolveMarkdownLinkAtOffset/)
  assert.match(source, /function decorateActiveMarkdownLine/)
  assert.match(source, /decorateActiveMarkdownLine\(/)
  assert.match(source, /Decoration\.replace/)
  assert.match(source, /Decoration\.line/)
  assert.match(source, /Decoration\.set\(decorations, true\)/)
  assert.doesNotMatch(source, /RangeSetBuilder/)
  assert.doesNotMatch(source, /block:\s*true/)
})
