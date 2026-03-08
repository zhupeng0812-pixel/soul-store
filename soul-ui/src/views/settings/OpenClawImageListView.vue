<script setup lang="ts">
import { computed, h, onMounted, reactive, ref } from 'vue'
import {
  NButton,
  NDataTable,
  NDescriptions,
  NDescriptionsItem,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NPopconfirm,
  NSelect,
  NSpace,
  NSpin,
  NSwitch,
  NTag,
  useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import {
  createOpenClawImage,
  deleteOpenClawImage,
  listOpenClawImages,
  updateOpenClawImage,
} from '../../api/openclawImages'
import type {
  OpenClawImageResponse,
  OpenClawImageSourceType,
} from '../../types'
import { formatDate, formatFileSize } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const message = useMessage()
const loading = ref(false)
const images = ref<OpenClawImageResponse[]>([])
const showModal = ref(false)
const modalLoading = ref(false)
const editingId = ref<string | null>(null)
const uploadFile = ref<File | null>(null)

const showDetailModal = ref(false)
const detailImage = ref<OpenClawImageResponse | null>(null)

function openDetail(image: OpenClawImageResponse) {
  detailImage.value = image
  showDetailModal.value = true
}

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: 'OpenClaw 镜像管理' },
]

const sourceTypeOptions = [
  { label: '仓库镜像', value: 'registry' },
  { label: '上传归档', value: 'uploaded_archive' },
  { label: '远端归档', value: 'remote_archive' },
]

const sourceTypeLabel: Record<OpenClawImageSourceType, string> = {
  registry: '仓库镜像',
  uploaded_archive: '上传归档',
  remote_archive: '远端归档',
}

const form = reactive({
  name: '',
  source_type: 'registry' as OpenClawImageSourceType,
  image_ref: 'ghcr.io/openclaw/openclaw:latest',
  archive_url: '',
  note: '',
  enabled: true,
})

const modalTitle = computed(() => (editingId.value ? '编辑镜像' : '新增镜像'))
const currentImage = computed(() => images.value.find((item) => item.id === editingId.value) ?? null)
const imageRefLabel = computed(() =>
  form.source_type === 'registry' ? '镜像引用' : '加载后镜像名',
)
const imageRefPlaceholder = computed(() =>
  form.source_type === 'registry'
    ? '如：ghcr.io/openclaw/openclaw:latest'
    : '如：ghcr.io/openclaw/openclaw:latest（归档 load 后可用的镜像名）',
)
const imageRefHint = computed(() =>
  form.source_type === 'registry'
    ? '直接作为 docker compose 的 image 使用。'
    : '归档文件本身不是运行时镜像，这里填写 docker load 后实际要运行的镜像名/标签。',
)

function resetForm() {
  form.name = ''
  form.source_type = 'registry'
  form.image_ref = 'ghcr.io/openclaw/openclaw:latest'
  form.archive_url = ''
  form.note = ''
  form.enabled = true
  uploadFile.value = null
  editingId.value = null
}

function openCreate() {
  resetForm()
  showModal.value = true
}

function openEdit(image: OpenClawImageResponse) {
  resetForm()
  editingId.value = image.id
  form.name = image.name
  form.source_type = image.source_type
  form.image_ref = image.image_ref
  form.archive_url = image.archive_url || ''
  form.note = image.note || ''
  form.enabled = image.enabled
  showModal.value = true
}

function onSelectFile(event: Event) {
  const target = event.target as HTMLInputElement | null
  uploadFile.value = target?.files?.[0] || null
}

async function load() {
  loading.value = true
  try {
    images.value = await listOpenClawImages()
  } catch {
    message.error('加载镜像列表失败')
  } finally {
    loading.value = false
  }
}

async function handleSubmit() {
  if (!form.name.trim() || !form.image_ref.trim()) {
    message.warning('请填写镜像名称和部署镜像名')
    return
  }
  if (form.source_type === 'remote_archive' && !form.archive_url.trim()) {
    message.warning('请填写归档下载 URL')
    return
  }
  if (form.source_type === 'uploaded_archive' && !editingId.value && !uploadFile.value) {
    message.warning('请上传镜像归档文件')
    return
  }

  modalLoading.value = true
  try {
    const payload = {
      name: form.name.trim(),
      source_type: form.source_type,
      image_ref: form.image_ref.trim(),
      archive_url: form.source_type === 'remote_archive' ? form.archive_url.trim() : '',
      note: form.note.trim(),
      enabled: form.enabled,
      file: uploadFile.value,
    }
    if (editingId.value) {
      await updateOpenClawImage(editingId.value, payload)
      message.success('镜像已更新')
    } else {
      await createOpenClawImage(payload)
      message.success('镜像已创建')
    }
    showModal.value = false
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '保存失败')
  } finally {
    modalLoading.value = false
  }
}

