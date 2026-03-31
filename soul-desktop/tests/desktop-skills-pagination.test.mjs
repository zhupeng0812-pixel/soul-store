import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('skills center paginates filtered rows and resets page when filters change', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /NPagination/)
  assert.match(source, /const SKILLS_PAGE_SIZE = \d+/)
  assert.match(source, /const skillsPage = ref\(1\)/)
  assert.match(source, /const filteredRows = computed\(\(\) =>/)
  assert.match(source, /const visibleRows = computed\(\(\) => \{/)
  assert.match(source, /filteredRows\.value\.slice\(start, start \+ SKILLS_PAGE_SIZE\)/)
  assert.match(source, /function handleSkillsPageChange\(page: number\)/)
  assert.match(source, /<NPagination/)
  assert.match(source, /:page="skillsPage"/)
  assert.match(source, /:page-size="SKILLS_PAGE_SIZE"/)
  assert.match(source, /watch\(\[activeView, selectedCategory, searchQuery, selectedInstanceId\],/)
})
