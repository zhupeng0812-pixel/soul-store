import { Marked } from 'marked'
import hljs from 'highlight.js'

const marked = new Marked()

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

export function renderMarkdownPreview(content: string) {
  try {
    const html = marked.parse(content || '') as string
    return html.replace(
      /<pre><code([^>]*)>([\s\S]*?)<\/code><\/pre>/g,
      (_match, attrs, code) => highlightMarkdownCodeBlock(attrs, code),
    )
  } catch {
    return String(content || '')
  }
}
