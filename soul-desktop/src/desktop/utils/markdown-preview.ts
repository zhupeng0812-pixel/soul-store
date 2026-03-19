import { Marked, type Token, type TokensList } from 'marked'
import hljs from 'highlight.js'

const marked = new Marked()

export interface MarkdownPreviewBlock {
  id: string
  startLine: number
  endLine: number
}

export interface MarkdownPreviewRenderResult {
  html: string
  blocks: MarkdownPreviewBlock[]
}

function replaceAllCompat(value: string, search: string, replacement: string) {
  return value.split(search).join(replacement)
}

function decodeHtmlEntities(value: string) {
  if (typeof document === 'undefined') {
    return replaceAllCompat(
      replaceAllCompat(
        replaceAllCompat(
          replaceAllCompat(replaceAllCompat(value, '&lt;', '<'), '&gt;', '>'),
          '&amp;',
          '&',
        ),
        '&quot;',
        '"',
      ),
      '&#39;',
      "'",
    )
  }
  const textarea = document.createElement('textarea')
  textarea.innerHTML = value
  return textarea.value
}

function highlightMarkdownCodeBlock(attrs: string, encodedCode: string) {
  const languageMatch =
    attrs.match(/language-([a-z0-9_+-]+)/i)
    || attrs.match(/class="[^"]*language-([a-z0-9_+-]+)/i)
  const detectedLanguage = languageMatch?.[1]?.toLowerCase() || ''
  const rawCode = decodeHtmlEntities(encodedCode)
  const highlighted = detectedLanguage && hljs.getLanguage(detectedLanguage)
    ? hljs.highlight(rawCode, { language: detectedLanguage }).value
    : hljs.highlightAuto(rawCode).value
  const codeClass = detectedLanguage ? `hljs language-${detectedLanguage}` : 'hljs'
  return `<pre class="desktop-markdown-code-block"><code class="${codeClass}">${highlighted}</code></pre>`
}

function applyCodeBlockHighlighting(html: string) {
  return html.replace(
    /<pre><code([^>]*)>([\s\S]*?)<\/code><\/pre>/g,
    (_match, attrs, code) => highlightMarkdownCodeBlock(attrs, code),
  )
}

function countTokenLines(raw: string) {
  if (!raw) return 1
  return raw.split(/\r\n|\r|\n/).length
}

function createSingleTokenList(token: Token, links: TokensList['links']): TokensList {
  const tokenList = [token] as TokensList
  tokenList.links = links
  return tokenList
}

export function renderMarkdownPreviewWithBlocks(content: string): MarkdownPreviewRenderResult {
  const source = String(content || '')

  try {
    const tokens = marked.lexer(source)
    const blocks: MarkdownPreviewBlock[] = []
    const htmlParts: string[] = []
    let currentLine = 1

    for (const token of tokens) {
      const raw = typeof token.raw === 'string' ? token.raw : ''
      const startLine = currentLine
      const endLine = startLine + Math.max(countTokenLines(raw) - 1, 0)
      currentLine = endLine + 1

      const rendered = marked.parser(createSingleTokenList(token, tokens.links)) as string
      if (!rendered.trim()) {
        continue
      }

      const blockId = `md-block-${blocks.length}`
      blocks.push({ id: blockId, startLine, endLine })
      htmlParts.push(
        `<div class="desktop-markdown-block" data-block-id="${blockId}" data-source-line-start="${startLine}" data-source-line-end="${endLine}">${rendered}</div>`,
      )
    }

    return {
      html: applyCodeBlockHighlighting(htmlParts.join('')),
      blocks,
    }
  } catch {
    return {
      html: String(content || ''),
      blocks: [],
    }
  }
}

export function renderMarkdownPreview(content: string) {
  return renderMarkdownPreviewWithBlocks(content).html
}
