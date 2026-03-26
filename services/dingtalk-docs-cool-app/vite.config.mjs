import { resolve } from 'node:path'
import { defineConfig } from 'vite'

export default defineConfig({
  base: './',
  build: {
    rollupOptions: {
      input: {
        scriptService: resolve(import.meta.dirname, 'script-service.html'),
        view: resolve(import.meta.dirname, 'view.html'),
      },
    },
  },
})
