<script setup lang="ts">
import { computed, h, onMounted, reactive, ref } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NDataTable,
  NDescriptions,
  NDescriptionsItem,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NModal,
  NPopconfirm,
  NProgress,
  NSelect,
  NSpace,
  NSpin,
  NSwitch,
  NTag,
  useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import {
  archiveClientRelease,
  createClientRelease,
  createClientReleaseAsset,
  deleteClientRelease,
  deleteClientReleaseAsset,
  getClientRelease,
  listClientReleases,
  publishClientRelease,
  unpublishClientRelease,
  updateClientRelease,
  updateClientReleaseAsset,
  type ClientReleaseAssetFormPayload,
} from '../../api/clientReleases'
import { resolveApiUrl } from '../../api/client'
import type {
  ClientReleaseAssetDeliveryType,
  ClientReleaseAssetResponse,
  ClientReleaseAssetRole,
  ClientReleaseChannel,
  ClientReleasePlatform,
  ClientReleaseProduct,
  ClientReleaseResponse,
  ClientReleaseStatus,
} from '../../types'
import {
  buildReleasePlatformSlots,
  getReleasePlatformBlueprints,
  RELEASE_PLATFORM_STATUS_LABELS,
  RELEASE_PLATFORM_STATUS_TYPES,
  resolvePreferredPlatformForNewAsset,
} from '../../utils/clientReleasePlatforms'
import { formatDate, formatFileSize } from '../../utils/format'

const message = useMessage()

const loading = ref(false)
const releases = ref<ClientReleaseResponse[]>([])
const filters = reactive<{
  product: ClientReleaseProduct | null
  channel: ClientReleaseChannel | null
  status: ClientReleaseStatus | null
  platform: ClientReleasePlatform | null
}>({
  product: null,
  channel: null,
  status: null,
  platform: null,
})

const showReleaseModal = ref(false)
const releaseModalLoading = ref(false)
const editingReleaseId = ref<string | null>(null)
const releaseForm = reactive({
  product: 'desktop' as ClientReleaseProduct,
  version: '',
  build_number: null as number | null,
  channel: 'stable' as ClientReleaseChannel,
  title: '',
  release_notes_markdown: '',
  upgrade_notes_markdown: '',
  force_update: false,
})

const showDetailModal = ref(false)
const detailLoading = ref(false)
const detailRelease = ref<ClientReleaseResponse | null>(null)

const showAssetModal = ref(false)
const assetModalLoading = ref(false)
const editingAssetId = ref<string | null>(null)
const assetFile = ref<File | null>(null)
const assetUploadPercent = ref<number | null>(null)
const assetUploadLoadedBytes = ref<number | null>(null)
const assetUploadTotalBytes = ref<number | null>(null)
const assetForm = reactive({
  platform: 'windows' as ClientReleasePlatform,
  asset_role: 'installer' as ClientReleaseAssetRole,
  delivery_type: 'uploaded_file' as ClientReleaseAssetDeliveryType,
  is_primary: true,
  is_public: true,
  label: '',
  external_url: '',
  sort_order: 0,
  note: '',
})

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '客户端发布' },
]

const productOptions = [
  { label: '桌面端', value: 'desktop' },
  { label: '移动端', value: 'mobile' },
]

const channelOptions = [
  { label: '正式版', value: 'stable' },
  { label: '内测版', value: 'beta' },
  { label: '内部版', value: 'internal' },
]

const statusOptions = [
  { label: '草稿', value: 'draft' },
  { label: '已发布', value: 'published' },
  { label: '已归档', value: 'archived' },
]

const desktopPlatformOptions = [
  { label: 'Windows', value: 'windows' },
  { label: 'macOS', value: 'macos' },
]

const mobilePlatformOptions = [
  { label: 'Android', value: 'android' },
  { label: 'iOS', value: 'ios' },
]

const assetRoleOptions = [
  { label: '安装包', value: 'installer' },
  { label: '应用包', value: 'package' },
  { label: '商店链接', value: 'store_link' },
  { label: 'Manifest', value: 'manifest' },
  { label: 'Blockmap', value: 'blockmap' },
]

const deliveryTypeOptions = [
  { label: '上传文件', value: 'uploaded_file' },
  { label: '外部链接', value: 'external_url' },
]

