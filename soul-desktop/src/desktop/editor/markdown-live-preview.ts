import { type Extension, type Range } from '@codemirror/state'
import {
  Decoration,
  EditorView,
  ViewPlugin,
  WidgetType,
  type DecorationSet,
  type ViewUpdate,
} from '@codemirror/view'
import {
  analyzeMarkdownStructureFromLines,
  countQuoteDepth,
  countTableColumns,
  leadingIndentDepth,
  normalizeCodeLanguage,
  parseFenceStart,
  isFenceEnd,
} from './markdown-live-preview-helpers.mjs'

const headingLineClassByLevel = new Map<number, string>([
  [1, 'cm-md-live-heading-line-1'],
  [2, 'cm-md-live-heading-line-2'],
  [3, 'cm-md-live-heading-line-3'],
  [4, 'cm-md-live-heading-line-4'],
  [5, 'cm-md-live-heading-line-5'],
  [6, 'cm-md-live-heading-line-6'],
])

export type MarkdownCodeBlockMeta = {
  kind: 'fence-start' | 'body' | 'fence-end'
  language?: string
  firstBody?: boolean
  lastBody?: boolean
}

export type MarkdownLineMeta = {
  codeBlock?: MarkdownCodeBlockMeta
  frontmatter?: {
    kind: 'start' | 'body' | 'end'
    format: 'yaml' | 'toml'
  }
  setextHeading?: {
    level: 1 | 2
  }
  setextUnderline?: boolean
  table?: {
    kind: 'header' | 'separator' | 'body'
    columns: number
  }
  horizontalRule?: boolean
  referenceDefinition?: {
    label: string
  }
}

function getActiveLineRange(view: EditorView) {
  const selection = view.state.selection.main
  const activeLineFrom = view.state.doc.lineAt(selection.from).from
  const activeLineTo = view.state.doc.lineAt(selection.to).to
  return { from: activeLineFrom, to: activeLineTo }
}

function overlapsActiveLine(from: number, to: number, activeFrom: number, activeTo: number) {
  return from < activeTo && to > activeFrom
}

function hideRange(decorations: Range<Decoration>[], from: number, to: number) {
  if (to <= from) return
  decorations.push(Decoration.replace({}).range(from, to))
}

function markRange(decorations: Range<Decoration>[], from: number, to: number, className: string) {
  if (to <= from) return
  decorations.push(Decoration.mark({ class: className }).range(from, to))
}

class PrefixWidget extends WidgetType {
  constructor(
    private readonly className: string,
    private readonly text: string,
  ) {
    super()
  }

  eq(other: PrefixWidget) {
    return other.className === this.className && other.text === this.text
  }

  toDOM() {
    const span = document.createElement('span')
    span.className = this.className
    span.textContent = this.text
    span.setAttribute('aria-hidden', 'true')
    return span
  }
}

class TableDividerWidget extends WidgetType {
  eq() {
    return true
  }

  toDOM() {
    const span = document.createElement('span')
    span.className = 'cm-md-live-table-divider'
    span.setAttribute('aria-hidden', 'true')
    return span
  }
}

function addPrefixWidget(
  decorations: Range<Decoration>[],
  position: number,
  className: string,
  text: string,
) {
  decorations.push(
    Decoration.widget({
      widget: new PrefixWidget(className, text),
      side: -1,
    }).range(position),
  )
}

function addTableDividerWidget(decorations: Range<Decoration>[], position: number) {
  decorations.push(
    Decoration.widget({
      widget: new TableDividerWidget(),
      side: -1,
    }).range(position),
  )
}

function decorateRegexMatches(
  decorations: Range<Decoration>[],
  lineFrom: number,
  lineText: string,
  pattern: RegExp,
  className: string,
) {
  for (const match of lineText.matchAll(pattern)) {
    const index = match.index || 0
    const value = match[0] || ''
    if (!value) continue
    markRange(decorations, lineFrom + index, lineFrom + index + value.length, className)
  }
}

