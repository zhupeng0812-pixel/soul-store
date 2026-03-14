<script setup lang="ts">
import { ref, onMounted, watch, markRaw } from 'vue'
import { VueFlow, type Node, type Edge } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import { NButton, NSpace, NSelect, NSpin, NEmpty, NDrawer, NDrawerContent, NDescriptions, NDescriptionsItem, NTag } from 'naive-ui'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import '@vue-flow/minimap/dist/style.css'

import { getTopology } from '../../api/graph'
import { applyDagreLayout } from './useGraphLayout'
import UserNode from './components/nodes/UserNode.vue'
import SoulNode from './components/nodes/SoulNode.vue'
import ShellNode from './components/nodes/ShellNode.vue'
import OpenclawNode from './components/nodes/OpenclawNode.vue'
import EcsNode from './components/nodes/EcsNode.vue'

const nodeTypes = {
  user: markRaw(UserNode),
  soul: markRaw(SoulNode),
  shell: markRaw(ShellNode),
  openclaw: markRaw(OpenclawNode),
  ecs: markRaw(EcsNode),
} as any

type FlowNode = Node & { hidden?: boolean }
type FlowEdge = Edge & { hidden?: boolean }

const nodes = ref<FlowNode[]>([])
const edges = ref<FlowEdge[]>([])
const loading = ref(false)
const selectedNode = ref<FlowNode | null>(null)
const drawerVisible = ref(false)

// Filter
const filterType = ref<string | null>(null)
const typeOptions = [
  { label: '全部', value: '' },
  { label: '用户', value: 'user' },
  { label: '灵魂', value: 'soul' },
  { label: '壳', value: 'shell' },
  { label: 'OpenClaw', value: 'openclaw' },
  { label: 'ECS', value: 'ecs' },
]

function applyFilter() {
  if (!filterType.value) {
    for (const node of nodes.value) {
      node.hidden = false
    }
    for (const edge of edges.value) {
      edge.hidden = false
    }
    return
  }

  for (const node of nodes.value) {
    node.hidden = node.type !== filterType.value
  }
  const visibleIds = new Set<string>()
  for (const node of nodes.value) {
    if (!node.hidden) {
      visibleIds.add(node.id)
    }
  }
  for (const edge of edges.value) {
    edge.hidden = !visibleIds.has(edge.source) || !visibleIds.has(edge.target)
  }
}

function edgeStyle(edge: Edge) {
  const type = (edge as any).data?.relType
  if (type === 'possesses') return { stroke: '#9B59B6', strokeDasharray: '5 3' }
  if (type === 'runs_on') return { stroke: '#E67E22' }
  if (type === 'owns') return { stroke: '#4098FC' }
  return { stroke: '#8c8c8c' }
}

async function loadData(centerType?: string, centerId?: string) {
  loading.value = true
  try {
    const params: Record<string, string> = {}
    if (centerType && centerId) {
      params.center_type = centerType
      params.center_id = centerId
    }
    const resp = await getTopology(params)

    const rawNodes: FlowNode[] = resp.nodes.map((n) => ({
      id: n.id,
      type: n.type,
      position: { x: 0, y: 0 },
      data: { label: n.label, ...n.data },
    }))

    const rawEdges: FlowEdge[] = resp.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      animated: e.type === 'possesses',
      style: edgeStyle({ ...e, data: { relType: e.type } } as any),
      data: { relType: e.type },
    }))

    const layout = applyDagreLayout(rawNodes, rawEdges, { direction: 'TB' })
    nodes.value = layout.nodes
    edges.value = layout.edges
    applyFilter()
  } finally {
    loading.value = false
  }
}

function onNodeClick({ node }: { node: FlowNode }) {
  selectedNode.value = node
  drawerVisible.value = true
}

function onNodeDoubleClick({ node }: { node: FlowNode }) {
  // Focus mode: reload centered on this node
  const [type = ''] = node.id.split('-')
  if (!type) return
  const id = node.id.substring(type.length + 1)
  loadData(type, id)
}

function resetView() {
  filterType.value = null
  loadData()
}

watch(filterType, () => applyFilter())

onMounted(() => loadData())
</script>

<template>
  <div class="graph-page">
    <div class="graph-toolbar">
      <NSpace align="center">
        <NSelect
          v-model:value="filterType"
          :options="typeOptions"
          size="small"
          placeholder="筛选类型"
          clearable
          style="width: 130px"
        />
        <NButton size="small" @click="resetView">重置</NButton>
        <NButton size="small" @click="loadData()" :loading="loading">刷新</NButton>
      </NSpace>
    </div>

    <div class="graph-container">
      <NSpin :show="loading" description="加载中...">
        <NEmpty v-if="!loading && nodes.length === 0" description="暂无数据" style="padding: 100px 0" />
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
          @node-double-click="onNodeDoubleClick"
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
            <NTag size="small" :type="selectedNode.type === 'ecs' ? 'warning' : selectedNode.type === 'soul' ? 'info' : 'success'">
              {{ selectedNode.type }}
            </NTag>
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
