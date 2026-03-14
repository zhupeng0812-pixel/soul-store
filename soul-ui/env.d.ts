/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_INTRODUCE_SIGNUP_URL?: string
  readonly VITE_INTRODUCE_SIGNUP_LABEL?: string
  readonly VITE_INTRODUCE_SIGNUP_HINT?: string
  readonly VITE_INTRODUCE_SUPPORTS_DINGTALK?: string
  readonly VITE_INTRODUCE_DESKTOP_WINDOWS_URL?: string
  readonly VITE_INTRODUCE_DESKTOP_WINDOWS_STATUS?: string
  readonly VITE_INTRODUCE_DESKTOP_MACOS_URL?: string
  readonly VITE_INTRODUCE_DESKTOP_MACOS_STATUS?: string
  readonly VITE_INTRODUCE_MOBILE_IOS_URL?: string
  readonly VITE_INTRODUCE_MOBILE_IOS_STATUS?: string
  readonly VITE_INTRODUCE_MOBILE_ANDROID_URL?: string
  readonly VITE_INTRODUCE_MOBILE_ANDROID_STATUS?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
