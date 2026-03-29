import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildFileBreadcrumbSegments,
  getBreadcrumbDirectorySegments,
  getBreadcrumbFileLabel,
} from '../src/desktop/utils/file-breadcrumbs.mjs'

test('buildFileBreadcrumbSegments hides the workspace root and preserves nested folders', () => {
  assert.deepEqual(
    buildFileBreadcrumbSegments('src/desktop/components/DesktopPreviewPane.vue'),
    [
      { kind: 'dir', label: 'src', relativePath: 'src' },
      { kind: 'dir', label: 'desktop', relativePath: 'src/desktop' },
      { kind: 'dir', label: 'components', relativePath: 'src/desktop/components' },
      { kind: 'file', label: 'DesktopPreviewPane.vue', relativePath: 'src/desktop/components/DesktopPreviewPane.vue' },
    ],
  )

  assert.deepEqual(
    getBreadcrumbDirectorySegments('src/desktop/components/DesktopPreviewPane.vue'),
    [
      { kind: 'dir', label: 'src', relativePath: 'src' },
      { kind: 'dir', label: 'desktop', relativePath: 'src/desktop' },
      { kind: 'dir', label: 'components', relativePath: 'src/desktop/components' },
    ],
  )
})

test('getBreadcrumbDirectorySegments returns no virtual root segment for root-level files', () => {
  assert.deepEqual(getBreadcrumbDirectorySegments('README.md'), [])
  assert.equal(getBreadcrumbFileLabel('README.md'), 'README.md')
})
