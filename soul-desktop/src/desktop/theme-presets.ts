import type { GlobalThemeOverrides } from 'naive-ui'

export type DesktopThemeMode = 'system' | 'light' | 'dark'
export type DesktopResolvedThemeMode = 'light' | 'dark'
export type DesktopThemePreset = 'default' | 'ciqtek'

export interface DesktopThemeSettingsLike {
  theme?: string | null
  themePreset?: string | null
}

export interface DesktopThemePresetDefinition {
  value: DesktopThemePreset
  label: string
  eyebrow: string
  description: string
  swatches: [string, string, string]
  highlight: string
  logoSrc?: string
}

const sharedThemeShape: GlobalThemeOverrides = {
  common: {
    borderRadius: '12px',
    borderRadiusSmall: '10px',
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

const defaultThemeOverrides: Record<DesktopResolvedThemeMode, GlobalThemeOverrides> = {
  light: {
    ...sharedThemeShape,
    common: {
      ...sharedThemeShape.common,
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
        '"Aptos", "Segoe UI Variable Text", "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif',
    },
  },
  dark: {
    ...sharedThemeShape,
    common: {
      ...sharedThemeShape.common,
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
        '"Aptos", "Segoe UI Variable Text", "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif',
    },
  },
}

const ciqtekThemeOverrides: Record<DesktopResolvedThemeMode, GlobalThemeOverrides> = {
  light: {
    ...sharedThemeShape,
    common: {
      ...sharedThemeShape.common,
      primaryColor: '#0068b7',
      primaryColorHover: '#1b86d8',
      primaryColorPressed: '#004f8e',
      primaryColorSuppl: '#3399e6',
      infoColor: '#0068b7',
      successColor: '#0068b7',
      successColorHover: '#1b86d8',
      successColorPressed: '#004f8e',
      successColorSuppl: '#3399e6',
      textColorBase: '#10263c',
      bodyColor: '#f5f9fc',
      cardColor: '#ffffff',
      modalColor: '#ffffff',
      popoverColor: '#ffffff',
      fontFamily:
        '"Aptos Display", "Aptos", "Segoe UI Variable Text", "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif',
    },
  },
  dark: {
    ...sharedThemeShape,
    common: {
      ...sharedThemeShape.common,
      primaryColor: '#42a4ef',
      primaryColorHover: '#72bcf6',
      primaryColorPressed: '#1f83cf',
      primaryColorSuppl: '#72bcf6',
      infoColor: '#42a4ef',
      successColor: '#42a4ef',
      successColorHover: '#72bcf6',
      successColorPressed: '#1f83cf',
      successColorSuppl: '#72bcf6',
      textColorBase: '#edf5fd',
      bodyColor: '#08121d',
      cardColor: '#0d1826',
      modalColor: '#0d1826',
      popoverColor: '#0d1826',
      fontFamily:
        '"Aptos Display", "Aptos", "Segoe UI Variable Text", "SF Pro Text", "PingFang SC", "Microsoft YaHei UI", sans-serif',
    },
  },
}

export const ciqtekThemeAssets = {
  horizontalLogo: new URL('../assets/themes/ciqtek/ciqtek-logo-horizontal.png', import.meta.url).href,
  stackedLogo: new URL('../assets/themes/ciqtek/ciqtek-logo-stacked.png', import.meta.url).href,
}

export const desktopThemeModeOptions: Array<{ label: string; value: DesktopThemeMode }> = [
  { label: '跟随系统', value: 'system' },
  { label: '浅色', value: 'light' },
  { label: '深色', value: 'dark' },
]

export const desktopThemePresetOptions: DesktopThemePresetDefinition[] = [
  {
    value: 'default',
    label: 'Soul 默认',
    eyebrow: 'Default',
    description: '保留当前的绿色玻璃质感和通用工作台氛围。',
    swatches: ['#189b57', '#eef3ee', '#102018'],
    highlight: '#18a058',
  },
  {
    value: 'ciqtek',
    label: 'CIQTEK / 国仪量子',
    eyebrow: 'Brand',
    description: '精密仪器蓝、实验室冷白和工程化层次，更贴近国仪量子品牌语气。',
    swatches: ['#0068b7', '#f4f8fc', '#0d2236'],
    highlight: '#0068b7',
    logoSrc: ciqtekThemeAssets.horizontalLogo,
  },
]

export function normalizeDesktopThemeMode(value: unknown): DesktopThemeMode {
  return value === 'light' || value === 'dark' || value === 'system' ? value : 'system'
}

export function normalizeDesktopThemePreset(value: unknown): DesktopThemePreset {
  return value === 'ciqtek' ? 'ciqtek' : 'default'
}

export function resolveDesktopThemeMode(
  settings: DesktopThemeSettingsLike | null | undefined,
  prefersDark: boolean,
): DesktopResolvedThemeMode {
  const mode = normalizeDesktopThemeMode(settings?.theme)
  if (mode === 'system') {
    return prefersDark ? 'dark' : 'light'
  }
  return mode
}

export function normalizeDesktopThemeSettings<T extends DesktopThemeSettingsLike>(
  settings: T | null | undefined,
): (T & { theme: DesktopThemeMode; themePreset: DesktopThemePreset }) | null {
  if (!settings) return null
  return {
    ...settings,
    theme: normalizeDesktopThemeMode(settings.theme),
    themePreset: normalizeDesktopThemePreset(settings.themePreset),
  }
}

export function getDesktopThemeOverrides(
  preset: DesktopThemePreset,
  mode: DesktopResolvedThemeMode,
): GlobalThemeOverrides {
  return (preset === 'ciqtek' ? ciqtekThemeOverrides : defaultThemeOverrides)[mode]
}
