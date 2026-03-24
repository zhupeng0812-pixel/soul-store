import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('workspace file quote utility includes kind-aware labels and reference fallback wording', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/utils/workspace-file-quote.ts', import.meta.url),
    'utf8',
  )

  assert.ok(source.includes('export function describeWorkspaceFileQuoteSubject'))
  assert.ok(source.includes("return 'Word 文档'"))
  assert.ok(source.includes("return 'Excel 表格'"))
  assert.ok(source.includes("return 'PowerPoint 演示文稿'"))
  assert.ok(source.includes("return 'PDF 文件'"))
  assert.ok(source.includes("return '图片文件'"))
  assert.ok(source.includes("return 'Markdown 文件'"))
  assert.ok(source.includes("return 'JSON 文件'"))
  assert.ok(source.includes("return 'CSV 文件'"))
  assert.ok(source.includes("return '文件夹'"))
  assert.match(source, /请参考\$\{subject\} \\`\$\{filePath\}\\`/)
  assert.match(source, /请参考文件夹路径 \\`\$\{filePath\}\\`/)
  assert.match(source, /\['doc', 'docx', 'wps', 'wpt'\]/)
  assert.match(source, /\['xls', 'xlsx', 'xlsm', 'xlsb', 'ods', 'csv', 'et', 'ett'\]/)
  assert.match(source, /\['ppt', 'pptx', 'dps', 'dpt'\]/)
})

test('workspace file quote utility formats selection quote with subject and line numbers', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/utils/workspace-file-quote.ts', import.meta.url),
    'utf8',
  )

  assert.ok(source.includes('function formatLineLabel'))
  assert.ok(source.includes('function formatPositionLabel'))
  assert.ok(source.includes('第 ${lineStart} 行'))
  assert.ok(source.includes('第 ${lineStart}-${lineEnd} 行'))
  assert.ok(source.includes('第 ${line} 行 ${column} 字'))
  assert.match(source, /引用\$\{subject\} \\`\$\{filePath\}\\` \$\{lineLabel\}：/)
  assert.match(source, /引用\$\{subject\} \\`\$\{filePath\}\\`：/)
  assert.match(source, /\\`\\`\\`/)
})

test('workspace file quote utility exposes compressed preview wording for composer chips', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/utils/workspace-file-quote.ts', import.meta.url),
    'utf8',
  )

  assert.ok(source.includes('export function formatWorkspaceFileQuotePreview'))
  assert.ok(source.includes('当前文件'))
  assert.ok(source.includes('当前文件夹'))
  assert.ok(source.includes('${subject} · ${fileBasename(filePath)}'))
  assert.ok(source.includes('${startLabel} 到 ${endLabel}'))
  assert.ok(source.includes('columnStart'))
  assert.ok(source.includes('columnEnd'))
})
