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

export function splitMarkdownTableCells(lineText) {
  const normalized = String(lineText || '').trim().replace(/^\|/, '').replace(/\|$/, '')
  if (!normalized) return []
  return normalized.split('|').map((cell) => cell.trim())
}

export function parseMarkdownTableAlignments(lineText) {
  return splitMarkdownTableCells(lineText).map((cell) => {
    const value = String(cell || '').trim()
    const startsWithColon = value.startsWith(':')
    const endsWithColon = value.endsWith(':')
    if (startsWithColon && endsWithColon) return 'center'
    if (endsWithColon) return 'right'
    return 'left'
  })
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

export function normalizeReferenceLabel(label) {
  return String(label || '').trim().replace(/\s+/g, ' ').toLowerCase()
}

export function collectReferenceDefinitions(lines) {
  const definitions = new Map()
  for (const rawLine of lines) {
    const lineText = String(rawLine || '')
    const match = lineText.match(/^\s*\[([^\]\n]+)\]:\s+(\S.*)$/)
    if (!match) continue
    const normalizedLabel = normalizeReferenceLabel(match[1])
    if (!normalizedLabel) continue
    definitions.set(normalizedLabel, match[2].trim())
  }
  return definitions
}

export function resolveMarkdownLinkAtOffset(lineText, offset, referenceDefinitions = new Map()) {
  const value = String(lineText || '')
  const safeOffset = Math.max(0, Number(offset || 0))

  const inlineLinkPattern = /\[([^\]\n]+)\]\(([^)\n]+)\)/g
  for (const match of value.matchAll(inlineLinkPattern)) {
    const matchIndex = match.index || 0
    if (matchIndex > 0 && value[matchIndex - 1] === '!') continue
    const label = match[1] || ''
    const target = (match[2] || '').trim()
    const labelStart = matchIndex + 1
    const labelEnd = labelStart + label.length
    if (safeOffset >= labelStart && safeOffset <= labelEnd) {
      return { kind: 'inline', target, label }
    }
  }

  const referenceLinkPattern = /\[([^\]\n]+)\]\[([^\]\n]*)\]/g
  for (const match of value.matchAll(referenceLinkPattern)) {
    const matchIndex = match.index || 0
    const label = match[1] || ''
    const ref = normalizeReferenceLabel(match[2] || label)
    const target = referenceDefinitions.get(ref)
    if (!target) continue
    const labelStart = matchIndex + 1
    const labelEnd = labelStart + label.length
    if (safeOffset >= labelStart && safeOffset <= labelEnd) {
      return { kind: 'reference', target, label }
    }
  }

  const autolinkPattern = /<(https?:\/\/[^>\s]+)>/g
  for (const match of value.matchAll(autolinkPattern)) {
    const matchIndex = match.index || 0
    const target = match[1] || ''
    const urlStart = matchIndex + 1
    const urlEnd = urlStart + target.length
    if (safeOffset >= urlStart && safeOffset <= urlEnd) {
      return { kind: 'autolink', target, label: target }
    }
  }

  const wikilinkPattern = /(!)?\[\[([^\]\n|]+)(?:\|([^\]\n]+))?\]\]/g
  for (const match of value.matchAll(wikilinkPattern)) {
    const matchIndex = match.index || 0
    const target = (match[2] || '').trim()
    const label = (match[3] || match[2] || '').trim()
    const fullLength = (match[0] || '').length
    if (safeOffset >= matchIndex && safeOffset <= matchIndex + fullLength) {
      return { kind: match[1] ? 'embed' : 'wikilink', target, label }
    }
  }

  return null
}

