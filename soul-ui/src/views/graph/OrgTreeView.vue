<script setup lang="ts">
import { ref, onMounted, markRaw, computed } from 'vue'
import { VueFlow, type Node, type Edge } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import { NButton, NSpace, NSwitch, NSpin, NEmpty, NDrawer, NDrawerContent, NDescriptions, NDescriptionsItem, NTag, NSelect } from 'naive-ui'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import '@vue-flow/minimap/dist/style.css'

import { getOrgTree } from '../../api/graph'
import { listOrgs } from '../../api/orgs'
import { useAuthStore } from '../../stores/auth'
import { applyDagreLayout } from './useGraphLayout'
import UserNode from './components/nodes/UserNode.vue'
import OrgNode from './components/nodes/OrgNode.vue'
import DeptNode from './components/nodes/DeptNode.vue'

const nodeTypes = {
  user: markRaw(UserNode),
  organization: markRaw(OrgNode),
  department: markRaw(DeptNode),
} as any

const authStore = useAuthStore()
const nodes = ref<Node[]>([])
const edges = ref<Edge[]>([])
const loading = ref(false)
const includeUsers = ref(true)
const selectedNode = ref<Node | null>(null)
const drawerVisible = ref(false)

// Org selector (for superadmin or users without org_id)
const showOrgSelector = computed(
  () => authStore.user?.type === 'superadmin' || !authStore.user?.org_id,
)
const orgOptions = ref<{ label: string; value: string }[]>([])
const selectedOrgId = ref<string | null>(null)

async function initOrgOptions() {
  if (!showOrgSelector.value) return
  try {
    const orgs = await listOrgs()
    orgOptions.value = orgs.map((o) => ({ label: o.name, value: o.id }))
    const firstOrg = orgOptions.value[0]
    if (firstOrg && !selectedOrgId.value) {
      selectedOrgId.value = firstOrg.value
    }
  } catch {
    // ignore
  }
}

async function loadData() {
  loading.value = true
  try {
    const params: { include_users: boolean; org_id?: string } = {
      include_users: includeUsers.value,
    }
    if (showOrgSelector.value && selectedOrgId.value) {
      params.org_id = selectedOrgId.value
    }
    const resp = await getOrgTree(params)

    const rawNodes: Node[] = resp.nodes.map((n) => ({
      id: n.id,
      type: n.type,
      position: { x: 0, y: 0 },
      data: { label: n.label, ...n.data },
    }))

    const rawEdges: Edge[] = resp.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      style: e.type === 'member' ? { stroke: '#4098FC', strokeDasharray: '4 2' } : { stroke: '#34495E' },
      data: { relType: e.type },
    }))

    const layout = applyDagreLayout(rawNodes, rawEdges, {
      direction: 'TB',
      ranksep: 100,
      nodesep: 30,
    })
    nodes.value = layout.nodes
    edges.value = layout.edges
  } finally {
    loading.value = false
  }
}

function onNodeClick({ node }: { node: Node }) {
  selectedNode.value = node
  drawerVisible.value = true
}

onMounted(async () => {
  await initOrgOptions()
  loadData()
})
</script>

<template>
  <div class="graph-page">
    <div class="graph-toolbar">
      <NSpace align="center">
        <NSelect
          v-if="showOrgSelector"
          v-model:value="selectedOrgId"
          :options="orgOptions"
          size="small"
          placeholder="选择组织"
          style="width: 180px"
          @update:value="loadData"
        />
        <NSpace align="center" :size="4">
          <span style="font-size: 13px; color: #666">显示人员</span>
          <NSwitch v-model:value="includeUsers" size="small" @update:value="loadData" />
        </NSpace>
        <NButton size="small" @click="loadData()" :loading="loading">刷新</NButton>
      </NSpace>
    </div>

    <div class="graph-container">
      <NSpin :show="loading" description="加载中...">
        <NEmpty v-if="!loading && nodes.length === 0" description="暂无组织数据" style="padding: 100px 0" />
        <VueFlow
          v-else
          :nodes="nodes"
          :edges="edges"
          :node-types="nodeTypes"
          :default-viewport="{ zoom: 0.85, x: 50, y: 50 }"
          :min-zoom="0.2"
          :max-zoom="2"
          fit-view-on-init
          @node-click="onNodeClick"
        >
          <Background />
          <Controls />
          <MiniMap />
        </VueFlow>
      </NSpin>
    </div>

    <NDrawer v-model:show="drawerVisible" :width="360" placement="right">
      <NDrawerContent :title="selectedNode?.data?.label || '详情'">
        <NDescriptions v-if="selectedNode" label-placement="left" :column="1" bordered size="small">
          <NDescriptionsItem label="ID">
            <code style="font-size: 11px">{{ selectedNode.id }}</code>
          </NDescriptionsItem>
          <NDescriptionsItem label="类型">
            <NTag size="small">{{ selectedNode.type }}</NTag>
          </NDescriptionsItem>
          <template v-for="(val, key) in selectedNode.data" :key="key">
            <NDescriptionsItem v-if="key !== 'label'" :label="String(key)">
              {{ val ?? '-' }}
            </NDescriptionsItem>
          </template>
        </NDescriptions>
      </NDrawerContent>
    </NDrawer>
  </div>
</template>

<style scoped>
.graph-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.graph-toolbar {
  padding: 12px 20px;
  border-bottom: 1px solid #f0f0f0;
  background: #fff;
}
.graph-container {
  flex: 1;
  position: relative;
  min-height: 0;
}
.graph-container :deep(.n-spin-container),
.graph-container :deep(.n-spin-content) {
  height: 100%;
}
.graph-container :deep(.vue-flow) {
  width: 100%;
  height: 100%;
}
</style>
