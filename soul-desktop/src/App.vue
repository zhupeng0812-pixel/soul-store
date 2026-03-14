<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  NConfigProvider,
  NDialogProvider,
  NMessageProvider,
  darkTheme,
} from 'naive-ui'
import { desktopApi } from './desktop/api/desktop'
import { desktopFoundationCommands } from './desktop/commands/default-commands'
import { provideDesktopCommandService } from './desktop/commands/use-desktop-commands'
import {
  getDesktopThemeOverrides,
  normalizeDesktopThemePreset,
  normalizeDesktopThemeSettings,
  resolveDesktopThemeMode,
} from './desktop/theme-presets'
import DesktopCommandPalette from './desktop/components/DesktopCommandPalette.vue'
import type { DesktopSettings } from './desktop/types'

type DesktopThemeSettings = DesktopSettings & {
  themePreset?: string
}

const settings = ref<DesktopThemeSettings | null>(null)
const prefersDark = ref(false)
let mediaQuery: MediaQueryList | null = null
const desktopCommands = provideDesktopCommandService()
const unregisterDesktopFoundationCommands = desktopCommands.registerCommands(desktopFoundationCommands)

const normalizedSettings = computed(() => normalizeDesktopThemeSettings(settings.value))
const resolvedTheme = computed<'light' | 'dark'>(() =>
  resolveDesktopThemeMode(normalizedSettings.value, prefersDark.value),
)
const themePreset = computed(() => normalizeDesktopThemePreset(normalizedSettings.value?.themePreset))
const naiveTheme = computed(() => (resolvedTheme.value === 'dark' ? darkTheme : null))
const themeOverrides = computed(() =>
  getDesktopThemeOverrides(themePreset.value, resolvedTheme.value),
)

function handleSystemThemeChange(event: MediaQueryListEvent) {
  prefersDark.value = event.matches
}

function handleSettingsUpdated(event: Event) {
  const nextSettings = (event as CustomEvent<DesktopThemeSettings | null>).detail
  if (nextSettings) {
    settings.value = normalizeDesktopThemeSettings(nextSettings)
  }
}

async function loadSettings() {
  settings.value = normalizeDesktopThemeSettings(await desktopApi.settings.get())
}

watch(
  [resolvedTheme, themePreset],
  ([themeName, presetName]) => {
    document.documentElement.dataset.desktopTheme = themeName
    document.documentElement.dataset.desktopThemePreset = presetName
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