const assetPlatformOptions = computed(() =>
  (detailRelease.value?.product ?? releaseForm.product) === 'desktop'
    ? desktopPlatformOptions
    : mobilePlatformOptions,
)
const releasePlatformBlueprints = computed(() => getReleasePlatformBlueprints(releaseForm.product))
const detailPlatformSlots = computed(() =>
  detailRelease.value ? buildReleasePlatformSlots(detailRelease.value) : [],
)
const detailReadyPlatformCount = computed(
  () => detailPlatformSlots.value.filter((slot) => slot.status === 'ready').length,
)
const platformStatusLabels = RELEASE_PLATFORM_STATUS_LABELS
const platformStatusTypes = RELEASE_PLATFORM_STATUS_TYPES

const releaseModalTitle = computed(() => (editingReleaseId.value ? '编辑发布版本' : '新建发布版本'))
const assetModalTitle = computed(() => (editingAssetId.value ? '编辑发布资产' : '新增发布资产'))
const canEditDetailRelease = computed(() => detailRelease.value?.status === 'draft')
const showUploadProgress = computed(
  () => assetModalLoading.value
    && assetForm.delivery_type === 'uploaded_file'
    && assetFile.value !== null
    && (assetUploadPercent.value !== null || assetUploadLoadedBytes.value !== null),
)
const assetUploadProgressText = computed(() => {
  if (assetUploadLoadedBytes.value == null) return ''
  const loaded = formatFileSize(assetUploadLoadedBytes.value)
  if (assetUploadTotalBytes.value == null || assetUploadTotalBytes.value <= 0) {
    return `已上传 ${loaded}`
  }
  return `已上传 ${loaded} / ${formatFileSize(assetUploadTotalBytes.value)}`
})
const assetSelectedFileText = computed(() => {
  if (!assetFile.value) return editingAssetId.value ? '不重新选择文件则保留当前资产文件。' : '请选择要上传的客户端文件。'
  return `${assetFile.value.name} · ${formatFileSize(assetFile.value.size)}`
})
const assetSubmitButtonText = computed(() => {
  if (!assetModalLoading.value) return '保存'
  if (showUploadProgress.value && assetUploadPercent.value != null) {
    return `上传中 ${assetUploadPercent.value}%`
  }
  return assetForm.delivery_type === 'uploaded_file' && assetFile.value ? '上传中…' : '保存中…'
})

const statusTypeMap: Record<ClientReleaseStatus, 'default' | 'success' | 'warning'> = {
  draft: 'default',
  published: 'success',
  archived: 'warning',
}

const channelTypeMap: Record<ClientReleaseChannel, 'success' | 'warning' | 'info'> = {
  stable: 'success',
  beta: 'warning',
  internal: 'info',
}

function productLabel(product: ClientReleaseProduct) {
  return product === 'desktop' ? '桌面端' : '移动端'
}

function channelLabel(channel: ClientReleaseChannel) {
  return channelOptions.find((item) => item.value === channel)?.label ?? channel
}

function statusLabel(status: ClientReleaseStatus) {
  return statusOptions.find((item) => item.value === status)?.label ?? status
}

function platformLabel(platform: ClientReleasePlatform) {
  return assetPlatformOptions.value.find((item) => item.value === platform)?.label
    ?? desktopPlatformOptions.find((item) => item.value === platform)?.label
    ?? mobilePlatformOptions.find((item) => item.value === platform)?.label
    ?? platform
}

function assetRoleLabel(role: ClientReleaseAssetRole) {
  return assetRoleOptions.find((item) => item.value === role)?.label ?? role
}

function deliveryTypeLabel(deliveryType: ClientReleaseAssetDeliveryType) {
  return deliveryTypeOptions.find((item) => item.value === deliveryType)?.label ?? deliveryType
}

function statusTextForRelease(release: ClientReleaseResponse) {
  return release.status === 'published'
    ? `已发布${release.published_at ? ` · ${formatDate(release.published_at)}` : ''}`
    : statusLabel(release.status)
}

function resetReleaseForm() {
  editingReleaseId.value = null
  releaseForm.product = 'desktop'
  releaseForm.version = ''
  releaseForm.build_number = null
  releaseForm.channel = 'stable'
  releaseForm.title = ''
  releaseForm.release_notes_markdown = ''
  releaseForm.upgrade_notes_markdown = ''
  releaseForm.force_update = false
}

