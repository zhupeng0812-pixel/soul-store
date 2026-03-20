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
  assert.match(source, /Decoration\.replace/)
  assert.match(source, /Decoration\.line/)
  assert.match(source, /Decoration\.set\(decorations, true\)/)
  assert.doesNotMatch(source, /RangeSetBuilder/)
  assert.doesNotMatch(source, /block:\s*true/)
})
