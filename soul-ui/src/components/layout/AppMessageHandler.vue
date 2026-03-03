<script setup lang="ts">
import { useMessage } from 'naive-ui'
import { onApiError } from '../../api/client'

const message = useMessage()

// API 错误提示
onApiError((msg: string) => {
  message.error(msg)
})
</script>

<template>
  <!-- 这是一个逻辑组件，不需要渲染任何内容 -->
</template>