export function parseCalloutLine(lineText) {
  const value = String(lineText || '')
  const match = value.match(/^(\s{0,3}(?:>\s*)+)\[!([A-Za-z0-9_-]+)\](?:\s*(.*))?$/)
  if (!match) return null
  const title = String(match[3] || '').trim()
  return {
    prefix: match[1],
    depth: countQuoteDepth(match[1]),
    type: String(match[2] || '').trim().toLowerCase(),
    title: title || String(match[2] || '').trim().toLowerCase(),
  }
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
  const isListLikeLine = (lineText) => /^\s*(?:[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+)/.test(lineText)
  const isCalloutLine = (lineText) => Boolean(parseCalloutLine(lineText))
  const isQuoteLikeLine = (lineText) => /^\s{0,3}(?:>\s*)+/.test(lineText)
  const isAtxHeadingLine = (lineText) => /^\s{0,3}#{1,6}\s+/.test(lineText)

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
    const alignments = parseMarkdownTableAlignments(nextText)
    getLineMeta(metadata, lineNumber).table = { kind: 'header', columns, alignments }
    getLineMeta(metadata, lineNumber + 1).table = { kind: 'separator', columns, alignments }

    let rowNumber = lineNumber + 2
    let bodyIndex = 0
    while (rowNumber <= lines.length && !metadata.get(rowNumber)?.codeBlock) {
      const rowText = lines[rowNumber - 1] || ''
      if (!/\|/.test(rowText)) break
      getLineMeta(metadata, rowNumber).table = { kind: 'body', columns, bodyIndex, alignments }
      bodyIndex += 1
      rowNumber += 1
    }

    if (bodyIndex > 0) {
      const lastBodyLine = rowNumber - 1
      if (metadata.get(lastBodyLine)?.table?.kind === 'body') {
        metadata.get(lastBodyLine).table.lastBody = true
      }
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

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    const lineText = lines[lineNumber - 1] || ''
    if (!lineText.trim()) continue
    if (
      metadata.get(lineNumber)?.codeBlock ||
      metadata.get(lineNumber)?.frontmatter ||
      metadata.get(lineNumber)?.setextUnderline ||
      metadata.get(lineNumber)?.table ||
      metadata.get(lineNumber)?.horizontalRule ||
      metadata.get(lineNumber)?.referenceDefinition ||
      metadata.get(lineNumber)?.setextHeading ||
      isAtxHeadingLine(lineText) ||
      isListLikeLine(lineText) ||
      isQuoteLikeLine(lineText)
    ) continue

    const start = lineNumber
    let end = lineNumber
    while (end + 1 <= lines.length) {
      const nextText = lines[end] || ''
      if (!nextText.trim()) break
      if (
        metadata.get(end + 1)?.codeBlock ||
        metadata.get(end + 1)?.frontmatter ||
        metadata.get(end + 1)?.setextUnderline ||
        metadata.get(end + 1)?.table ||
        metadata.get(end + 1)?.horizontalRule ||
        metadata.get(end + 1)?.referenceDefinition ||
        metadata.get(end + 1)?.setextHeading ||
        isAtxHeadingLine(nextText) ||
        isListLikeLine(nextText) ||
        isQuoteLikeLine(nextText)
      ) break
      end += 1
    }

    for (let current = start; current <= end; current += 1) {
      getLineMeta(metadata, current).paragraph = {
        first: current === start,
        last: current === end,
      }
    }
    lineNumber = end
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    const lineText = lines[lineNumber - 1] || ''
    if (!lineText.trim() || !isListLikeLine(lineText)) continue
    const start = lineNumber
    let end = lineNumber
    while (end + 1 <= lines.length && isListLikeLine(lines[end] || '')) {
      end += 1
    }
    for (let current = start; current <= end; current += 1) {
      getLineMeta(metadata, current).listBlock = {
        first: current === start,
        last: current === end,
      }
    }
    lineNumber = end
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    const lineText = lines[lineNumber - 1] || ''
    const callout = parseCalloutLine(lineText)
    if (!lineText.trim() || !callout) continue
    const start = lineNumber
    let end = lineNumber
    while (end + 1 <= lines.length) {
      const nextText = lines[end] || ''
      if (!nextText.trim() || !isQuoteLikeLine(nextText) || isCalloutLine(nextText)) break
      end += 1
    }
    for (let current = start; current <= end; current += 1) {
      getLineMeta(metadata, current).calloutBlock = {
        first: current === start,
        last: current === end,
        header: current === start,
        type: callout.type,
        title: callout.title,
        depth: callout.depth,
      }
    }
    lineNumber = end
  }

  for (let lineNumber = 1; lineNumber <= lines.length; lineNumber += 1) {
    const lineText = lines[lineNumber - 1] || ''
    if (!lineText.trim() || !isQuoteLikeLine(lineText) || isCalloutLine(lineText) || metadata.get(lineNumber)?.calloutBlock)
      continue
    const start = lineNumber
    let end = lineNumber
    while (end + 1 <= lines.length) {
      const nextText = lines[end] || ''
      if (!nextText.trim() || !isQuoteLikeLine(nextText) || isCalloutLine(nextText) || metadata.get(end + 1)?.calloutBlock)
        break
      end += 1
    }
    for (let current = start; current <= end; current += 1) {
      getLineMeta(metadata, current).quoteBlock = {
        first: current === start,
        last: current === end,
      }
    }
    lineNumber = end
  }

  return metadata
}