function decorateCodeBlockTokens(
  decorations: Range<Decoration>[],
  lineFrom: number,
  lineText: string,
  language?: string,
) {
  const normalizedLanguage = normalizeCodeLanguage(language)

  const stringPattern = /"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`/g
  const numberPattern = /\b\d+(?:\.\d+)?\b/g
  const functionPattern = /\b[A-Za-z_]\w*(?=\()/g

  let commentPattern: RegExp | null = null
  let keywordPattern: RegExp | null = null

  switch (normalizedLanguage) {
    case 'javascript':
    case 'java':
    case 'go':
    case 'rust':
    case 'css':
    case 'json':
      commentPattern = /\/\/.*$/g
      keywordPattern = /\b(?:const|let|var|function|return|if|else|for|while|switch|case|break|continue|new|import|export|from|async|await|try|catch|throw|class|extends|public|private|protected|static|interface|type|enum|implements|package|fn|mut|struct|impl|match|use|pub|go|defer|select|map)\b/g
      break
    case 'python':
      commentPattern = /#.*$/g
      keywordPattern = /\b(?:def|class|return|if|elif|else|for|while|try|except|finally|import|from|as|with|async|await|lambda|pass|raise|yield|True|False|None|in|is|and|or|not)\b/g
      break
    case 'shell':
    case 'yaml':
    case 'toml':
    case 'ini':
      commentPattern = /#.*$/g
      keywordPattern = /\b(?:if|then|else|fi|for|do|done|case|esac|function|export|local|set|unset|env|services|image|command|volumes)\b/g
      break
    default:
      keywordPattern = /\b(?:const|let|function|return|if|else|for|while|class|def|import|from|async|await)\b/g
      break
  }

  if (commentPattern) {
    decorateRegexMatches(decorations, lineFrom, lineText, commentPattern, 'cm-md-live-code-comment')
  }
  decorateRegexMatches(decorations, lineFrom, lineText, stringPattern, 'cm-md-live-code-string')
  decorateRegexMatches(decorations, lineFrom, lineText, numberPattern, 'cm-md-live-code-number')
  if (keywordPattern) {
    decorateRegexMatches(decorations, lineFrom, lineText, keywordPattern, 'cm-md-live-code-keyword')
  }
  decorateRegexMatches(decorations, lineFrom, lineText, functionPattern, 'cm-md-live-code-function')
}

function analyzeMarkdownStructure(view: EditorView) {
  const lines: string[] = []
  for (let lineNumber = 1; lineNumber <= view.state.doc.lines; lineNumber += 1) {
    lines.push(view.state.doc.line(lineNumber).text)
  }
  return analyzeMarkdownStructureFromLines(lines) as Map<number, MarkdownLineMeta>
}

function decorateMarkdownLine(
  decorations: Range<Decoration>[],
  metadata: Map<number, MarkdownLineMeta>,
  lineNumber: number,
  lineFrom: number,
  lineTo: number,
  lineText: string,
) {
  const lineMeta = metadata.get(lineNumber)
  if (lineMeta?.codeBlock) {
    if (lineMeta.codeBlock.kind === 'fence-start') {
      decorations.push(
        Decoration.line({
          class: `cm-md-live-code-block-fence cm-md-live-code-block-fence--start${
            lineMeta.codeBlock.language ? ' cm-md-live-code-block-fence--named' : ''
          }`,
          attributes: lineMeta.codeBlock.language
            ? { 'data-code-language': lineMeta.codeBlock.language }
            : undefined,
        }).range(lineFrom),
      )
      hideRange(decorations, lineFrom, lineTo)
      return
    }

    if (lineMeta.codeBlock.kind === 'fence-end') {
      decorations.push(
        Decoration.line({ class: 'cm-md-live-code-block-fence cm-md-live-code-block-fence--end' }).range(lineFrom),
      )
      hideRange(decorations, lineFrom, lineTo)
      return
    }

    const codeBlockClasses = ['cm-md-live-code-block-line']
    if (lineMeta.codeBlock.firstBody) {
      codeBlockClasses.push('cm-md-live-code-block-line--first')
    }
    if (lineMeta.codeBlock.lastBody) {
      codeBlockClasses.push('cm-md-live-code-block-line--last')
    }
    decorations.push(Decoration.line({ class: codeBlockClasses.join(' ') }).range(lineFrom))
    decorateCodeBlockTokens(decorations, lineFrom, lineText, lineMeta.codeBlock.language)
    return
  }

  if (lineMeta?.horizontalRule) {
    decorations.push(Decoration.line({ class: 'cm-md-live-hr-line' }).range(lineFrom))
    hideRange(decorations, lineFrom, lineTo)
    return
  }

  if (lineMeta?.frontmatter) {
    if (lineMeta.frontmatter.kind === 'body') {
      decorations.push(
        Decoration.line({
          class: 'cm-md-live-frontmatter-body',
          attributes: {
            'data-frontmatter-format': lineMeta.frontmatter.format,
          },
        }).range(lineFrom),
      )
      return
    }

    decorations.push(
      Decoration.line({
        class: 'cm-md-live-frontmatter-fence',
        attributes: {
          'data-frontmatter-format': lineMeta.frontmatter.format,
        },
      }).range(lineFrom),
    )
    if (lineMeta.frontmatter.kind === 'start') {
      addPrefixWidget(
        decorations,
        lineFrom,
        'cm-md-live-prefix cm-md-live-frontmatter-prefix',
        lineMeta.frontmatter.format,
      )
    }
    hideRange(decorations, lineFrom, lineTo)
    return
  }

  if (lineMeta?.setextUnderline) {
    decorations.push(Decoration.line({ class: 'cm-md-live-setext-underline' }).range(lineFrom))
    hideRange(decorations, lineFrom, lineTo)
    return
  }

  if (lineMeta?.referenceDefinition) {
    decorations.push(Decoration.line({ class: 'cm-md-live-reference-line' }).range(lineFrom))
    addPrefixWidget(
      decorations,
      lineFrom,
      'cm-md-live-prefix cm-md-live-reference-prefix',
      `ref ${lineMeta.referenceDefinition.label}`,
    )
    hideRange(decorations, lineFrom, lineTo)
    return
  }

  if (lineMeta?.table) {
    const tableLineClasses = ['cm-md-live-table-line']
    if (lineMeta.table.kind === 'header') {
      tableLineClasses.push('cm-md-live-table-line--header')
    } else if (lineMeta.table.kind === 'body') {
      tableLineClasses.push('cm-md-live-table-line--body')
    } else {
      tableLineClasses.push('cm-md-live-table-line--separator')
    }
    decorations.push(
      Decoration.line({
        class: tableLineClasses.join(' '),
        attributes: {
          style: `--md-table-cols:${lineMeta.table.columns};`,
        },
      }).range(lineFrom),
    )

    if (lineMeta.table.kind === 'separator') {
      hideRange(decorations, lineFrom, lineTo)
      return
    }

    const pipeMatches = [...lineText.matchAll(/\|/g)]
    for (const match of pipeMatches) {
      const position = lineFrom + (match.index || 0)
      const isBoundary = (match.index || 0) === 0 || (match.index || 0) === lineText.length - 1
      let left = position
      let right = position + 1
      while (left > lineFrom && lineText[left - lineFrom - 1] === ' ') {
        left -= 1
      }
      while (right < lineTo && lineText[right - lineFrom] === ' ') {
        right += 1
      }
      hideRange(decorations, left, right)
      if (!isBoundary) {
        addTableDividerWidget(decorations, left)
      }
    }
  }

  const headingMatch = lineText.match(/^(#{1,6})(\s+)/)
  if (lineMeta?.setextHeading) {
    const className = headingLineClassByLevel.get(lineMeta.setextHeading.level)
    if (className) {
      decorations.push(Decoration.line({ class: className }).range(lineFrom))
    }
  }
  if (headingMatch) {
    const level = Math.min(headingMatch[1].length, 6)
    const className = headingLineClassByLevel.get(level)
    if (className) {
      decorations.push(Decoration.line({ class: className }).range(lineFrom))
    }
    hideRange(decorations, lineFrom, lineFrom + headingMatch[0].length)
  }

  const boldPattern = /\*\*([^*\n]+)\*\*/g
  for (const match of lineText.matchAll(boldPattern)) {
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 2)
    markRange(decorations, start + 2, start + 2 + match[1].length, 'cm-md-live-strong')
    hideRange(decorations, start + 2 + match[1].length, start + 4 + match[1].length)
  }

  const italicPattern = /(^|[^*])\*([^*\n]+)\*(?!\*)/g
  for (const match of lineText.matchAll(italicPattern)) {
    const prefixLength = match[1]?.length || 0
    const contentLength = match[2]?.length || 0
    const start = lineFrom + (match.index || 0) + prefixLength
    hideRange(decorations, start, start + 1)
    markRange(decorations, start + 1, start + 1 + contentLength, 'cm-md-live-emphasis')
    hideRange(decorations, start + 1 + contentLength, start + 2 + contentLength)
  }

  const codePattern = /`([^`\n]+)`/g
  for (const match of lineText.matchAll(codePattern)) {
    const contentLength = match[1]?.length || 0
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 1)
    markRange(decorations, start + 1, start + 1 + contentLength, 'cm-md-live-code')
    hideRange(decorations, start + 1 + contentLength, start + 2 + contentLength)
  }

  const strikePattern = /~~([^~\n]+)~~/g
  for (const match of lineText.matchAll(strikePattern)) {
    const contentLength = match[1]?.length || 0
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 2)
    markRange(decorations, start + 2, start + 2 + contentLength, 'cm-md-live-strike')
    hideRange(decorations, start + 2 + contentLength, start + 4 + contentLength)
  }

  const highlightPattern = /==([^=\n]+)==/g
  for (const match of lineText.matchAll(highlightPattern)) {
    const contentLength = match[1]?.length || 0
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 2)
    markRange(decorations, start + 2, start + 2 + contentLength, 'cm-md-live-highlight')
    hideRange(decorations, start + 2 + contentLength, start + 4 + contentLength)
  }

  const imagePattern = /!\[([^\]\n]*)\]\(([^)\n]+)\)/g
  for (const match of lineText.matchAll(imagePattern)) {
    const alt = match[1] || 'image'
    const url = match[2] || ''
    const start = lineFrom + (match.index || 0)
    addPrefixWidget(decorations, start, 'cm-md-live-prefix cm-md-live-image-prefix', '🖼')
    hideRange(decorations, start, start + 2)
    markRange(decorations, start + 2, start + 2 + alt.length, 'cm-md-live-image-alt')
    hideRange(
      decorations,
      start + 2 + alt.length,
      start + 5 + alt.length + url.length,
    )
  }

  const wikilinkPattern = /(!)?\[\[([^\]\n|]+)(?:\|([^\]\n]+))?\]\]/g
  for (const match of lineText.matchAll(wikilinkPattern)) {
    const start = lineFrom + (match.index || 0)
    const fullText = match[0] || ''
    const target = (match[2] || '').trim()
    const alias = (match[3] || '').trim()
    const displayLabel = alias || target
    hideRange(decorations, start, start + fullText.length)
    addPrefixWidget(
      decorations,
      start,
      match[1]
        ? 'cm-md-live-prefix cm-md-live-embed-widget'
        : 'cm-md-live-prefix cm-md-live-wikilink-widget',
      match[1] ? `embed ${displayLabel}` : displayLabel,
    )
  }

  const referenceLinkPattern = /\[([^\]\n]+)\]\[([^\]\n]*)\]/g
  for (const match of lineText.matchAll(referenceLinkPattern)) {
    const label = match[1] || ''
    const ref = match[2] || ''
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 1)
    markRange(decorations, start + 1, start + 1 + label.length, 'cm-md-live-link')
    hideRange(
      decorations,
      start + 1 + label.length,
      start + 4 + label.length + ref.length,
    )
  }

  const linkPattern = /\[([^\]\n]+)\]\(([^)\n]+)\)/g
  for (const match of lineText.matchAll(linkPattern)) {
    if ((match.index || 0) > 0 && lineText[(match.index || 0) - 1] === '!') continue
    const label = match[1] || ''
    const url = match[2] || ''
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 1)
    markRange(decorations, start + 1, start + 1 + label.length, 'cm-md-live-link')
    hideRange(
      decorations,
      start + 1 + label.length,
      start + 4 + label.length + url.length,
    )
  }

  const autolinkPattern = /<(https?:\/\/[^>\s]+)>/g
  for (const match of lineText.matchAll(autolinkPattern)) {
    const url = match[1] || ''
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 1)
    markRange(decorations, start + 1, start + 1 + url.length, 'cm-md-live-link')
    hideRange(decorations, start + 1 + url.length, start + 2 + url.length)
  }

  const displayMathPattern = /\$\$([^$\n]+)\$\$/g
  for (const match of lineText.matchAll(displayMathPattern)) {
    const content = match[1] || ''
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + 2)
    markRange(decorations, start + 2, start + 2 + content.length, 'cm-md-live-math cm-md-live-math--display')
    hideRange(decorations, start + 2 + content.length, start + 4 + content.length)
  }

  const inlineMathPattern = /(^|[^$])\$([^$\n]+)\$(?!\$)/g
  for (const match of lineText.matchAll(inlineMathPattern)) {
    const prefixLength = match[1]?.length || 0
    const contentLength = match[2]?.length || 0
    const start = lineFrom + (match.index || 0) + prefixLength
    hideRange(decorations, start, start + 1)
    markRange(decorations, start + 1, start + 1 + contentLength, 'cm-md-live-math')
    hideRange(decorations, start + 1 + contentLength, start + 2 + contentLength)
  }

  const htmlCommentPattern = /<!--[\s\S]*?-->/g
  for (const match of lineText.matchAll(htmlCommentPattern)) {
    const start = lineFrom + (match.index || 0)
    hideRange(decorations, start, start + (match[0]?.length || 0))
  }

  const quoteMatch = lineText.match(/^(>\s?)/)
  const calloutMatch = lineText.match(/^((?:>\s*)+)\[!([A-Za-z0-9_-]+)\](?:\s*(.*))?$/)
  if (calloutMatch) {
    hideRange(decorations, lineFrom, lineFrom + calloutMatch[0].length)
    decorations.push(
      Decoration.line({
        class: 'cm-md-live-callout-line',
        attributes: {
          'data-callout-type': calloutMatch[2].toLowerCase(),
          style: `--md-quote-depth:${countQuoteDepth(calloutMatch[1])};`,
        },
      }).range(lineFrom),
    )
    addPrefixWidget(
      decorations,
      lineFrom,
      'cm-md-live-prefix cm-md-live-callout-prefix',
      calloutMatch[3]?.trim() || calloutMatch[2].toLowerCase(),
    )
    return
  }

  if (quoteMatch) {
    hideRange(decorations, lineFrom, lineFrom + quoteMatch[0].length)
    decorations.push(
      Decoration.line({
        class: 'cm-md-live-quote-line',
        attributes: {
          style: `--md-quote-depth:${countQuoteDepth(quoteMatch[0])};`,
        },
      }).range(lineFrom),
    )
    addPrefixWidget(decorations, lineFrom, 'cm-md-live-prefix cm-md-live-quote-prefix', '▎')
  }

  const taskListMatch = lineText.match(/^(\s*)([-*+]\s+\[([ xX])\]\s+)/)
  if (taskListMatch) {
    const start = lineFrom + (taskListMatch[1]?.length || 0)
    hideRange(decorations, start, start + (taskListMatch[2]?.length || 0))
    decorations.push(
      Decoration.line({
        class: `cm-md-live-task-line${
          taskListMatch[3]?.toLowerCase() === 'x' ? ' cm-md-live-task-line--checked' : ''
        }`,
        attributes: {
          style: `--md-list-depth:${leadingIndentDepth(lineText)};`,
        },
      }).range(lineFrom),
    )
    addPrefixWidget(
      decorations,
      start,
      `cm-md-live-prefix ${
        taskListMatch[3]?.toLowerCase() === 'x'
          ? 'cm-md-live-task-prefix cm-md-live-task-prefix--checked'
          : 'cm-md-live-task-prefix'
      }`,
      taskListMatch[3]?.toLowerCase() === 'x' ? '☑' : '☐',
    )
    return
  }

  const orderedListMatch = lineText.match(/^(\s*)(\d+[.)]\s+)/)
  if (orderedListMatch) {
    const start = lineFrom + (orderedListMatch[1]?.length || 0)
    hideRange(decorations, start, start + (orderedListMatch[2]?.length || 0))
    decorations.push(
      Decoration.line({
        class: 'cm-md-live-list-line',
        attributes: {
          style: `--md-list-depth:${leadingIndentDepth(lineText)};`,
        },
      }).range(lineFrom),
    )
    addPrefixWidget(
      decorations,
      start,
      'cm-md-live-prefix cm-md-live-order-prefix',
      orderedListMatch[2].trim(),
    )
    return
  }

  const listMatch = lineText.match(/^(\s*)([-*+]\s+)/)
  if (listMatch) {
    const start = lineFrom + (listMatch[1]?.length || 0)
    hideRange(decorations, start, start + (listMatch[2]?.length || 0))
    decorations.push(
      Decoration.line({
        class: 'cm-md-live-list-line',
        attributes: {
          style: `--md-list-depth:${leadingIndentDepth(lineText)};`,
        },
      }).range(lineFrom),
    )
    addPrefixWidget(decorations, start, 'cm-md-live-prefix cm-md-live-bullet-prefix', '•')
  }
}

function buildDecorations(view: EditorView): DecorationSet {
  const decorations: Range<Decoration>[] = []
  const activeLine = getActiveLineRange(view)
  const metadata = analyzeMarkdownStructure(view)

  for (const { from, to } of view.visibleRanges) {
    let line = view.state.doc.lineAt(from)
    while (line.from <= to) {
      if (!overlapsActiveLine(line.from, line.to, activeLine.from, activeLine.to)) {
        decorateMarkdownLine(
          decorations,
          metadata,
          line.number,
          line.from,
          line.to,
          line.text,
        )
      }
      if (line.to >= to) break
      line = view.state.doc.line(line.number + 1)
    }
  }

  return Decoration.set(decorations, true)
}

class MarkdownLivePreviewPlugin {
  decorations: DecorationSet

  constructor(view: EditorView) {
    this.decorations = buildDecorations(view)
  }

  update(update: ViewUpdate) {
    this.decorations = buildDecorations(update.view)
  }
}

export function markdownLivePreviewExtension(): Extension {
  return ViewPlugin.fromClass(MarkdownLivePreviewPlugin, {
    decorations: (value) => value.decorations,
  })
}
