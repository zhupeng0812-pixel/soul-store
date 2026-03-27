import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'
import katex from 'katex'

export interface MarkdownPreviewRenderResult {
  html: string
}

export interface MarkdownPreviewRenderOptions {
  enableCodeCopyButtons?: boolean
  allowHtml?: boolean
}

function escapeHtml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function normalizeHighlightLang(language: string | undefined) {
  switch (language?.trim().toLowerCase()) {
    case 'shell':
      return 'sh'
    case 'py3':
      return 'python'
    case 'tsx':
    case 'typescriptreact':
      return 'jsx'
    case 'json5':
    case 'jsonc':
      return 'json'
    case 'c#':
    case 'csharp':
      return 'cs'
    default:
      return language?.trim()
  }
}

function looksLikeMathExpression(content: string) {
  const trimmed = String(content || '').trim()
  if (!trimmed || trimmed !== content) return false
  return /\\[A-Za-z]+|[_^=+\-*/(){}\[\]]|[<>≈∼∆]/.test(trimmed)
}

function renderMathFormula(content: string, displayMode: boolean) {
  const source = String(content || '').trim()
  if (!source) {
    return displayMode ? '<div class="desktop-markdown-math-fallback">$$ $$</div>' : '<span class="desktop-markdown-math-fallback">$ $</span>'
  }
  try {
    return katex.renderToString(source, {
      displayMode,
      output: 'htmlAndMathml',
      throwOnError: true,
      strict: 'ignore',
    })
  } catch {
    const escaped = escapeHtml(source)
    return displayMode
      ? `<div class="desktop-markdown-math-fallback">$$${escaped}$$</div>`
      : `<span class="desktop-markdown-math-fallback">$${escaped}$</span>`
  }
}

function pluginMath(md: MarkdownIt) {
  md.block.ruler.before('fence', 'math_block', (state: any, startLine: number, endLine: number, silent: boolean) => {
    const start = state.bMarks[startLine] + state.tShift[startLine]
    const max = state.eMarks[startLine]
    if (state.src.slice(start, start + 2) !== '$$') return false

    const firstLine = state.src.slice(start, max)
    const trimmedFirstLine = firstLine.trim()
    let content = ''
    let nextLine = startLine

    if (trimmedFirstLine.length > 4 && trimmedFirstLine.endsWith('$$')) {
      content = trimmedFirstLine.slice(2, -2).trim()
      nextLine = startLine + 1
    } else {
      const segments = [firstLine.slice(2)]
      let found = false
      nextLine = startLine + 1
      while (nextLine < endLine) {
        const lineStart = state.bMarks[nextLine] + state.tShift[nextLine]
        const lineMax = state.eMarks[nextLine]
        const line = state.src.slice(lineStart, lineMax)
        const trimmedLine = line.trim()
        if (trimmedLine.endsWith('$$')) {
          segments.push(trimmedLine.slice(0, -2))
          found = true
          nextLine += 1
          break
        }
        segments.push(line)
        nextLine += 1
      }
      if (!found) return false
      content = segments.join('\n').trim()
    }

    if (!looksLikeMathExpression(content)) return false
    if (silent) return true

    state.line = nextLine
    const token = state.push('math_block', 'math', 0)
    token.block = true
    token.content = content
    token.map = [startLine, nextLine]
    return true
  })

  md.inline.ruler.before('escape', 'math_inline', (state: any, silent: boolean) => {
    const start = state.pos
    if (state.src.charCodeAt(start) !== 0x24) return false
    if (state.src.charCodeAt(start + 1) === 0x24) return false
    if (start > 0 && state.src.charCodeAt(start - 1) === 0x5c) return false

    let end = start + 1
    while ((end = state.src.indexOf('$', end)) !== -1) {
      if (state.src.charCodeAt(end - 1) !== 0x5c) break
      end += 1
    }
    if (end === -1) return false

    const content = state.src.slice(start + 1, end)
    if (!content || content.includes('\n') || !looksLikeMathExpression(content)) return false
    if (silent) return true

    const token = state.push('math_inline', 'math', 0)
    token.content = content
    state.pos = end + 1
    return true
  })

  md.renderer.rules.math_inline = (tokens: any[], idx: number) => renderMathFormula(tokens[idx].content, false)
  md.renderer.rules.math_block = (tokens: any[], idx: number) => `${renderMathFormula(tokens[idx].content, true)}\n`
}

const pluginSourceMap = (md: MarkdownIt) => {
  md.core.ruler.push('source_map_data_attribute', (state: any) => {
    for (const token of state.tokens) {
      if (token.map && token.type !== 'inline') {
        token.attrSet('data-line', String(token.map[0]))
        token.attrJoin('class', 'code-line')
        token.attrJoin('dir', 'auto')
      }
    }
  })

  const originalHtmlBlockRenderer = md.renderer.rules.html_block
  md.renderer.rules.html_block = (tokens: any[], idx: number, options: any, env: any, self: any) => (
    `<div ${self.renderAttrs(tokens[idx])}></div>\n`
    + (originalHtmlBlockRenderer
      ? originalHtmlBlockRenderer(tokens, idx, options, env, self)
      : tokens[idx].content)
  )

  const originalFenceRenderer = md.renderer.rules.fence
  md.renderer.rules.fence = (tokens: any[], idx: number, options: any, env: any, self: any) => {
    const token = tokens[idx]
    if (token.map?.length) {
      token.attrJoin('class', 'hljs')
    }
    const rendered = originalFenceRenderer
      ? originalFenceRenderer(tokens, idx, options, env, self)
      : self.renderToken(tokens, idx, options)
    if (!env?.enableCodeCopyButtons) {
      return rendered
    }
    return rendered.replace(
      /<pre><code([^>]*)>([\s\S]*?)<\/code><\/pre>\s*$/,
      '<pre class="code-block-wrapper"><button type="button" class="code-copy-btn" data-copy-code="true">复制</button><code$1>$2</code></pre>\n',
    )
  }
}

function createMarkdownRenderer(allowHtml: boolean) {
  const renderer = new MarkdownIt({
    html: allowHtml,
    linkify: true,
    typographer: false,
    highlight: (code: string, language?: string): string => {
      const normalizedLanguage = normalizeHighlightLang(language)
      if (normalizedLanguage && hljs.getLanguage(normalizedLanguage)) {
        try {
          return hljs.highlight(code, {
            language: normalizedLanguage,
            ignoreIllegals: true,
          }).value
        } catch {
          // Fallback to escaped text below.
        }
      }
      return escapeHtml(code)
    },
  })

  renderer.use(pluginMath)
  renderer.use(pluginSourceMap)
  return renderer
}

const safeMarkdown = createMarkdownRenderer(false)
const trustedMarkdown = createMarkdownRenderer(true)

export function renderMarkdownPreview(content: string, options: MarkdownPreviewRenderOptions = {}): MarkdownPreviewRenderResult {
  const source = String(content || '')
  const renderer = options.allowHtml === true ? trustedMarkdown : safeMarkdown

  try {
    return {
      html: renderer.render(source, {
        enableCodeCopyButtons: options.enableCodeCopyButtons === true,
      }),
    }
  } catch {
    return {
      html: escapeHtml(source),
    }
  }
}

export function renderMarkdownPreviewWithBlocks(content: string, options: MarkdownPreviewRenderOptions = {}): MarkdownPreviewRenderResult {
  return renderMarkdownPreview(content, options)
}
