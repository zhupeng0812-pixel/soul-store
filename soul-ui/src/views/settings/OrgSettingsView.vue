<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NCard, NDescriptions, NDescriptionsItem, NSpin } from 'naive-ui'
import { listOrgs, listDepartments } from '../../api/orgs'
import type { OrgListResponse, DepartmentResponse } from '../../types'
import { formatDate } from '../../utils/format'

const orgs = ref<OrgListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const loading = ref(true)

onMounted(async () => {
  loading.value = true
  try {
    orgs.value = await listOrgs()
    if (orgs.value.length && orgs.value[0]) {
      departments.value = await listDepartments(orgs.value[0].id)
    }
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-semibold text-gray-800">组织与部门</h1>
    <NSpin :show="loading">
      <NCard v-for="o in orgs" :key="o.id" class="mb-4" :title="o.name">
        <NDescriptions :column="2">
          <NDescriptionsItem label="计划">{{ o.plan }}</NDescriptionsItem>
          <NDescriptionsItem label="创建时间">{{ formatDate(o.created_at) }}</NDescriptionsItem>
        </NDescriptions>
      </NCard>
      <NCard v-if="departments.length" title="部门列表">
        <ul class="space-y-1">
          <li v-for="d in departments" :key="d.id" class="text-gray-700">{{ d.name }}</li>
        </ul>
      </NCard>
    </NSpin>
  </div>
</template>
