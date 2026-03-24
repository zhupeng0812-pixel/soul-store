import type { DesktopBridge } from './src/desktop/types'

/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>
  export default component
}

declare global {
  interface Window {
    desktop?: DesktopBridge
  }

  interface HTMLElementTagNameMap {
    webview: HTMLElement
  }
}

declare module 'vue' {
  export interface GlobalComponents {
    webview: any
  }
}

export {}