function resetAssetForm(preferredPlatform: ClientReleasePlatform | null = null) {
  editingAssetId.value = null
  assetFile.value = null
  resetAssetUploadProgress()
  const currentProduct = detailRelease.value?.product ?? releaseForm.product
  assetForm.platform = preferredPlatform ?? (currentProduct === 'mobile' ? 'android' : 'windows')
  assetForm.asset_role = currentProduct === 'mobile' ? 'package' : 'installer'
  assetForm.delivery_type = 'uploaded_file'
  assetForm.is_primary = true
  assetForm.is_public = true
  assetForm.label = ''
  assetForm.external_url = ''
  assetForm.sort_order = 0
  assetForm.note = ''
}

function resetAssetUploadProgress() {
  assetUploadPercent.value = null
  assetUploadLoadedBytes.value = null
  assetUploadTotalBytes.value = null
}

async function loadReleases() {
  loading.value = true
  try {
    releases.value = await listClientReleases({
      product: filters.product ?? undefined,
      channel: filters.channel ?? undefined,
      status: filters.status ?? undefined,
      platform: filters.platform ?? undefined,
    })
  } catch {
    message.error('加载客户端发布列表失败')
  } finally {
    loading.value = false
  }
}

async function refreshDetail(releaseId: string | null = detailRelease.value?.id ?? null) {
  if (!releaseId) return
  detailLoading.value = true
  try {
    detailRelease.value = await getClientRelease(releaseId)
  } catch {
    message.error('加载发布详情失败')
  } finally {
    detailLoading.value = false
  }
}

function openCreateRelease() {
  resetReleaseForm()
  showReleaseModal.value = true
}

function openEditRelease(release: ClientReleaseResponse) {
  resetReleaseForm()
  editingReleaseId.value = release.id
  releaseForm.product = release.product
  releaseForm.version = release.version
  releaseForm.build_number = release.build_number
  releaseForm.channel = release.channel
  releaseForm.title = release.title ?? ''
  releaseForm.release_notes_markdown = release.release_notes_markdown ?? ''
  releaseForm.upgrade_notes_markdown = release.upgrade_notes_markdown ?? ''
  releaseForm.force_update = release.force_update
  showReleaseModal.value = true
}

async function submitRelease() {
  if (!releaseForm.version.trim()) {
    message.warning('请填写版本号')
    return
  }

  releaseModalLoading.value = true
  try {
    const payload = {
      product: releaseForm.product,
      version: releaseForm.version.trim(),
      build_number: releaseForm.build_number,
      channel: releaseForm.channel,
      title: releaseForm.title.trim() || null,
      release_notes_markdown: releaseForm.release_notes_markdown.trim(),
      upgrade_notes_markdown: releaseForm.upgrade_notes_markdown.trim(),
      force_update: releaseForm.force_update,
    }

    if (editingReleaseId.value) {
      await updateClientRelease(editingReleaseId.value, payload)
      message.success('发布版本已更新')
    } else {
      await createClientRelease(payload)
      message.success('发布版本已创建')
    }
    showReleaseModal.value = false
    await loadReleases()
    await refreshDetail()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '保存发布版本失败')
  } finally {
    releaseModalLoading.value = false
  }
}

async function openDetail(release: ClientReleaseResponse) {
  showDetailModal.value = true
  detailRelease.value = release
  await refreshDetail(release.id)
}

function openCreateAsset(release: ClientReleaseResponse) {
  detailRelease.value = release
  resetAssetForm(resolvePreferredPlatformForNewAsset(release))
  showAssetModal.value = true
}

function openCreateAssetForPlatform(release: ClientReleaseResponse, platform: ClientReleasePlatform) {
  detailRelease.value = release
  resetAssetForm(platform)
  showAssetModal.value = true
}

function openEditAsset(release: ClientReleaseResponse, asset: ClientReleaseAssetResponse) {
  detailRelease.value = release
  resetAssetForm()
  editingAssetId.value = asset.id
  assetForm.platform = asset.platform
  assetForm.asset_role = asset.asset_role
  assetForm.delivery_type = asset.delivery_type
  assetForm.is_primary = asset.is_primary
  assetForm.is_public = asset.is_public
  assetForm.label = asset.label ?? ''
  assetForm.external_url = asset.external_url ?? ''
  assetForm.sort_order = asset.sort_order
  assetForm.note = asset.note ?? ''
  showAssetModal.value = true
}

function onSelectAssetFile(event: Event) {
  const target = event.target as HTMLInputElement | null
  resetAssetUploadProgress()
  assetFile.value = target?.files?.[0] || null
}

function closeAssetModal() {
  if (assetModalLoading.value) return
  showAssetModal.value = false
  resetAssetForm()
}

