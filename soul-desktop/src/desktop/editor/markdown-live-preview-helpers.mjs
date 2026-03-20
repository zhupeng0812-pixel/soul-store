export function leadingIndentDepth(lineText) {
  const leadingWhitespace = lineText.match(/^\s*/)?.[0] || ''
  let width = 0
  for (const char of leadingWhitespace) {
    width += char === '\t' ? 2 : 1
  }
  return Math.floor(width / 2)
}

export function countQuoteDepth(prefix) {
  return (prefix.match(/>/g) || []).length
}

export function countTableColumns(lineText) {
  const normalized = lineText.trim().replace(/^\|/, '').replace(/\|$/, '')
  if (!normalized) return 0
  return normalized.split('|').length
}

export function normalizeCodeLanguage(language) {
  const value = (language || '').trim().toLowerCase()
  if (!value) return ''
  if (['ts', 'tsx', 'typescript', 'js', 'jsx', 'javascript'].includes(value)) return 'javascript'
  if (['py', 'python'].includes(value)) return 'python'
  if (['sh', 'bash', 'shell', 'zsh'].includes(value)) return 'shell'
  if (['yml', 'yaml'].includes(value)) return 'yaml'
  return value
}

export function parseFenceStart(lineText) {
  const match = lineText.match(/^\s*(`{3,}|~{3,})(.*)$/)
  if (!match) return null
  return {
    marker: match[1][0],
    length: match[1].length,
    language: match[2].trim(),
  }
}

export function escapeRegex(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

export function isFenceEnd(lineText, marker, length) {
  const pattern = new RegExp(`^\\s*${escapeRegex(marker)}{${length},}\\s*$`)
  return pattern.test(lineText)
}

function getLineMeta(metadata, lineNumber) {
  const current = metadata.get(lineNumber)
  if (current) return current
  const next = {}
  metadata.set(lineNumber, next)
  return next
}

export function analyzeMarkdownStructureFromLines(lines) {
  const metadata = new Map()
  let activeFence = null
  let activeFrontmatter = null

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    const line = { text: lines[lineNumber - 1] || '' }
    if (activeFence) {
      if (isFenceEnd(line.text, activeFence.marker, activeFence.length)) {
        getLineMeta(metadata, lineNumber).codeBlock = { kind: 'fence-end', language: activeFence.language }
        activeFence = null
      } else {
        getLineMeta(metadata, lineNumber).codeBlock = { kind: 'body', language: activeFence.language }
      }
      continue
    }

    if (!activeFrontmatter && lineNumber === 1) {
      const frontmatterMatch = line.text.match(/^(---|\+\+\+)\s*$/)
      if (frontmatterMatch) {
        activeFrontmatter = {
          marker: frontmatterMatch[1],
          format: frontmatterMatch[1] === '+++' ? 'toml' : 'yaml',
        }
        getLineMeta(metadata, lineNumber).frontmatter = {
          kind: 'start',
          format: activeFrontmatter.format,
        }
        continue
      }
    }

    if (activeFrontmatter) {
      if (line.text.trim() === activeFrontmatter.marker) {
        getLineMeta(metadata, lineNumber).frontmatter = {
          kind: 'end',
          format: activeFrontmatter.format,
        }
        activeFrontmatter = null
      } else {
        getLineMeta(metadata, lineNumber).frontmatter = {
          kind: 'body',
          format: activeFrontmatter.format,
        }
      }
      continue
    }

    const fenceStart = parseFenceStart(line.text)
    if (fenceStart) {
      getLineMeta(metadata, lineNumber).codeBlock = {
        kind: 'fence-start',
        language: fenceStart.language,
      }
      activeFence = {
        marker: fenceStart.marker,
        length: fenceStart.length,
        language: fenceStart.language,
      }
    }
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    const codeMeta = metadata.get(lineNumber)?.codeBlock
    if (codeMeta?.kind !== 'body') continue
    const previousKind = metadata.get(lineNumber - 1)?.codeBlock?.kind
    const nextKind = metadata.get(lineNumber + 1)?.codeBlock?.kind
    codeMeta.firstBody = previousKind !== 'body'
    codeMeta.lastBody = nextKind !== 'body'
  }

  for (let lineNumber = 1; lineNumber < lines.length; lineNumber += 1) {
    if (
      metadata.get(lineNumber)?.codeBlock ||
      metadata.get(lineNumber + 1)?.codeBlock ||
      metadata.get(lineNumber)?.frontmatter ||
      metadata.get(lineNumber + 1)?.frontmatter
    ) continue
    const lineText = lines[lineNumber - 1] || ''
    const underlineText = lines[lineNumber] || ''
    if (!lineText.trim()) continue
    const setextMatch = underlineText.match(/^\s{0,3}(=+|-+)\s*$/)
    if (!setextMatch) continue
    getLineMeta(metadata, lineNumber).setextHeading = {
      level: setextMatch[1][0] === '=' ? 1 : 2,
    }
    getLineMeta(metadata, lineNumber + 1).setextUnderline = true
    lineNumber += 1
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    if (
      metadata.get(lineNumber)?.codeBlock ||
      metadata.get(lineNumber)?.frontmatter ||
      metadata.get(lineNumber)?.setextUnderline
    ) continue
    const lineText = lines[lineNumber - 1] || ''
    if (/^\s{0,3}((\*\s*){3,}|(-\s*){3,}|(_\s*){3,})\s*$/.test(lineText)) {
      getLineMeta(metadata, lineNumber).horizontalRule = true
      continue
    }
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    if (metadata.get(lineNumber)?.codeBlock || metadata.get(lineNumber)?.frontmatter) continue
    const lineText = lines[lineNumber - 1] || ''
    if (!/\|/.test(lineText)) continue
    if (lineNumber >= lines.length) continue
    if (metadata.get(lineNumber + 1)?.codeBlock) continue
    const nextText = lines[lineNumber] || ''
    if (!/^\s*\|?(?:\s*:?-{3,}:?\s*\|)+(?:\s*:?-{3,}:?\s*)\|?\s*$/.test(nextText)) continue

    const columns = Math.max(countTableColumns(lineText), 1)
    getLineMeta(metadata, lineNumber).table = { kind: 'header', columns }
    getLineMeta(metadata, lineNumber + 1).table = { kind: 'separator', columns }

    let rowNumber = lineNumber + 2
    while (rowNumber <= lines.length && !metadata.get(rowNumber)?.codeBlock) {
      const rowText = lines[rowNumber - 1] || ''
      if (!/\|/.test(rowText)) break
      getLineMeta(metadata, rowNumber).table = { kind: 'body', columns }
      rowNumber += 1
    }

    lineNumber = rowNumber - 1
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    if (metadata.get(lineNumber)?.codeBlock || metadata.get(lineNumber)?.frontmatter) continue
    const lineText = lines[lineNumber - 1] || ''
    const referenceDefinitionMatch = lineText.match(/^\s*\[([^\]\n]+)\]:\s+\S.*$/)
    if (!referenceDefinitionMatch) continue
    getLineMeta(metadata, lineNumber).referenceDefinition = {
      label: referenceDefinitionMatch[1].trim(),
    }
  }

  return metadata
}