async function handleDelete(id: string) {
  try {
    await deleteOpenClawImage(id)
    message.success('已删除')
    await load()
  } catch (error: unknown) {
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '删除失败')
  }
}

async function handleToggleEnabled(image: OpenClawImageResponse, enabled: boolean) {
  const previous = image.enabled
  image.enabled = enabled
  try {
    await updateOpenClawImage(image.id, { enabled })
  } catch (error: unknown) {
    image.enabled = previous
    const err = error as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail || '更新失败')
  }
}

const columns: DataTableColumns<OpenClawImageResponse> = [
  {
    title: '名称',
    key: 'name',
    width: 200,
    render: (row) =>
      h('div', { class: 'flex items-center gap-2' }, [
        h('span', { class: 'font-medium' }, row.name),
        row.is_builtin ? h(NTag, { size: 'small', type: 'info' }, () => '内置') : null,
      ]),
  },
  {
    title: '来源',
    key: 'source_type',
    width: 110,
    render: (row) => h(NTag, { size: 'small' }, () => sourceTypeLabel[row.source_type]),
  },
  {
    title: '部署镜像名',
    key: 'image_ref',
    ellipsis: { tooltip: true },
    render: (row) => row.image_ref,
  },
  {
    title: '使用中',
    key: 'instance_count',
    width: 80,
    render: (row) => h(NTag, { size: 'small', type: row.instance_count ? 'warning' : 'default' }, () => String(row.instance_count)),
  },
  {
    title: '启用',
    key: 'enabled',
    width: 80,
    render: (row) =>
      h(NSwitch, {
        value: row.enabled,
        disabled: row.is_builtin,
        onUpdateValue: (value: boolean) => handleToggleEnabled(row, value),
      }),
  },
  {
    title: '操作',
    key: 'actions',
    width: 170,
    render: (row) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => openDetail(row) }, () => '详情'),
          h(NButton, { size: 'small', onClick: () => openEdit(row) }, () => '编辑'),
          row.is_builtin
            ? null
            : h(
                NPopconfirm,
                { onPositiveClick: () => handleDelete(row.id) },
                {
                  trigger: () => h(NButton, { size: 'small', type: 'error' }, () => '删除'),
                  default: () => '确定删除该镜像吗？',
                },
              ),
        ],
      }),
  },
]

