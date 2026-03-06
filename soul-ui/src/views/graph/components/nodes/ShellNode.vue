<script setup lang="ts">
import { Handle, Position } from '@vue-flow/core'

defineProps<{
  data: { label: string; shell_type?: string; deploy_status?: string; bridge_connected?: boolean }
}>()

function statusColor(status?: string) {
  if (!status) return '#8c8c8c'
  if (status === 'running') return '#2ECC71'
  if (status === 'pending') return '#F39C12'
  if (status === 'failed') return '#E74C3C'
  return '#8c8c8c'
}
</script>

<template>
  <div class="graph-node shell-node">
    <div class="node-icon">🖥️</div>
    <div class="node-body">
      <div class="node-label">{{ data.label }}</div>
      <div class="node-meta">
        <span
          class="status-dot"
          :style="{ background: statusColor(data.deploy_status) }"
        />
        {{ data.deploy_status || data.shell_type || 'shell' }}
      </div>
    </div>
    <Handle type="source" :position="Position.Bottom" />
    <Handle type="target" :position="Position.Top" />
  </div>
</template>

<style scoped>
.graph-node {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border-radius: 8px;
  background: #fff;
  border: 2px solid #e5e7eb;
  min-width: 120px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
  transition: border-color 0.2s, box-shadow 0.2s;
}
.graph-node:hover {
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}
.shell-node { border-color: #2ECC71; }
.node-icon { font-size: 1.4rem; }
.node-body { flex: 1; min-width: 0; }
.node-label { font-size: 13px; font-weight: 600; color: #1a1a1a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.node-meta { font-size: 11px; color: #8c8c8c; display: flex; align-items: center; gap: 4px; }
.status-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
</style>