async function submitAsset() {
  if (!detailRelease.value) return
  if (assetForm.delivery_type === 'uploaded_file' && !editingAssetId.value && !assetFile.value) {
    message.warning('请先选择上传文件')
    return
  }
  if (assetForm.delivery_type === 'external_url' && !assetForm.external_url.trim()) {
    message.warning('请填写外部下载链接')
    return
  }

  assetModalLoading.value = true
  resetAssetUploadProgress()
  try {
    const payload: ClientReleaseAssetFormPayload = {
      platform: assetForm.platform,
      asset_role: assetForm.asset_role,
      delivery_type: assetForm.delivery_type,
      is_primary: assetForm.is_primary,
      is_public: assetForm.is_public,
      label: assetForm.label.trim() || null,
      external_url: assetForm.delivery_type === 'external_url' ? assetForm.external_url.trim() : null,
      sort_order: assetForm.sort_order ?? 0,
      note: assetForm.note.trim() || null,
      file: assetFile.value,
    }
    const uploadOptions = assetForm.delivery_type === 'uploaded_file' && assetFile.value
      ? {
          onUploadProgress: (event: { loaded: number; total?: number }) => {
            assetUploadLoadedBytes.value = event.loaded
            assetUploadTotalBytes.value = event.total ?? assetFile.value?.size ?? null
            if (assetUploadTotalBytes.value && assetUploadTotalBytes.value > 0) {
              assetUploadPercent.value = Math.min(
                100,
                Math.max(0, Math.round((event.loaded / assetUploadTotalBytes.value) * 100)),
              )
            } else {
              assetUploadPercent.value = null
            }
          },
        }
      : undefined
    if (editingAssetId.value) {
      await updateClientReleaseAsset(editingAssetId.value, payload, uploadOptions)
      message.success('发布资产已更新')
    } else {
      await createClientReleaseAsset(detailRelease.value.id, payload, uploadOptions)
      message.success('发布资产已创建')
    }
    showAssetModal.value = false
    await loadReleases()
    await refreshDetail(detailRelease.value.id)
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '保存发布资产失败')
  } finally {
    assetModalLoading.value = false
    resetAssetUploadProgress()
  }
}

async function handleReleaseAction(
  action: 'publish' | 'unpublish' | 'archive' | 'delete',
  release: ClientReleaseResponse,
) {
  try {
    if (action === 'publish') {
      await publishClientRelease(release.id)
      message.success('版本已发布')
    } else if (action === 'unpublish') {
      await unpublishClientRelease(release.id)
      message.success('版本已取消发布')
    } else if (action === 'archive') {
      await archiveClientRelease(release.id)
      message.success('版本已归档')
    } else {
      await deleteClientRelease(release.id)
      message.success('版本已删除')
      if (detailRelease.value?.id === release.id) {
        showDetailModal.value = false
        detailRelease.value = null
      }
      await loadReleases()
      return
    }
    await loadReleases()
    await refreshDetail(release.id)
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '操作失败')
  }
}

async function handleDeleteAsset(assetId: string) {
  try {
    await deleteClientReleaseAsset(assetId)
    message.success('发布资产已删除')
    await loadReleases()
    await refreshDetail()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '删除发布资产失败')
  }
}

async function copyLink(path: string | null | undefined) {
  const resolved = resolveApiUrl(path)
  if (!resolved) {
    message.warning('当前资产没有可复制的下载链接')
    return
  }
  const absolute = new URL(resolved, window.location.origin).toString()
  await navigator.clipboard.writeText(absolute)
  message.success('下载链接已复制')
}

function openDownload(path: string | null | undefined) {
  const resolved = resolveApiUrl(path)
  if (!resolved) {
    message.warning('当前资产没有可打开的下载链接')
    return
  }
  window.open(resolved, '_blank', 'noopener,noreferrer')
}

function platformSlotSummary(slot: ReturnType<typeof buildReleasePlatformSlots>[number]) {
  if (slot.status === 'ready') {
    return '已具备公开下载位，可在公开下载页显示。'
  }
  if (slot.status === 'pending') {
    return slot.hasPrimaryAsset
      ? `已有 ${slot.assetCount} 个资产，但主下载位还未公开可见。`
      : `已有 ${slot.assetCount} 个资产，但还缺主下载位。`
  }
  return '尚未录入该平台资产。'
}

