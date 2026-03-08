<script setup lang="ts">
import { NConfigProvider, NDialogProvider, NMessageProvider } from 'naive-ui'

const themeOverrides = {
  common: {
    borderRadius: '16px',
    borderRadiusSmall: '12px',
    borderRadiusMedium: '16px',
    borderRadiusLarge: '20px',
    primaryColor: '#1d2630',
    primaryColorHover: '#273444',
    primaryColorPressed: '#111a24',
    textColorBase: '#191613',
    bodyColor: '#fffdf9',
    cardColor: '#fffdf9',
    modalColor: '#fffdf9',
    popoverColor: '#fffdf9',
    fontFamily: '"Avenir Next", "SF Pro Display", "IBM Plex Sans", "PingFang SC", sans-serif',
  },
  Button: {
    heightMedium: '36px',
    heightSmall: '30px',
    borderRadiusMedium: '14px',
    borderRadiusSmall: '12px',
    fontWeight: '600',
  },
  Input: {
    borderRadius: '14px',
  },
  Card: {
    borderRadius: '24px',
  },
}
</script>

<template>
  <NConfigProvider :theme-overrides="themeOverrides">
    <NMessageProvider>
      <NDialogProvider>
        <router-view />
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>
