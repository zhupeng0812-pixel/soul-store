<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NConfigProvider,
  NDialogProvider,
  NMessageProvider,
  darkTheme,
  type GlobalThemeOverrides,
} from 'naive-ui'
import { desktopApi } from './desktop/api/desktop'
import { desktopFoundationCommands } from './desktop/commands/default-commands'
import { provideDesktopCommandService } from './desktop/commands/use-desktop-commands'
import DesktopCommandPalette from './desktop/components/DesktopCommandPalette.vue'
import type { DesktopSettings } from './desktop/types'

const lightThemeOverrides: GlobalThemeOverrides = {
  common: {
    borderRadius: '12px',
    borderRadiusSmall: '10px',
    primaryColor: '#18a058',
    primaryColorHover: '#36ad6a',
    primaryColorPressed: '#0c7a43',
    primaryColorSuppl: '#36ad6a',
    textColorBase: '#111827',
    bodyColor: '#ffffff',
    cardColor: '#ffffff',
    modalColor: '#ffffff',
    popoverColor: '#ffffff',
    fontFamily:
      'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif',
  },
  Button: {
    heightMedium: '36px',
    heightSmall: '30px',
    borderRadiusMedium: '12px',
    borderRadiusSmall: '10px',
    fontWeight: '600',
  },
  Input: {
    borderRadius: '12px',
  },
  Card: {
    borderRadius: '18px',
  },
}

const darkThemeOverrides: GlobalThemeOverrides = {
  common: {
    borderRadius: '12px',
    borderRadiusSmall: '10px',
    primaryColor: '#34d399',
    primaryColorHover: '#6ee7b7',
    primaryColorPressed: '#10b981',
    primaryColorSuppl: '#6ee7b7',
    textColorBase: '#f8fafc',
    bodyColor: '#101826',
    cardColor: '#111a27',
    modalColor: '#111a27',
    popoverColor: '#111a27',
    fontFamily:
      'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif',
  },
  Button: {
    heightMedium: '36px',
    heightSmall: '30px',
    borderRadiusMedium: '12px',
    borderRadiusSmall: '10px',
    fontWeight: '600',
  },
  Input: {
    borderRadius: '12px',
  },
  Card: {
    borderRadius: '18px',
  },
}

const settings = ref<DesktopSettings | null>(null)
const prefersDark = ref(false)
let mediaQuery: MediaQueryList | null = null
const desktopCommands = provideDesktopCommandService()
const unregisterDesktopFoundationCommands = desktopCommands.registerCommands(desktopFoundationCommands)

const resolvedTheme = computed<'light' | 'dark'>(() => {
  const selectedTheme = settings.value?.theme || 'system'
  if (selectedTheme === 'dark') return 'dark'
  if (selectedTheme === 'light') return 'light'
  return prefersDark.value ? 'dark' : 'light'
})

const naiveTheme = computed(() => (resolvedTheme.value === 'dark' ? darkTheme : null))
const themeOverrides = computed(() =>
  resolvedTheme.value === 'dark' ? darkThemeOverrides : lightThemeOverrides,
)

function handleSystemThemeChange(event: MediaQueryListEvent) {
  prefersDark.value = event.matches
}

function handleSettingsUpdated(event: Event) {
  const nextSettings = (event as CustomEvent<DesktopSettings | null>).detail
  if (nextSettings) {
    settings.value = nextSettings
  }
}

async function loadSettings() {
  settings.value = await desktopApi.settings.get()
}

watch(
  resolvedTheme,
  (themeName) => {
    document.documentElement.dataset.desktopTheme = themeName
    document.documentElement.style.colorScheme = themeName
  },
  { immediate: true },
)

onMounted(() => {
  mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
  prefersDark.value = mediaQuery.matches
  mediaQuery.addEventListener('change', handleSystemThemeChange)
  window.addEventListener('desktop:settings-updated', handleSettingsUpdated)
  loadSettings().catch(() => {})
})

onBeforeUnmount(() => {
  mediaQuery?.removeEventListener('change', handleSystemThemeChange)
  window.removeEventListener('desktop:settings-updated', handleSettingsUpdated)
  unregisterDesktopFoundationCommands()
})
</script>

<template>
  <NConfigProvider :theme="naiveTheme" :theme-overrides="themeOverrides">
    <NMessageProvider>
      <NDialogProvider>
        <DesktopCommandPalette />
        <router-view />
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>