const releaseColumns: DataTableColumns<ClientReleaseResponse> = [
  {
    title: '标题 / 版本',
    key: 'title',
    minWidth: 220,
    render: (row) =>
      h('div', { class: 'flex flex-col gap-1' }, [
        h('strong', row.title || `${productLabel(row.product)} ${row.version}`),
        h('span', { class: 'text-xs text-gray-500' }, [
          `版本 ${row.version}`,
          row.build_number != null ? ` · Build ${row.build_number}` : '',
        ]),
      ]),
  },
  {
    title: '产品线',
    key: 'product',
    width: 96,
    render: (row) => productLabel(row.product),
  },
  {
    title: '渠道',
    key: 'channel',
    width: 92,
    render: (row) => h(NTag, { size: 'small', type: channelTypeMap[row.channel] }, () => channelLabel(row.channel)),
  },
  {
    title: '状态',
    key: 'status',
    width: 110,
    render: (row) => h(NTag, { size: 'small', type: statusTypeMap[row.status] }, () => statusLabel(row.status)),
  },
  {
    title: '平台覆盖',
    key: 'platforms',
    minWidth: 240,
    render: (row) =>
      h(NSpace, { size: 6 }, {
        default: () =>
          buildReleasePlatformSlots(row).map((slot) =>
            h(
              NTag,
              {
                size: 'small',
                bordered: false,
                type: platformStatusTypes[slot.status],
              },
              () => `${slot.label} · ${platformStatusLabels[slot.status]}`,
            ),
          ),
      }),
  },
  {
    title: '资产数',
    key: 'asset_count',
    width: 80,
    render: (row) => String(row.asset_count),
  },
  {
    title: '发布时间',
    key: 'published_at',
    width: 150,
    render: (row) => (row.published_at ? formatDate(row.published_at) : '—'),
  },
  {
    title: '操作',
    key: 'actions',
    width: 300,
    render: (row) =>
      h(NSpace, { size: 6 }, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => openDetail(row) }, () => '详情'),
          row.status === 'draft'
            ? h(NButton, { size: 'small', onClick: () => openEditRelease(row) }, () => '编辑')
            : null,
          row.status === 'draft'
            ? h(
                NPopconfirm,
                { onPositiveClick: () => handleReleaseAction('publish', row) },
                {
                  trigger: () => h(NButton, { size: 'small', type: 'primary' }, () => '发布'),
                  default: () => '确认发布该版本吗？',
                },
              )
            : null,
          row.status === 'published'
            ? h(
                NPopconfirm,
                { onPositiveClick: () => handleReleaseAction('unpublish', row) },
                {
                  trigger: () => h(NButton, { size: 'small' }, () => '取消发布'),
                  default: () => '确认将该版本退回草稿吗？',
                },
              )
            : null,
          row.status !== 'archived'
            ? h(
                NPopconfirm,
                { onPositiveClick: () => handleReleaseAction('archive', row) },
                {
                  trigger: () => h(NButton, { size: 'small', type: 'warning' }, () => '归档'),
                  default: () => '确认归档该版本吗？',
                },
              )
            : null,
          row.status === 'draft'
            ? h(
                NPopconfirm,
                { onPositiveClick: () => handleReleaseAction('delete', row) },
                {
                  trigger: () => h(NButton, { size: 'small', type: 'error' }, () => '删除'),
                  default: () => '确认删除该草稿版本吗？',
                },
              )
            : null,
        ].filter(Boolean),
      }),
  },
]

const assetColumns = computed<DataTableColumns<ClientReleaseAssetResponse>>(() => [
  {
    title: '平台',
    key: 'platform',
    width: 84,
    render: (row) => platformLabel(row.platform),
  },
  {
    title: '类型',
    key: 'asset_role',
    width: 110,
    render: (row) => assetRoleLabel(row.asset_role),
  },
  {
    title: '交付方式',
    key: 'delivery_type',
    width: 96,
    render: (row) => deliveryTypeLabel(row.delivery_type),
  },
  {
    title: '标签',
    key: 'flags',
    width: 130,
    render: (row) =>
      h(NSpace, { size: 4 }, {
        default: () => [
          row.is_primary ? h(NTag, { size: 'small', type: 'success' }, () => '主下载位') : null,
          row.is_public ? h(NTag, { size: 'small', type: 'info' }, () => '公开') : null,
        ].filter(Boolean),
      }),
  },
  {
    title: '文件 / 链接',
    key: 'target',
    minWidth: 220,
    render: (row) =>
      h('div', { class: 'flex flex-col gap-1' }, [
        h('span', row.label || row.original_file_name || row.external_url || '—'),
        row.file_size_bytes != null
          ? h('span', { class: 'text-xs text-gray-500' }, formatFileSize(row.file_size_bytes))
          : null,
      ]),
  },
  {
    title: '操作',
    key: 'actions',
    width: 220,
    render: (row) =>
      h(NSpace, { size: 6 }, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => openDownload(row.download_url) }, () => '打开'),
          h(NButton, { size: 'small', onClick: () => copyLink(row.download_url) }, () => '复制链接'),
          canEditDetailRelease.value
            ? h(NButton, { size: 'small', onClick: () => openEditAsset(detailRelease.value!, row) }, () => '编辑')
            : null,
          canEditDetailRelease.value
            ? h(
                NPopconfirm,
                { onPositiveClick: () => handleDeleteAsset(row.id) },
                {
                  trigger: () => h(NButton, { size: 'small', type: 'error' }, () => '删除'),
                  default: () => '确认删除该发布资产吗？',
                },
              )
            : null,
        ].filter(Boolean),
      }),
  },
])

