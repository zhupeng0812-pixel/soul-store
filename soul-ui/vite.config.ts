import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiProxyTarget = env.VITE_API_PROXY_TARGET?.trim() || 'http://127.0.0.1:8000'

  return {
    plugins: [vue()],
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      host: '127.0.0.1',
      port: 7174,
      strictPort: true,
      proxy: {
        '/api': {
          target: apiProxyTarget,
          changeOrigin: true,
        },
      },
    },
    build: {
      rollupOptions: {
        output: {
          manualChunks: {
            // UI 库单独打包
            'vendor-ui': ['naive-ui', 'vue', 'vue-router', 'pinia'],
            // Markdown 渲染相关
            'vendor-md': ['marked', 'marked-highlight', 'highlight.js'],
            // Axios 单独打包
            'vendor-http': ['axios'],
          },
        },
      },
      // 代码分割大小限制
      chunkSizeWarningLimit: 1000,
    },
  }
})
