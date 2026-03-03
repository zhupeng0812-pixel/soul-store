<script setup lang="ts">
import { computed } from 'vue'

interface Props {
  // 骨架屏类型
  type?: 'card' | 'text' | 'title' | 'avatar' | 'button' | 'image' | 'custom'
  // 宽度
  width?: string | number
  // 高度
  height?: string | number
  // 是否显示动画
  animated?: boolean
  // 圆角大小
  round?: boolean
  // 自定义类名
  class?: string
}

const props = withDefaults(defineProps<Props>(), {
  type: 'text',
  animated: true,
  round: false,
})

const style = computed(() => {
  const s: Record<string, string> = {}
  if (props.width) {
    s.width = typeof props.width === 'number' ? `${props.width}px` : props.width
  }
  if (props.height) {
    s.height = typeof props.height === 'number' ? `${props.height}px` : props.height
  }
  return s
})

const className = computed(() => {
  const classes = ['skeleton', `skeleton--${props.type}`]
  if (props.animated) classes.push('skeleton--animated')
  if (props.round) classes.push('skeleton--round')
  if (props.class) classes.push(props.class)
  return classes.join(' ')
})
</script>

<template>
  <div :class="className" :style="style">
    <slot />
  </div>
</template>

<style scoped>
.skeleton {
  background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
  background-size: 200% 100%;
  border-radius: 4px;
}

.skeleton--animated {
  animation: shimmer 1.5s infinite;
}

.skeleton--round {
  border-radius: 50%;
}

.skeleton--card {
  border-radius: 8px;
  min-height: 120px;
}

.skeleton--title {
  height: 24px;
  width: 40%;
  border-radius: 4px;
}

.skeleton--text {
  height: 16px;
  width: 100%;
  border-radius: 4px;
}

.skeleton--avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
}

.skeleton--button {
  height: 32px;
  width: 80px;
  border-radius: 6px;
}

.skeleton--image {
  border-radius: 8px;
  min-height: 200px;
}

@keyframes shimmer {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}
</style>
