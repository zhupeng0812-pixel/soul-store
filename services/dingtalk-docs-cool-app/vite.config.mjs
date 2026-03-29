import { resolve } from 'node:path'
import { defineConfig } from 'vite'

export default defineConfig({
  base: './',
  build: {
    assetsInlineLimit: 0,
    rollupOptions: {
      input: {
        scriptFunctionsEntry: resolve(import.meta.dirname, 'src/script-functions-entry.mjs'),
        scriptService: resolve(import.meta.dirname, 'script-service.html'),
        view: resolve(import.meta.dirname, 'view.html'),
      },
    },
  },
})
