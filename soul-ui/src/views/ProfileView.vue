<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { NCard, NDescriptions, NDescriptionsItem, NButton, NForm, NFormItem, NInput, NModal, useMessage } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import { listOrgs } from '../api/orgs'
import { listDepartments } from '../api/orgs'
import { listRoles } from '../api/roles'
import { updateUser } from '../api/users'
import type { OrgListResponse, DepartmentResponse, RoleListResponse } from '../types'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'

const auth = useAuthStore()
const message = useMessage()
const orgs = ref<OrgListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const roles = ref<RoleListResponse[]>([])
const loading = ref(false)
const showEdit = ref(false)
const editLoading = ref(false)
const editForm = ref({
  display_name: '',
  email: '',
  phone: '',
})

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: '个人设置' }]

const orgName = computed(() => {
  if (!auth.user?.org_id) return '—'
  return orgs.value.find((o) => o.id === auth.user!.org_id)?.name ?? auth.user.org_id
})

const departmentNames = computed(() => {
  const ids = auth.user?.department_ids ?? []
  if (!ids.length) return '—'
  const names = ids.map((id) => departments.value.find((d) => d.id === id)?.name ?? id)
  return names.join('、')
})

const roleNames = computed(() => {
  const ids = auth.user?.role_ids ?? []
  if (!ids.length) return '—'
  const names = ids.map((id) => (roles.value.find((r) => r.id === id)?.display_name || roles.value.find((r) => r.id === id)?.name) ?? id)
  return names.join('、')
})

async function loadRefs() {
  loading.value = true
  try {
    const [oList, rList] = await Promise.all([listOrgs(), listRoles()])
    orgs.value = oList
    roles.value = rList
    if (auth.user?.org_id) {
      const depts = await listDepartments(auth.user.org_id)
      departments.value = depts
    } else {
      departments.value = []
    }
  } finally {
    loading.value = false
  }
}

function openEdit() {
  editForm.value = {
    display_name: auth.user?.display_name ?? '',
    email: auth.user?.email ?? '',
    phone: auth.user?.phone ?? '',
  }
  showEdit.value = true
}

async function handleEditSubmit() {
  if (!auth.user?.id) return
  editLoading.value = true
  try {
    await updateUser(auth.user.id, {
      display_name: editForm.value.display_name,
      email: editForm.value.email || null,
      phone: editForm.value.phone || null,
    })
    await auth.loadUser()
    message.success('已保存')
    showEdit.value = false
    await loadRefs()
  } catch (e: unknown) {
    message.error((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? '保存失败')
  } finally {
    editLoading.value = false
  }
}

onMounted(() => {
  loadRefs()
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NCard title="账号信息">
      <NDescriptions :column="1" label-placement="left">
        <NDescriptionsItem label="用户名">{{ auth.user?.username ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="显示名">{{ auth.user?.display_name ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="邮箱">{{ auth.user?.email ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="手机号">{{ auth.user?.phone ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="类型">{{ auth.user?.type ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="组织">{{ orgName }}</NDescriptionsItem>
        <NDescriptionsItem label="部门">{{ departmentNames }}</NDescriptionsItem>
        <NDescriptionsItem label="角色">{{ roleNames }}</NDescriptionsItem>
      </NDescriptions>
      <template #header-extra>
        <NButton size="small" @click="openEdit">编辑个人信息</NButton>
      </template>
    </NCard>
    <NCard title="快捷入口">
      <div class="flex flex-wrap gap-3">
        <NButton @click="$router.push('/settings/apikeys')">管理 API Key</NButton>
      </div>
    </NCard>

    <NModal
      :show="showEdit"
      title="编辑个人信息"
      preset="card"
      style="width: 400px"
      :mask-closable="false"
      @update:show="(v: boolean) => { showEdit = v }"
    >
      <NForm label-placement="top">
        <NFormItem label="显示名">
          <NInput v-model:value="editForm.display_name" placeholder="显示名" />
        </NFormItem>
        <NFormItem label="邮箱">
          <NInput v-model:value="editForm.email" placeholder="邮箱" />
        </NFormItem>
        <NFormItem label="手机号">
          <NInput v-model:value="editForm.phone" placeholder="手机号" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="editLoading" @click="handleEditSubmit">保存</NButton>
        </NFormItem>
      </NForm>
    </NModal>
  </div>
</template>