onMounted(load)
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex items-center justify-between">
      <div class="text-sm text-gray-500">
        管理 OpenClaw 可用镜像。支持仓库镜像、上传归档、远端归档三种来源；归档类型需额外填写 load 后镜像名。
      </div>
      <NButton type="primary" @click="openCreate">
        新增镜像
      </NButton>
    </div>

    <NSpin :show="loading">
      <NDataTable
        :columns="columns"
        :data="images"
        :row-key="(row: OpenClawImageResponse) => row.id"
      />
    </NSpin>

    <!-- 详情弹框 -->
    <NModal v-model:show="showDetailModal" preset="card" title="镜像详情" style="max-width: 640px">
      <NDescriptions v-if="detailImage" label-placement="left" :column="1" bordered label-style="width:130px">
        <NDescriptionsItem label="名称">
          <div class="flex items-center gap-2">
            <span class="font-medium">{{ detailImage.name }}</span>
            <NTag v-if="detailImage.is_builtin" size="small" type="info">内置</NTag>
          </div>
        </NDescriptionsItem>
        <NDescriptionsItem label="来源类型">
          <NTag size="small">{{ sourceTypeLabel[detailImage.source_type] }}</NTag>
        </NDescriptionsItem>
        <NDescriptionsItem label="部署镜像名">
          <span class="break-all font-mono text-sm">{{ detailImage.image_ref }}</span>
        </NDescriptionsItem>
        <NDescriptionsItem v-if="detailImage.source_type === 'remote_archive'" label="归档 URL">
          <span class="break-all text-sm">{{ detailImage.archive_url || '—' }}</span>
        </NDescriptionsItem>
        <NDescriptionsItem v-if="detailImage.source_type === 'uploaded_archive'" label="归档文件">
          {{ detailImage.original_file_name || '—' }}
        </NDescriptionsItem>
        <NDescriptionsItem v-if="detailImage.file_size_bytes" label="文件大小">
          {{ formatFileSize(detailImage.file_size_bytes) }}
        </NDescriptionsItem>
        <NDescriptionsItem v-if="detailImage.file_sha256" label="SHA256">
          <span class="break-all font-mono text-xs text-gray-500">{{ detailImage.file_sha256 }}</span>
        </NDescriptionsItem>
        <NDescriptionsItem label="备注">
          {{ detailImage.note || '—' }}
        </NDescriptionsItem>
        <NDescriptionsItem label="上传人">
          {{ detailImage.uploaded_by_name || '—' }}
        </NDescriptionsItem>
        <NDescriptionsItem label="使用中实例">
          <NTag size="small" :type="detailImage.instance_count ? 'warning' : 'default'">
            {{ detailImage.instance_count }}
          </NTag>
        </NDescriptionsItem>
        <NDescriptionsItem label="启用状态">
          <NTag size="small" :type="detailImage.enabled ? 'success' : 'default'">
            {{ detailImage.enabled ? '已启用' : '已禁用' }}
          </NTag>
        </NDescriptionsItem>
        <NDescriptionsItem label="创建时间">
          {{ formatDate(detailImage.created_at) }}
        </NDescriptionsItem>
        <NDescriptionsItem label="更新时间">
          {{ formatDate(detailImage.updated_at) }}
        </NDescriptionsItem>
      </NDescriptions>
      <template #action>
        <NSpace justify="end">
          <NButton @click="showDetailModal = false">关闭</NButton>
          <NButton type="primary" @click="() => { showDetailModal = false; openEdit(detailImage!) }">编辑</NButton>
        </NSpace>
      </template>
    </NModal>

    <!-- 编辑 / 新增弹框 -->
    <NModal v-model:show="showModal" preset="card" :title="modalTitle" style="max-width: 720px">
      <NForm label-placement="left" label-width="120">
        <NFormItem label="镜像名称" required>
          <NInput v-model:value="form.name" placeholder="如：official-latest / prod-20260308" />
        </NFormItem>
        <NFormItem label="来源类型" required>
          <NSelect
            v-model:value="form.source_type"
            :options="sourceTypeOptions"
          />
        </NFormItem>
        <NFormItem :label="imageRefLabel" required>
          <div class="w-full">
            <NInput v-model:value="form.image_ref" :placeholder="imageRefPlaceholder" />
            <div class="mt-1 text-xs text-gray-500">
              {{ imageRefHint }}
            </div>
          </div>
        </NFormItem>
        <NFormItem v-if="form.source_type === 'remote_archive'" label="归档下载 URL" required>
          <NInput
            v-model:value="form.archive_url"
            placeholder="如：https://example.com/openclaw.tar.gz"
          />
        </NFormItem>
        <NFormItem v-if="form.source_type === 'uploaded_archive'" label="上传归档" required>
          <div class="w-full space-y-2">
            <input type="file" accept=".tar,.tar.gz,.tgz" @change="onSelectFile" />
            <div v-if="uploadFile" class="text-xs text-gray-500">
              已选择：{{ uploadFile.name }}
            </div>
            <div v-else-if="currentImage?.original_file_name" class="text-xs text-gray-500">
              当前文件：{{ currentImage.original_file_name }}
            </div>
            <div class="text-xs text-gray-500">
              上传归档不需要填写来源 URL，只需上传文件并填写加载后镜像名。
            </div>
          </div>
        </NFormItem>
        <NFormItem label="备注">
          <NInput
            v-model:value="form.note"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 4 }"
            placeholder="补充用途、来源、版本说明"
          />
        </NFormItem>
        <NFormItem label="启用">
          <NSwitch v-model:value="form.enabled" :disabled="currentImage?.is_builtin" />
        </NFormItem>
      </NForm>
      <template #action>
        <NSpace justify="end">
          <NButton @click="showModal = false">取消</NButton>
          <NButton type="primary" :loading="modalLoading" @click="handleSubmit">
            保存
          </NButton>
        </NSpace>
      </template>
    </NModal>
  </div>
</template>