onMounted(() => {
  loadReleases()
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-semibold text-gray-900">客户端发布</h1>
        <p class="mt-1 text-sm text-gray-500">管理桌面端和移动端发布版本、安装包、外部链接和公开下载入口。</p>
      </div>
      <NButton type="primary" @click="openCreateRelease">新建发布版本</NButton>
    </div>

    <NCard>
      <div class="mb-4 grid gap-3 md:grid-cols-4">
        <NSelect v-model:value="filters.product" clearable placeholder="产品线" :options="productOptions" @update:value="loadReleases" />
        <NSelect v-model:value="filters.channel" clearable placeholder="渠道" :options="channelOptions" @update:value="loadReleases" />
        <NSelect v-model:value="filters.status" clearable placeholder="状态" :options="statusOptions" @update:value="loadReleases" />
        <NSelect
          v-model:value="filters.platform"
          clearable
          placeholder="平台"
          :options="[...desktopPlatformOptions, ...mobilePlatformOptions]"
          @update:value="loadReleases"
        />
      </div>

      <NSpin :show="loading">
        <NDataTable :columns="releaseColumns" :data="releases" :bordered="false" :scroll-x="1300" />
      </NSpin>
    </NCard>

    <NModal v-model:show="showReleaseModal" preset="card" :title="releaseModalTitle" style="width: min(720px, 92vw)">
      <NForm label-placement="top">
        <div class="grid gap-3 md:grid-cols-2">
          <NFormItem label="产品线">
            <NSelect v-model:value="releaseForm.product" :options="productOptions" :disabled="editingReleaseId !== null" />
          </NFormItem>
          <NFormItem label="渠道">
            <NSelect v-model:value="releaseForm.channel" :options="channelOptions" />
          </NFormItem>
          <NFormItem label="版本号" required>
            <NInput v-model:value="releaseForm.version" placeholder="如：1.0.2 / 0.3.0-beta.1" />
          </NFormItem>
          <NFormItem label="构建号">
            <NInputNumber v-model:value="releaseForm.build_number" clearable :min="1" class="w-full" placeholder="如：102" />
          </NFormItem>
        </div>

        <NFormItem label="标题">
          <NInput v-model:value="releaseForm.title" placeholder="如：Soul Desktop 1.0.2 稳定版" />
        </NFormItem>

        <NFormItem label="发布说明">
          <NInput v-model:value="releaseForm.release_notes_markdown" type="textarea" :autosize="{ minRows: 3, maxRows: 6 }" placeholder="面向后台和公开页的版本说明" />
        </NFormItem>

        <NFormItem label="升级说明">
          <NInput v-model:value="releaseForm.upgrade_notes_markdown" type="textarea" :autosize="{ minRows: 3, maxRows: 6 }" placeholder="面向客户端升级提示的说明" />
        </NFormItem>

        <NFormItem label="强制升级预留">
          <NSwitch v-model:value="releaseForm.force_update" />
        </NFormItem>

        <NAlert type="info" :show-icon="false" class="mt-2">
          <template #header>发布结构说明</template>
          <div class="space-y-3 text-sm text-slate-600">
            <p>这里先创建“版本 + 渠道”。平台安装包不会在这一步选择，而是在保存后进入“发布详情 → 新增资产”里配置。</p>
            <div class="flex flex-wrap gap-2">
              <span
                v-for="item in releasePlatformBlueprints"
                :key="item.platform"
                class="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-700 shadow-sm"
              >
                {{ item.label }} · {{ item.helper }}
              </span>
            </div>
            <p>想让公开下载页出现某个平台，需要该平台资产满足：主下载位 + 公开可见，并且版本状态为“已发布”。</p>
          </div>
        </NAlert>
      </NForm>

      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="showReleaseModal = false">取消</NButton>
          <NButton type="primary" :loading="releaseModalLoading" @click="submitRelease">保存</NButton>
        </div>
      </template>
    </NModal>

    <NModal v-model:show="showDetailModal" preset="card" title="发布详情" style="width: min(1080px, 96vw)">
      <NSpin :show="detailLoading">
        <template v-if="detailRelease">
          <div class="space-y-4">
            <NDescriptions bordered :column="2" size="small">
              <NDescriptionsItem label="产品线">{{ productLabel(detailRelease.product) }}</NDescriptionsItem>
              <NDescriptionsItem label="状态">
                <NTag :type="statusTypeMap[detailRelease.status]" size="small">{{ statusLabel(detailRelease.status) }}</NTag>
              </NDescriptionsItem>
              <NDescriptionsItem label="版本">{{ detailRelease.version }}</NDescriptionsItem>
              <NDescriptionsItem label="构建号">{{ detailRelease.build_number ?? '—' }}</NDescriptionsItem>
              <NDescriptionsItem label="渠道">
                <NTag :type="channelTypeMap[detailRelease.channel]" size="small">{{ channelLabel(detailRelease.channel) }}</NTag>
              </NDescriptionsItem>
              <NDescriptionsItem label="发布时间">{{ detailRelease.published_at ? formatDate(detailRelease.published_at) : '—' }}</NDescriptionsItem>
              <NDescriptionsItem label="升级提示">{{ detailRelease.force_update ? '强制升级预留已开启' : '普通升级' }}</NDescriptionsItem>
              <NDescriptionsItem label="版本状态">{{ statusTextForRelease(detailRelease) }}</NDescriptionsItem>
              <NDescriptionsItem label="发布说明">{{ detailRelease.release_notes_markdown || '—' }}</NDescriptionsItem>
              <NDescriptionsItem label="升级说明">{{ detailRelease.upgrade_notes_markdown || '—' }}</NDescriptionsItem>
            </NDescriptions>

            <div class="rounded-[28px] border border-emerald-100 bg-[linear-gradient(135deg,rgba(236,253,245,0.9),rgba(255,255,255,0.98),rgba(239,246,255,0.95))] p-4 shadow-sm">
              <div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div class="max-w-2xl">
                  <p class="text-[11px] font-semibold uppercase tracking-[0.28em] text-emerald-600">Platform Coverage</p>
                  <h3 class="mt-2 text-base font-semibold text-slate-900">平台发布位</h3>
                  <p class="mt-1 text-sm leading-6 text-slate-600">
                    公开下载页只有在版本已发布，且对应平台存在“主下载位 + 公开可见”的资产时才会出现。
                  </p>
                </div>
                <div class="rounded-2xl border border-white/80 bg-white/80 px-4 py-3 text-right shadow-sm">
                  <div class="text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-400">公开就绪</div>
                  <div class="mt-1 text-2xl font-semibold text-slate-900">{{ detailReadyPlatformCount }}/{{ detailPlatformSlots.length }}</div>
                  <div class="text-xs text-slate-500">当前已具备公开下载位的平台数</div>
                </div>
              </div>

              <div class="mt-4 grid gap-3 md:grid-cols-2">
                <div
                  v-for="slot in detailPlatformSlots"
                  :key="slot.platform"
                  class="rounded-2xl border px-4 py-4 shadow-sm transition"
                  :class="{
                    'border-emerald-200 bg-white/90': slot.status === 'ready',
                    'border-amber-200 bg-amber-50/80': slot.status === 'pending',
                    'border-slate-200 bg-white/75': slot.status === 'missing',
                  }"
                >
                  <div class="flex items-start justify-between gap-3">
                    <div>
                      <p class="text-sm font-semibold text-slate-900">{{ slot.label }}</p>
                      <p class="mt-1 text-xs text-slate-500">{{ slot.helper }}</p>
                    </div>
                    <NTag :type="platformStatusTypes[slot.status]" size="small" bordered>
                      {{ platformStatusLabels[slot.status] }}
                    </NTag>
                  </div>

                  <p class="mt-3 text-sm leading-6 text-slate-600">{{ platformSlotSummary(slot) }}</p>

                  <div class="mt-4 flex items-center justify-between gap-3">
                    <span class="text-xs text-slate-500">{{ slot.assetCount }} 个资产</span>
                    <NButton
                      v-if="canEditDetailRelease"
                      size="small"
                      :secondary="slot.status === 'ready'"
                      :type="slot.status === 'ready' ? 'default' : 'primary'"
                      @click="openCreateAssetForPlatform(detailRelease, slot.platform)"
                    >
                      {{ slot.status === 'missing' ? `新增${slot.label}资产` : `补充${slot.label}资产` }}
                    </NButton>
                  </div>
                </div>
              </div>
            </div>

            <div class="flex items-center justify-between gap-3">
              <div>
                <h3 class="text-base font-semibold text-gray-900">发布资产</h3>
                <p class="text-sm text-gray-500">每个平台可以维护一个主下载位，其余资产可作为辅助 manifest / blockmap / 外链。</p>
              </div>
              <NButton v-if="canEditDetailRelease" type="primary" secondary @click="openCreateAsset(detailRelease)">新增资产</NButton>
            </div>

            <NDataTable :columns="assetColumns" :data="detailRelease.assets" :bordered="false" :scroll-x="980" />
          </div>
        </template>
      </NSpin>
    </NModal>

    <NModal
      v-model:show="showAssetModal"
      preset="card"
      :title="assetModalTitle"
      :mask-closable="!assetModalLoading"
      :close-on-esc="!assetModalLoading"
      style="width: min(760px, 92vw)"
    >
      <NForm label-placement="top">
        <div class="grid gap-3 md:grid-cols-2">
          <NFormItem label="平台">
            <NSelect v-model:value="assetForm.platform" :options="assetPlatformOptions" />
          </NFormItem>
          <NFormItem label="资产类型">
            <NSelect v-model:value="assetForm.asset_role" :options="assetRoleOptions" />
          </NFormItem>
          <NFormItem label="交付方式">
            <NSelect v-model:value="assetForm.delivery_type" :options="deliveryTypeOptions" />
          </NFormItem>
          <NFormItem label="排序">
            <NInputNumber v-model:value="assetForm.sort_order" class="w-full" />
          </NFormItem>
        </div>

        <div class="grid gap-3 md:grid-cols-2">
          <NFormItem label="主下载位">
            <NSwitch v-model:value="assetForm.is_primary" />
          </NFormItem>
          <NFormItem label="公开可见">
            <NSwitch v-model:value="assetForm.is_public" />
          </NFormItem>
        </div>

        <NFormItem label="展示名称">
          <NInput v-model:value="assetForm.label" placeholder="如：Windows 安装包 / iOS TestFlight" />
        </NFormItem>

        <NFormItem v-if="assetForm.delivery_type === 'external_url'" label="外部下载链接" required>
          <NInput v-model:value="assetForm.external_url" placeholder="https://..." />
        </NFormItem>

        <NFormItem v-else label="上传文件" :required="!editingAssetId">
          <input type="file" @change="onSelectAssetFile" />
          <p class="mt-2 text-sm text-gray-700">{{ assetSelectedFileText }}</p>
          <div v-if="showUploadProgress" class="mt-3 rounded-lg border border-gray-200 bg-gray-50 p-3">
            <div class="mb-2 flex items-center justify-between gap-3 text-sm text-gray-600">
              <span>文件上传进度</span>
              <span>{{ assetUploadPercent ?? 0 }}%</span>
            </div>
            <NProgress
              type="line"
              :percentage="assetUploadPercent ?? 0"
              :show-indicator="false"
              status="info"
              processing
            />
            <p class="mt-2 text-xs text-gray-500">{{ assetUploadProgressText }}</p>
          </div>
          <p class="mt-2 text-xs text-gray-500">
            资产编辑时如果不重新选择文件，则保留现有文件。桌面端支持安装包和辅助 manifest / blockmap，移动端支持安装包或外部商店链接。
          </p>
        </NFormItem>

        <NFormItem label="备注">
          <NInput v-model:value="assetForm.note" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" placeholder="下载提示、适用说明或渠道备注" />
        </NFormItem>
      </NForm>

      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton :disabled="assetModalLoading" @click="closeAssetModal">取消</NButton>
          <NButton type="primary" :loading="assetModalLoading" @click="submitAsset">{{ assetSubmitButtonText }}</NButton>
        </div>
      </template>
    </NModal>
  </div>
</template>
