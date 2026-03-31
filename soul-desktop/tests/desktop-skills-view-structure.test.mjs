import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('skills center only exposes installed and store views', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /label: '已安装'/)
  assert.match(source, /label: 'Skill 商店'/)
  assert.doesNotMatch(source, /label: 'Catalog'/)
  assert.doesNotMatch(source, /已启用/)
  assert.doesNotMatch(source, /Mismatch/)
  assert.doesNotMatch(source, /检查并启用/)
})

test('skills center uses dense row and drawer components instead of stacked cards', async () => {
  const viewSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )
  const rowSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopSkillsCenterRow.vue', import.meta.url),
    'utf8',
  ).catch(() => '')

  assert.match(viewSource, /import DesktopSkillsCenterRow from '..\/components\/DesktopSkillsCenterRow\.vue'/)
  assert.match(viewSource, /import DesktopSkillDetailDrawer from '..\/components\/DesktopSkillDetailDrawer\.vue'/)
  assert.match(viewSource, /class="skills-toolbar"/)
  assert.match(viewSource, /<DesktopSkillDetailDrawer/)
  assert.doesNotMatch(viewSource, /skills-card/)
  assert.doesNotMatch(viewSource, /skills-card-collection/)
  assert.doesNotMatch(viewSource, /skills-card-layout/)
  assert.match(rowSource, /class="skills-list-row"/)
})

test('skills center uses an icon-only refresh action instead of a text label', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopSkillsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import DesktopIcon from '..\/components\/DesktopIcon\.vue'/)
  assert.match(source, /aria-label="刷新技能列表"/)
  assert.match(source, /<DesktopIcon name="refresh" :size="14" \/>/)
  assert.doesNotMatch(source, />刷新<\/NButton>/)
})
