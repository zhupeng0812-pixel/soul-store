import MarkdownIt from 'markdown-it'
import hljs from 'highlight.js'

export interface MarkdownPreviewRenderResult {
  html: string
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
    return originalFenceRenderer
      ? originalFenceRenderer(tokens, idx, options, env, self)
      : self.renderToken(tokens, idx, options)
  }
}

const markdown = new MarkdownIt({
  html: true,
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

markdown.use(pluginSourceMap)

export function renderMarkdownPreview(content: string): MarkdownPreviewRenderResult {
  const source = String(content || '')

  try {
    return {
      html: markdown.render(source),
    }
  } catch {
    return {
      html: source,
    }
  }
}

export function renderMarkdownPreviewWithBlocks(content: string): MarkdownPreviewRenderResult {
  return renderMarkdownPreview(content)
}
