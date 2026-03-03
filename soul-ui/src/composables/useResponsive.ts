import { ref, computed, onMounted, onUnmounted } from 'vue'

// 断点定义 (与 TailwindCSS 默认断点一致)
const breakpoints = {
  sm: 640,
  md: 768,
  lg: 1024,
  xl: 1280,
  '2xl': 1536,
}

export function useResponsive() {
  const width = ref(window.innerWidth)
  const height = ref(window.innerHeight)

  const update = () => {
    width.value = window.innerWidth
    height.value = window.innerHeight
  }

  onMounted(() => {
    window.addEventListener('resize', update)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', update)
  })

  // 响应式断点计算
  const isMobile = computed(() => width.value < breakpoints.md)
  const isTablet = computed(() => width.value >= breakpoints.md && width.value < breakpoints.lg)
  const isDesktop = computed(() => width.value >= breakpoints.lg && width.value < breakpoints.xl)
  const isWide = computed(() => width.value >= breakpoints.xl)

  // 用于侧边栏折叠的断点 (< 1280px)
  const isNarrowScreen = computed(() => width.value < breakpoints.xl)

  // 网格列数计算
  const gridCols = computed(() => {
    if (width.value >= breakpoints.xl) return 4
    if (width.value >= breakpoints.lg) return 3
    if (width.value >= breakpoints.md) return 2
    return 1
  })

  return {
    width,
    height,
    isMobile,
    isTablet,
    isDesktop,
    isWide,
    isNarrowScreen,
    gridCols,
    breakpoints,
  }
}
