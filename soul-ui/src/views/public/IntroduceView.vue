<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { getPublicClientDownloadCatalog } from '../../api/clientReleases'
import { resolveApiUrl } from '../../api/client'
import { useAuthStore } from '../../stores/auth'
import { formatDate } from '../../utils/format'
import { getDefaultHomePath } from '../../utils/permission'
import {
  introduceAbout,
  introduceAccess,
  introduceDownloads,
  introduceFooter,
  introduceHero,
  introduceLoginAction,
  introduceMeta,
  introduceNavLinks,
  introducePersonas,
  introduceSignupAction,
  introduceStatusLabels,
  introduceValueCards,
  type IntroduceActionLink,
  type IntroduceDownloadItem,
  type IntroduceDownloadStatus,
} from '../../config/introduce'
import type { PublicClientDownloadCatalogResponse, PublicClientDownloadItemResponse } from '../../types'

const router = useRouter()
const auth = useAuthStore()
const preferredDevice = ref<IntroduceDownloadItem['id'] | null>(null)
const restoreMetaCallbacks: Array<() => void> = []
const THEME_STORAGE_KEY = 'soul_ui_introduce_theme'
const theme = ref<'light' | 'dark'>('light')
const publicDownloads = ref<PublicClientDownloadCatalogResponse | null>(null)

const isLoggedIn = computed(() => auth.isLoggedIn)
const themeToggleLabel = computed(() => (theme.value === 'dark' ? '亮色模式' : '暗色模式'))
const themeToggleSymbol = computed(() => (theme.value === 'dark' ? '☀' : '☾'))

const workspaceAction = computed<IntroduceActionLink>(() => ({
  label: '进入工作台',
  href: auth.user ? getDefaultHomePath(auth.user) : '/',
  kind: 'internal',
  note: '返回当前账号的默认入口。',
}))

const downloadAnchorAction: IntroduceActionLink = {
  label: '下载客户端',
  href: '#download',
  kind: 'internal',
  note: '查看桌面端和移动端下载入口。',
}

const primaryAction = computed(() => (isLoggedIn.value ? workspaceAction.value : introduceLoginAction))

const desktopDownloads = computed(() =>
  prioritizeDownloads(resolveDownloadItems('desktop', introduceDownloads.desktop.items), preferredDevice.value),
)
const mobileDownloads = computed(() =>
  prioritizeDownloads(resolveDownloadItems('mobile', introduceDownloads.mobile.items), preferredDevice.value),
)
const desktopAvailabilitySummary = computed(() => {
  const items = desktopDownloads.value
  const availableCount = items.filter((item) => item.status !== 'coming_soon').length
  if (availableCount === items.length) return 'Windows 与 macOS 已分平台开放，可直接按设备下载。'
  if (availableCount > 0) return `当前已有 ${availableCount}/${items.length} 个桌面平台可获取，另一端会在发布后直接补齐。`
  return '桌面端按平台独立发布，包一上线就会在这里直接出现。'
})
const mobileAvailabilitySummary = computed(() => {
  const items = mobileDownloads.value
  const availableCount = items.filter((item) => item.status !== 'coming_soon').length
  if (availableCount === items.length) return '移动端入口已经就绪，可按设备继续处理任务。'
  if (availableCount > 0) return `当前已有 ${availableCount}/${items.length} 个移动端入口可用。`
  return '移动端入口正在准备中，开放后会在这里显示。'
})

function getDownloadPlatformEyebrow(id: IntroduceDownloadItem['id']) {
  if (id === 'windows') return 'Desktop / Windows'
  if (id === 'macos') return 'Desktop / macOS'
  if (id === 'ios') return 'Mobile / iOS'
  return 'Mobile / Android'
}

function getDownloadPlatformMark(id: IntroduceDownloadItem['id']) {
  if (id === 'windows') return '⊞'
  if (id === 'macos') return '◎'
  if (id === 'ios') return '◌'
  return '△'
}

function getDownloadChannelLabel(channel: IntroduceDownloadItem['channel']) {
  if (channel === 'stable') return '稳定通道'
  if (channel === 'beta') return '测试通道'
  if (channel === 'internal') return '内部通道'
  return '平台入口'
}

function prioritizeDownloads(items: IntroduceDownloadItem[], preferred: IntroduceDownloadItem['id'] | null) {
  return [...items].sort((a, b) => Number(b.id === preferred) - Number(a.id === preferred))
}

function detectPreferredDevice(): IntroduceDownloadItem['id'] | null {
  if (typeof navigator === 'undefined') return null
  const ua = navigator.userAgent.toLowerCase()
  if (/iphone|ipad|ipod/.test(ua)) return 'ios'
  if (/android/.test(ua)) return 'android'
  if (/windows/.test(ua)) return 'windows'
  if (/macintosh|mac os x/.test(ua)) return 'macos'
  return null
}

function resolveDownloadItems(product: 'desktop' | 'mobile', fallbackItems: IntroduceDownloadItem[]) {
  const catalog = publicDownloads.value?.[product]
  if (!catalog) return fallbackItems
  return fallbackItems.map((item) => mergeDownloadItem(item, catalog[item.id]))
}

function mergeDownloadItem(
  fallbackItem: IntroduceDownloadItem,
  publicItem?: PublicClientDownloadItemResponse,
): IntroduceDownloadItem {
  if (!publicItem) return fallbackItem
  const resolvedHref = resolveApiUrl(publicItem.download_url) ?? null
  return {
    ...fallbackItem,
    title: publicItem.label || fallbackItem.title,
    status: publicItem.status,
    href: resolvedHref,
    kind: resolvedHref ? 'external' : fallbackItem.kind,
    note: publicItem.note || fallbackItem.note,
    version: publicItem.version,
    buildNumber: publicItem.build_number,
    publishedAt: publicItem.published_at,
    channel: publicItem.channel,
  }
}

async function loadPublicDownloads() {
  try {
    publicDownloads.value = await getPublicClientDownloadCatalog()
  } catch {
    publicDownloads.value = null
  }
}

function scrollToSection(hash: string) {
  if (typeof document === 'undefined') return
  const target = document.querySelector(hash)
  if (target instanceof HTMLElement) {
    target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

function emitCtaEvent(name: string, payload: Record<string, string>) {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new CustomEvent('soul-ui:introduce-cta', { detail: { name, ...payload } }))
  if (import.meta.env.DEV) {
    console.debug('[introduce-cta]', name, payload)
  }
}

function openAction(action: IntroduceActionLink, eventName: string) {
  emitCtaEvent(eventName, {
    label: action.label,
    href: action.href ?? '',
    auth_state: isLoggedIn.value ? 'logged_in' : 'anonymous',
  })

  if (!action.href) return

  if (action.kind === 'internal') {
    if (action.href.startsWith('#')) {
      scrollToSection(action.href)
      return
    }
    router.push(action.href)
    return
  }

  window.open(action.href, '_blank', 'noopener,noreferrer')
}

function getDownloadButtonLabel(status: IntroduceDownloadStatus) {
  if (status === 'ready') return '立即下载'
  if (status === 'beta') return '获取内测版'
  return '即将上线'
}

function isDownloadDisabled(item: IntroduceDownloadItem) {
  return !item.href || item.status === 'coming_soon'
}

function openDownload(item: IntroduceDownloadItem) {
  emitCtaEvent('download_click', {
    platform: item.id,
    status: item.status,
    href: item.href ?? '',
    version: item.version ?? '',
    channel: item.channel ?? '',
  })

  if (isDownloadDisabled(item) || !item.href) return

  if (item.kind === 'internal') {
    router.push(item.href)
    return
  }

  window.open(item.href, '_blank', 'noopener,noreferrer')
}

function upsertMeta(attribute: 'name' | 'property', key: string, content: string) {
  if (typeof document === 'undefined') return

  let meta = document.head.querySelector(`meta[${attribute}="${key}"]`) as HTMLMetaElement | null
  const existed = Boolean(meta)
  if (!meta) {
    meta = document.createElement('meta')
    meta.setAttribute(attribute, key)
    document.head.appendChild(meta)
  }
  const previous = meta.getAttribute('content')
  meta.setAttribute('content', content)

  restoreMetaCallbacks.push(() => {
    if (!meta) return
    if (!existed) {
      meta.remove()
      return
    }
    if (previous == null) {
      meta.removeAttribute('content')
    } else {
      meta.setAttribute('content', previous)
    }
  })
}

function resolveInitialTheme(): 'light' | 'dark' {
  if (typeof window === 'undefined') return 'light'
  const saved = window.localStorage?.getItem(THEME_STORAGE_KEY)
  if (saved === 'light' || saved === 'dark') return saved
  if (typeof window.matchMedia === 'function') {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  }
  return 'light'
}

function applyTheme(value: 'light' | 'dark') {
  if (typeof document !== 'undefined') {
    document.documentElement.style.colorScheme = value
  }
  if (typeof window !== 'undefined') {
    window.localStorage?.setItem(THEME_STORAGE_KEY, value)
  }
}

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark'
}

onMounted(() => {
  preferredDevice.value = detectPreferredDevice()
  theme.value = resolveInitialTheme()

  if (typeof document !== 'undefined') {
    const previousColorScheme = document.documentElement.style.colorScheme
    restoreMetaCallbacks.push(() => {
      document.documentElement.style.colorScheme = previousColorScheme
    })
  }

  if (typeof document !== 'undefined') {
    const previousTitle = document.title
    document.title = introduceMeta.title
    restoreMetaCallbacks.push(() => {
      document.title = previousTitle
    })
  }

  upsertMeta('name', 'description', introduceMeta.description)
  upsertMeta('property', 'og:title', introduceMeta.title)
  upsertMeta('property', 'og:description', introduceMeta.description)
  applyTheme(theme.value)
  void loadPublicDownloads()
})

onBeforeUnmount(() => {
  while (restoreMetaCallbacks.length > 0) {
    restoreMetaCallbacks.pop()?.()
  }
})

watch(theme, (value) => {
  applyTheme(value)
})
</script>

<template>
  <div id="top" class="introduce-page" :data-theme="theme">
    <div class="introduce-backdrop" aria-hidden="true">
      <div class="introduce-backdrop__stars"></div>
      <div class="introduce-backdrop__nebula"></div>
      <div class="introduce-backdrop__mesh"></div>
    </div>

    <header class="introduce-nav">
      <button type="button" class="introduce-brand" @click="scrollToSection('#top')">
        <img src="/favicon.svg" alt="" class="introduce-brand__mark" width="40" height="40" />
        <span class="introduce-brand__copy">
          <strong>SoulStore</strong>
          <span>项目介绍</span>
        </span>
      </button>

      <nav class="introduce-nav__links" aria-label="Introduce navigation">
        <button
          v-for="item in introduceNavLinks"
          :key="item.href"
          type="button"
          class="introduce-nav__link"
          @click="scrollToSection(item.href)"
        >
          {{ item.label }}
        </button>
      </nav>

      <div class="introduce-nav__actions">
        <button type="button" class="theme-toggle" @click="toggleTheme">
          <span class="theme-toggle__icon" aria-hidden="true">{{ themeToggleSymbol }}</span>
          <span>{{ themeToggleLabel }}</span>
        </button>
        <button type="button" class="app-button app-button--ghost" @click="openAction(downloadAnchorAction, 'nav_download_click')">
          下载客户端
        </button>
        <button type="button" class="app-button app-button--primary" @click="openAction(primaryAction, 'nav_primary_click')">
          {{ primaryAction.label }}
        </button>
      </div>
    </header>

    <main class="introduce-main">
      <section class="hero">
        <div class="hero__signal" aria-hidden="true">
          <span class="hero__signal-ring hero__signal-ring--outer"></span>
          <span class="hero__signal-ring hero__signal-ring--inner"></span>
          <img src="/favicon.svg" alt="" class="hero__signal-core" width="117" height="117" />
          <span class="hero__signal-node hero__signal-node--web">Web</span>
          <span class="hero__signal-node hero__signal-node--desktop">Desktop</span>
          <span class="hero__signal-node hero__signal-node--mobile">Mobile</span>
        </div>

        <span class="hero__eyebrow">{{ introduceHero.eyebrow }}</span>
        <h1 class="hero__title">{{ introduceHero.title }}</h1>

        <div class="hero__highlights">
          <span v-for="item in introduceHero.highlights" :key="item" class="tag-pill">
            {{ item }}
          </span>
        </div>

        <div class="hero__stats">
          <article v-for="stat in introduceHero.stats" :key="stat.label" class="hero__stat">
            <span class="hero__stat-label">{{ stat.label }}</span>
            <strong class="hero__stat-value">{{ stat.value }}</strong>
          </article>
        </div>
      </section>

      <section id="about" class="section section--story section--story--center">
        <div class="section__heading section__heading--center">
          <span class="section__eyebrow">项目介绍</span>
          <h2 class="section__title">{{ introduceAbout.title }}</h2>
        </div>

        <div class="story-grid">
          <p class="story-grid__subtle">{{ introduceAbout.secondary }}</p>
        </div>

        <ol class="journey">
          <li v-for="(step, index) in introduceAbout.steps" :key="step" class="journey__item">
            <span class="journey__index">0{{ index + 1 }}</span>
            <strong class="journey__title">{{ step }}</strong>
          </li>
        </ol>
      </section>

      <section id="value" class="section section--value section--value--center">
        <div class="section__heading section__heading--center">
          <span class="section__eyebrow">核心价值</span>
          <h2 class="section__title">更顺手，也更适合团队长期用</h2>
        </div>

        <div class="value-board">
          <ul class="value-stream">
            <li v-for="card in introduceValueCards" :key="card.title" class="value-stream__item">
              <div class="value-stream__content">
                <strong class="value-stream__title">{{ card.title }}</strong>
                <p class="value-stream__desc">{{ card.description }}</p>
              </div>
            </li>
          </ul>
        </div>
      </section>

      <section class="section section--duo section--duo--center">
        <article class="section-pane">
          <div class="section__heading section__heading--center">
            <span class="section__eyebrow">适用角色</span>
            <h2 class="section__title">适合需要持续协作的团队成员</h2>
          </div>
          <ul class="plain-list">
            <li v-for="persona in introducePersonas" :key="persona.title" class="plain-list__item">
              <strong class="plain-list__title">{{ persona.title }}</strong>
              <span class="plain-list__desc">{{ persona.description }}</span>
            </li>
          </ul>
        </article>
      </section>

      <section id="access" class="section section--access">
        <div class="section__heading section__heading--center">
          <span class="section__eyebrow">注册与登录</span>
          <h2 class="section__title">已有账号直接进，还没开通就走对应入口</h2>
          <p v-if="introduceAccess.dingtalkHint" class="section__subtle">{{ introduceAccess.dingtalkHint }}</p>
        </div>

        <div class="access-ribbon">
          <article class="access-ribbon__item">
            <span class="access-ribbon__label">已有账号</span>
            <h3 class="access-ribbon__title">{{ introduceAccess.login.title }}</h3>
            <p class="access-ribbon__desc">{{ introduceAccess.login.description }}</p>
            <button type="button" class="app-button app-button--primary" @click="openAction(primaryAction, 'access_login_click')">
              {{ primaryAction.label }}
            </button>
          </article>

          <article class="access-ribbon__item">
            <span class="access-ribbon__label">新用户</span>
            <h3 class="access-ribbon__title">{{ introduceAccess.signup.title }}</h3>
            <p class="access-ribbon__desc">{{ introduceAccess.signup.description }}</p>
            <button type="button" class="app-button app-button--secondary" @click="openAction(introduceSignupAction, 'access_signup_click')">
              {{ introduceSignupAction.label }}
            </button>
            <p class="access-ribbon__hint">{{ introduceSignupAction.note }}</p>
          </article>
        </div>
      </section>

      <section id="download" class="section section--download">
        <div class="section__heading section__heading--center">
          <span class="section__eyebrow">下载中心</span>
          <h2 class="section__title">浏览器直接进，需要时再下载客户端</h2>
          <p class="section__description">桌面端更适合高频共创，移动端适合随时查看和继续处理。</p>
        </div>

        <div class="download-board">
          <section class="download-group download-group--desktop">
            <div class="download-group__header download-group__header--stacked">
              <span class="download-group__kicker">Desktop</span>
              <h3 class="download-group__title">{{ introduceDownloads.desktop.title }}</h3>
              <p class="download-group__desc">{{ introduceDownloads.desktop.description }}</p>
              <p class="download-group__summary">{{ desktopAvailabilitySummary }}</p>
            </div>

            <div class="download-platform-grid">
              <article
                v-for="item in desktopDownloads"
                :key="item.id"
                class="download-platform-card"
                :class="[
                  `download-platform-card--${item.id}`,
                  { 'download-platform-card--preferred': item.id === preferredDevice },
                ]"
              >
                <div class="download-platform-card__head">
                  <span class="download-platform-card__eyebrow">{{ getDownloadPlatformEyebrow(item.id) }}</span>
                  <span class="download-platform-card__mark" aria-hidden="true">{{ getDownloadPlatformMark(item.id) }}</span>
                </div>

                <div class="download-platform-card__title-row">
                  <strong class="download-platform-card__title">{{ item.title }}</strong>
                  <span class="download-line__status" :data-status="item.status">
                    {{ introduceStatusLabels[item.status] }}
                  </span>
                </div>

                <p class="download-platform-card__desc">{{ item.description }}</p>
                <p v-if="item.version || item.publishedAt" class="download-line__meta">
                  <span v-if="item.version">版本 {{ item.version }}</span>
                  <span v-if="item.buildNumber != null"> · Build {{ item.buildNumber }}</span>
                  <span v-if="item.publishedAt"> · {{ formatDate(item.publishedAt) }}</span>
                </p>
                <p class="download-platform-card__note">{{ item.note }}</p>

                <div class="download-platform-card__footer">
                  <div class="download-platform-card__badges">
                    <span v-if="item.id === preferredDevice" class="download-platform-card__badge">当前设备</span>
                    <span class="download-platform-card__badge download-platform-card__badge--subtle">
                      {{ getDownloadChannelLabel(item.channel) }}
                    </span>
                  </div>

                  <button
                    type="button"
                    class="app-button app-button--secondary download-platform-card__button"
                    :disabled="isDownloadDisabled(item)"
                    @click="openDownload(item)"
                  >
                    {{ getDownloadButtonLabel(item.status) }}
                  </button>
                </div>
              </article>
            </div>
          </section>

          <section class="download-group">
            <div class="download-group__header">
              <h3 class="download-group__title">{{ introduceDownloads.mobile.title }}</h3>
              <p class="download-group__desc">{{ introduceDownloads.mobile.description }}</p>
              <p class="download-group__summary">{{ mobileAvailabilitySummary }}</p>
            </div>

            <div class="download-list">
              <article
                v-for="item in mobileDownloads"
                :key="item.id"
                class="download-line"
                :class="{ 'download-line--preferred': item.id === preferredDevice }"
              >
                <div class="download-line__main">
                  <div class="download-line__title-row">
                    <strong class="download-line__title">{{ item.title }}</strong>
                    <span class="download-line__status" :data-status="item.status">
                      {{ introduceStatusLabels[item.status] }}
                    </span>
                  </div>
                  <p class="download-line__desc">{{ item.description }}</p>
                  <p v-if="item.version || item.publishedAt" class="download-line__meta">
                    <span v-if="item.version">版本 {{ item.version }}</span>
                    <span v-if="item.buildNumber != null"> · Build {{ item.buildNumber }}</span>
                    <span v-if="item.publishedAt"> · {{ formatDate(item.publishedAt) }}</span>
                  </p>
                  <p class="download-line__note">{{ item.note }}</p>
                </div>

                <div class="download-line__aside">
                  <span v-if="item.id === preferredDevice" class="download-line__hint">当前设备</span>
                  <button
                    type="button"
                    class="app-button app-button--secondary download-line__button"
                    :disabled="isDownloadDisabled(item)"
                    @click="openDownload(item)"
                  >
                    {{ getDownloadButtonLabel(item.status) }}
                  </button>
                </div>
              </article>
            </div>
          </section>
        </div>
      </section>
    </main>

    <footer class="introduce-footer">
      <div class="introduce-footer__copy">
        <h2 class="introduce-footer__headline">{{ introduceFooter.headline }}</h2>
        <p class="introduce-footer__description">{{ introduceFooter.description }}</p>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.introduce-page {
  --intro-page-bg: #f3f8f3;
  --intro-page-bg-deep: #e9f3eb;
  --intro-surface: rgba(255, 255, 255, 0.58);
  --intro-surface-strong: rgba(255, 255, 255, 0.78);
  --intro-border: rgba(21, 101, 52, 0.14);
  --intro-text: #0d1b12;
  --intro-text-soft: #516456;
  --intro-text-faint: #78917c;
  --intro-accent: #15803d;
  --intro-accent-soft: rgba(22, 163, 74, 0.12);
  --intro-primary: #16a34a;
  --intro-primary-hover: #15803d;
  --intro-primary-soft: rgba(22, 163, 74, 0.14);
  --intro-hero-gradient: linear-gradient(135deg, #0d1b12 0%, #15803d 48%, #22c55e 100%);
  --intro-shadow: 0 30px 90px rgba(11, 34, 20, 0.12);
  height: 100%;
  min-height: 0;
  position: relative;
  overflow-x: hidden;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  background:
    linear-gradient(180deg, var(--intro-page-bg) 0%, var(--intro-page-bg-deep) 100%);
  color: var(--intro-text);
  font-family: "SF Pro Display", "PingFang SC", system-ui, sans-serif;
  transition: background-color 0.2s ease, color 0.2s ease;
}

.introduce-page[data-theme="dark"] {
  --intro-page-bg: #071109;
  --intro-page-bg-deep: #0b1810;
  --intro-surface: rgba(10, 24, 15, 0.56);
  --intro-surface-strong: rgba(13, 29, 18, 0.76);
  --intro-border: rgba(94, 234, 150, 0.14);
  --intro-text: #ecfff2;
  --intro-text-soft: #a5c8af;
  --intro-text-faint: #73927c;
  --intro-accent: #7cf2ad;
  --intro-accent-soft: rgba(74, 222, 128, 0.12);
  --intro-primary: #31d26d;
  --intro-primary-hover: #22b35a;
  --intro-primary-soft: rgba(49, 210, 109, 0.16);
  --intro-hero-gradient: linear-gradient(135deg, #f3fff6 0%, #9ff7bf 44%, #31d26d 100%);
  --intro-shadow: 0 32px 110px rgba(0, 0, 0, 0.34);
  background:
    linear-gradient(180deg, var(--intro-page-bg) 0%, var(--intro-page-bg-deep) 100%);
}

.introduce-nav,
.introduce-main,
.introduce-footer {
  width: min(1120px, calc(100% - 32px));
  margin: 0 auto;
}

.introduce-backdrop {
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 0;
}

.introduce-backdrop__stars,
.introduce-backdrop__nebula,
.introduce-backdrop__mesh {
  position: absolute;
  inset: 0;
}

.introduce-backdrop__stars {
  background-image:
    radial-gradient(1.5px 1.5px at 24px 30px, rgba(255, 255, 255, 0.78), transparent),
    radial-gradient(2px 2px at 120px 84px, rgba(34, 197, 94, 0.42), transparent),
    radial-gradient(1.5px 1.5px at 210px 52px, rgba(255, 255, 255, 0.58), transparent),
    radial-gradient(2px 2px at 310px 138px, rgba(74, 222, 128, 0.26), transparent);
  background-size: 360px 180px;
  opacity: 0.7;
  animation: intro-twinkle 10s ease-in-out infinite alternate;
}

.introduce-backdrop__nebula {
  background:
    radial-gradient(ellipse 42% 32% at 16% 18%, rgba(34, 197, 94, 0.14), transparent 55%),
    radial-gradient(ellipse 36% 28% at 82% 20%, rgba(16, 185, 129, 0.12), transparent 52%),
    radial-gradient(ellipse 44% 34% at 52% 82%, rgba(22, 163, 74, 0.1), transparent 58%);
}

.introduce-backdrop__mesh {
  background:
    linear-gradient(to right, transparent 0, transparent calc(100% - 1px), rgba(255, 255, 255, 0.05) calc(100% - 1px)),
    linear-gradient(to bottom, transparent 0, transparent calc(100% - 1px), rgba(255, 255, 255, 0.04) calc(100% - 1px));
  background-size: 120px 120px;
  opacity: 0.25;
  mask-image: linear-gradient(180deg, rgba(0, 0, 0, 0.65), transparent 92%);
}

.introduce-nav {
  position: sticky;
  top: 16px;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 16px;
  padding: 12px 18px;
  border: 1px solid var(--intro-border);
  border-radius: 999px;
  background: color-mix(in srgb, var(--intro-surface-strong) 88%, transparent);
  backdrop-filter: blur(16px);
  box-shadow: var(--intro-shadow);
}

.introduce-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0;
  min-width: 0;
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.introduce-brand__mark {
  display: block;
  width: 40px;
  height: 40px;
  border-radius: 999px;
  background: #ffffff;
  object-fit: contain;
  padding: 4px;
  box-sizing: border-box;
  box-shadow: 0 10px 30px rgba(22, 163, 74, 0.28);
}

.introduce-brand__copy {
  display: grid;
  gap: 2px;
  text-align: left;
}

.introduce-brand__copy strong {
  font-size: 15px;
}

.introduce-brand__copy span {
  color: var(--intro-text-soft);
  font-size: 12px;
}

.introduce-nav__links {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--intro-surface) 72%, transparent);
}

.introduce-nav__link,
.theme-toggle,
.hero__text-link,
.app-button {
  border: none;
  cursor: pointer;
  font: inherit;
}

.introduce-nav__link {
  padding: 8px 14px;
  border-radius: 999px;
  background: transparent;
  color: var(--intro-text-soft);
  transition: background-color 0.18s ease, color 0.18s ease, transform 0.18s ease;
}

.introduce-nav__link:hover,
.theme-toggle:hover {
  background: color-mix(in srgb, var(--intro-surface-strong) 88%, transparent);
  color: var(--intro-text);
  transform: translateY(-1px);
}

.introduce-nav__actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.theme-toggle {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 42px;
  padding: 0 14px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--intro-surface) 80%, transparent);
  color: var(--intro-text-soft);
  transition: background-color 0.18s ease, color 0.18s ease, transform 0.18s ease;
}

.theme-toggle__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  color: var(--intro-primary);
}

.introduce-main {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 0;
  padding-bottom: 40px;
}

.hero {
  display: grid;
  justify-items: center;
  text-align: center;
  gap: 16px;
  padding: clamp(44px, 7vw, 84px) 0 48px;
  border-bottom: 1px solid var(--intro-border);
}

.hero__signal {
  position: relative;
  width: min(54vw, 292px);
  aspect-ratio: 1;
  margin-bottom: 4px;
}

.hero__signal-ring,
.hero__signal-core,
.hero__signal-node {
  position: absolute;
}

.hero__signal-ring {
  inset: 0;
  border-radius: 999px;
  border: 1px solid rgba(34, 197, 94, 0.18);
}

.hero__signal-ring--outer {
  animation: intro-float 7s ease-in-out infinite;
  box-shadow:
    0 0 0 1px rgba(34, 197, 94, 0.05),
    0 0 60px rgba(22, 163, 74, 0.16);
}

.hero__signal-ring--inner {
  inset: 42px;
  border-color: rgba(34, 197, 94, 0.26);
  animation: intro-pulse 4.8s ease-in-out infinite;
}

.hero__signal-core {
  inset: 50%;
  width: 117px;
  height: 117px;
  margin-left: -58.5px;
  margin-top: -58.5px;
  display: block;
  border-radius: 999px;
  background: #ffffff;
  object-fit: contain;
  padding: 12px;
  box-sizing: border-box;
  box-shadow: 0 20px 50px rgba(22, 163, 74, 0.32);
}

.hero__signal-node {
  display: inline-flex;
  align-items: center;
  min-height: 32px;
  padding: 0 10px;
  border-radius: 999px;
  border: 1px solid var(--intro-border);
  background: color-mix(in srgb, var(--intro-surface-strong) 88%, transparent);
  color: var(--intro-text-soft);
  font-size: 12px;
  backdrop-filter: blur(16px);
}

.hero__signal-node--web {
  top: 18%;
  left: -4%;
}

.hero__signal-node--desktop {
  right: -8%;
  top: 48%;
}

.hero__signal-node--mobile {
  left: 10%;
  bottom: 8%;
}

.hero__eyebrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 32px;
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--intro-primary) 20%, transparent);
  background: color-mix(in srgb, var(--intro-primary-soft) 90%, transparent);
  color: var(--intro-accent);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.section__eyebrow {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 36px;
  padding: 0 16px;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--intro-primary) 20%, transparent);
  background: color-mix(in srgb, var(--intro-primary-soft) 90%, transparent);
  color: var(--intro-accent);
  font-size: 14px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.hero__title,
.section__title,
.introduce-footer__headline {
  margin: 0;
  letter-spacing: -0.03em;
  line-height: 1.08;
}

.hero__title {
  max-width: 13ch;
  font-size: clamp(32px, 4.8vw, 54px);
  background: var(--intro-hero-gradient);
  background-size: 160% 160%;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  animation: intro-gradient 8s ease infinite;
}

.hero__description,
.hero__supporting,
.section__description,
.section__subtle,
.story-grid__subtle,
.introduce-footer__description,
.value-stream__desc,
.plain-list__desc,
.access-ribbon__desc,
.access-ribbon__hint,
.download-group__desc,
.download-line__desc,
.download-line__meta,
.download-line__note {
  margin: 0;
  color: var(--intro-text-soft);
  line-height: 1.68;
}

.hero__description {
  max-width: 31ch;
  font-size: clamp(16px, 1.6vw, 18px);
}

.hero__supporting {
  max-width: 29ch;
  font-size: 14px;
  color: var(--intro-text-faint);
}

.hero__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 12px;
}

.app-button {
  min-height: 46px;
  padding: 0 18px;
  border-radius: 999px;
  font-weight: 700;
  transition:
    background-color 0.18s ease,
    border-color 0.18s ease,
    color 0.18s ease,
    transform 0.18s ease,
    box-shadow 0.18s ease;
}

.app-button--primary {
  background: linear-gradient(135deg, var(--intro-primary) 0%, var(--intro-primary-hover) 100%);
  color: #ffffff;
  box-shadow: 0 14px 32px rgba(22, 163, 74, 0.22);
}

.app-button--primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 18px 36px rgba(22, 163, 74, 0.28);
}

.app-button--secondary,
.app-button--ghost {
  background: color-mix(in srgb, var(--intro-surface-strong) 84%, transparent);
  color: var(--intro-text);
  border: 1px solid var(--intro-border);
  backdrop-filter: blur(16px);
}

.app-button--secondary:hover,
.app-button--ghost:hover {
  transform: translateY(-2px);
  background: color-mix(in srgb, var(--intro-surface-strong) 92%, transparent);
}

.hero__text-link {
  padding: 0;
  background: transparent;
  color: var(--intro-primary);
  font-weight: 700;
  transition: color 0.18s ease, transform 0.18s ease;
}

.hero__text-link:hover {
  transform: translateY(-1px);
}

.hero__highlights {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
}

.tag-pill {
  padding: 8px 12px;
  border-radius: 999px;
  border: 1px solid var(--intro-border);
  background: color-mix(in srgb, var(--intro-surface-strong) 84%, transparent);
  backdrop-filter: blur(16px);
  color: var(--intro-text-soft);
  font-size: 13px;
}

.hero__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  width: min(100%, 760px);
  margin-top: 8px;
  border: 1px solid var(--intro-border);
  border-radius: 28px;
  background: color-mix(in srgb, var(--intro-surface) 90%, transparent);
  box-shadow: var(--intro-shadow);
  overflow: hidden;
}

.hero__stat {
  display: grid;
  gap: 10px;
  padding: 18px 20px;
}

.hero__stat + .hero__stat {
  border-left: 1px solid var(--intro-border);
}

.hero__stat-label,
.download-line__status,
.access-ribbon__label,
.download-line__hint,
.journey__index,
.value-stream__index {
  font-size: 12px;
  font-weight: 700;
}

.hero__stat-label {
  color: var(--intro-text-faint);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.hero__stat-value {
  font-size: 16px;
  line-height: 1.5;
}

.section {
  display: grid;
  gap: 24px;
  padding: 42px 0;
  border-bottom: 1px solid var(--intro-border);
}

.section__heading {
  display: grid;
  gap: 10px;
  max-width: 600px;
}

.section__heading--center {
  justify-items: center;
  margin: 0 auto;
  text-align: center;
}

.section__title {
  font-size: clamp(20px, 2.6vw, 26px);
  max-width: 22ch;
  line-height: 1.35;
}

.section__description,
.section__subtle {
  max-width: 40ch;
}

.section[id] {
  scroll-margin-top: 112px;
}

.section--story--center {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.section--story--center .story-grid {
  grid-template-columns: 1fr;
  justify-items: center;
  max-width: 560px;
  width: 100%;
}

.section--story--center .story-grid__subtle {
  margin-left: auto;
  margin-right: auto;
}

.section--story--center .journey {
  max-width: 640px;
  width: 100%;
}

.story-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(260px, 0.8fr);
  gap: 22px;
  align-items: end;
}

.story-grid__lead {
  margin: 0;
  max-width: 24ch;
  font-size: clamp(18px, 2.2vw, 23px);
  line-height: 1.58;
  letter-spacing: -0.015em;
}

.story-grid__subtle {
  max-width: 30ch;
  font-size: 14px;
}

.journey,
.value-stream,
.plain-list,
.download-list {
  display: grid;
  margin: 0;
  padding: 0;
  list-style: none;
}

.journey {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.journey__item,
.value-stream__item,
.plain-list__item,
.download-line {
  padding: 22px 0;
  border-top: 1px solid var(--intro-border);
}

.journey__item {
  display: grid;
  gap: 10px;
  padding-top: 20px;
}

.journey__title {
  font-size: 17px;
  line-height: 1.55;
}

.journey__index,
.value-stream__index,
.download-line__hint {
  color: var(--intro-primary);
}

.value-stream__item:last-child,
.plain-list__item:last-child,
.download-line:last-child {
  border-bottom: 1px solid var(--intro-border);
}

.section--value--center {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.section--value--center .value-board {
  max-width: 720px;
  width: 100%;
}

.section--value--center .value-stream__content {
  text-align: center;
}

.section--value--center .value-stream__desc {
  margin-left: auto;
  margin-right: auto;
}

.value-board {
  border: 1px solid var(--intro-border);
  border-radius: 24px;
  background: color-mix(in srgb, var(--intro-surface-strong) 84%, transparent);
  box-shadow: var(--intro-shadow);
  overflow: hidden;
}

.value-board .value-stream__item:last-child {
  border-bottom: none;
}

.value-stream {
  display: grid;
  gap: 0;
}

.value-stream__item {
  display: block;
  padding: 24px 28px;
  border-top: none;
}

.value-stream__item + .value-stream__item {
  border-top: 1px solid var(--intro-border);
}

.value-stream__content {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.value-stream__title,
.plain-list__title,
.access-ribbon__title,
.download-group__title,
.download-line__title {
  font-size: 18px;
  line-height: 1.4;
  letter-spacing: -0.02em;
}

.value-stream__desc,
.plain-list__desc,
.download-line__desc {
  max-width: 38ch;
}

.download-group__desc {
  max-width: 28ch;
}

.section--duo {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 40px;
}

.section--duo--center {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

.section--duo--center .section-pane {
  max-width: 560px;
  width: 100%;
  text-align: left;
}

.section-pane {
  display: grid;
  gap: 24px;
}

.plain-list__item {
  display: grid;
  grid-template-columns: minmax(220px, 0.8fr) minmax(0, 1.2fr);
  gap: 18px;
  align-items: start;
}

.section--access {
  gap: 24px;
}

.access-ribbon {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border: 1px solid var(--intro-border);
  border-radius: 32px;
  background:
    linear-gradient(135deg, color-mix(in srgb, var(--intro-primary-soft) 40%, transparent) 0%, transparent 48%),
    color-mix(in srgb, var(--intro-surface-strong) 86%, transparent);
  box-shadow: var(--intro-shadow);
  overflow: hidden;
}

.access-ribbon__item {
  display: grid;
  gap: 12px;
  padding: 28px 28px 30px;
}

.access-ribbon__item + .access-ribbon__item {
  border-left: 1px solid var(--intro-border);
}

.access-ribbon__label {
  color: var(--intro-primary);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.access-ribbon__desc {
  max-width: 30ch;
}

.access-ribbon__hint {
  font-size: 13px;
}

.download-board {
  border: 1px solid var(--intro-border);
  border-radius: 32px;
  background: color-mix(in srgb, var(--intro-surface-strong) 84%, transparent);
  box-shadow: var(--intro-shadow);
  overflow: hidden;
}

.download-group {
  display: grid;
  grid-template-columns: minmax(220px, 0.7fr) minmax(0, 1.3fr);
  gap: 30px;
  padding: 28px;
}

.download-group + .download-group {
  border-top: 1px solid var(--intro-border);
}

.download-group__header {
  display: grid;
  gap: 10px;
  align-content: start;
}

.download-group__header--stacked {
  gap: 12px;
}

.download-group__kicker {
  display: inline-flex;
  width: fit-content;
  align-items: center;
  gap: 8px;
  min-height: 28px;
  padding: 0 12px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--intro-accent-soft) 78%, transparent);
  color: var(--intro-accent);
  font-size: 12px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
}

.download-group__summary {
  max-width: 34ch;
  font-size: 13px;
  color: var(--intro-text-soft);
}

.download-platform-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.download-platform-card {
  --platform-glow: rgba(22, 163, 74, 0.16);
  --platform-border: rgba(21, 101, 52, 0.12);
  position: relative;
  display: grid;
  gap: 14px;
  min-height: 244px;
  padding: 22px;
  border: 1px solid var(--platform-border);
  border-radius: 28px;
  background:
    radial-gradient(circle at top right, var(--platform-glow), transparent 52%),
    linear-gradient(180deg, color-mix(in srgb, var(--intro-surface) 90%, white 10%) 0%, color-mix(in srgb, var(--intro-surface-strong) 92%, transparent) 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18);
  overflow: hidden;
}

.download-platform-card::after {
  content: "";
  position: absolute;
  inset: auto -32px -48px auto;
  width: 132px;
  height: 132px;
  border-radius: 32px;
  background: radial-gradient(circle, color-mix(in srgb, var(--platform-glow) 72%, transparent), transparent 68%);
  pointer-events: none;
}

.download-platform-card--windows {
  --platform-glow: rgba(59, 130, 246, 0.18);
  --platform-border: rgba(59, 130, 246, 0.16);
}

.download-platform-card--macos {
  --platform-glow: rgba(20, 184, 166, 0.18);
  --platform-border: rgba(20, 184, 166, 0.16);
}

.download-platform-card--preferred {
  transform: translateY(-2px);
  box-shadow:
    0 18px 40px color-mix(in srgb, var(--platform-glow) 70%, transparent),
    inset 0 1px 0 rgba(255, 255, 255, 0.18);
}

.download-platform-card__head,
.download-platform-card__title-row,
.download-platform-card__footer,
.download-platform-card__badges {
  display: flex;
  align-items: center;
}

.download-platform-card__head,
.download-platform-card__title-row,
.download-platform-card__footer {
  justify-content: space-between;
  gap: 12px;
}

.download-platform-card__eyebrow {
  font-size: 12px;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--intro-text-faint);
}

.download-platform-card__mark {
  font-size: 30px;
  line-height: 1;
  color: color-mix(in srgb, var(--intro-text) 78%, white 22%);
}

.download-platform-card__title {
  font-size: clamp(24px, 3vw, 30px);
  line-height: 1;
}

.download-platform-card__desc {
  max-width: 26ch;
  color: var(--intro-text-soft);
}

.download-platform-card__note {
  font-size: 13px;
  color: var(--intro-text-soft);
}

.download-platform-card__footer {
  margin-top: auto;
  align-items: flex-end;
}

.download-platform-card__badges {
  flex-wrap: wrap;
  gap: 8px;
}

.download-platform-card__badge {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 10px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--intro-primary-soft) 72%, transparent);
  color: var(--intro-accent);
  font-size: 12px;
}

.download-platform-card__badge--subtle {
  background: color-mix(in srgb, var(--intro-surface-strong) 82%, transparent);
  color: var(--intro-text-soft);
}

.download-platform-card__button {
  min-width: 132px;
}

.download-line {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 18px;
  align-items: center;
}

.download-line--preferred .download-line__title {
  color: var(--intro-text);
}

.download-line__title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.download-line__status {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
  padding: 0 8px;
  border-radius: 999px;
}

.download-line__status[data-status="ready"] {
  background: var(--intro-accent-soft);
  color: var(--intro-accent);
}

.download-line__status[data-status="beta"] {
  background: rgba(234, 179, 8, 0.12);
  color: #a16207;
}

.download-line__status[data-status="coming_soon"] {
  background: rgba(148, 163, 184, 0.12);
  color: var(--intro-text-soft);
}

.download-line__desc {
  margin-top: 8px;
}

.download-line__meta {
  margin-top: 4px;
  font-size: 13px;
}

.download-line__note {
  margin-top: 4px;
  font-size: 13px;
}

.download-line__aside {
  display: flex;
  align-items: center;
  gap: 12px;
}

.download-line__button:disabled {
  color: var(--intro-text-soft);
  cursor: not-allowed;
  opacity: 0.6;
}

.introduce-footer {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 24px;
  padding: 36px 0 44px;
  text-align: center;
}

.introduce-footer__copy {
  max-width: 42ch;
}

.introduce-footer__headline {
  font-size: clamp(22px, 2.5vw, 28px);
  max-width: 18ch;
  margin-left: auto;
  margin-right: auto;
}

.introduce-footer__description {
  margin-top: 10px;
  max-width: 40ch;
  margin-left: auto;
  margin-right: auto;
}

.introduce-footer__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

@media (max-width: 1080px) {
  .story-grid,
  .section--duo,
  .access-ribbon,
  .download-group {
    grid-template-columns: 1fr;
  }

  .access-ribbon__item + .access-ribbon__item {
    border-left: none;
    border-top: 1px solid var(--intro-border);
  }

  .value-stream__item,
  .plain-list__item,
  .download-line {
    grid-template-columns: 1fr;
  }

  .download-platform-grid {
    grid-template-columns: 1fr;
  }

  .journey {
    grid-template-columns: 1fr;
  }

  .download-line__aside {
    justify-content: flex-start;
  }

  .download-platform-card__footer {
    flex-direction: column;
    align-items: flex-start;
  }

  .introduce-footer {
    flex-direction: column;
    align-items: center;
  }
}

@media (max-width: 820px) {
  .introduce-nav {
    top: 12px;
    flex-wrap: wrap;
    border-radius: 28px;
  }

  .introduce-nav__links {
    width: 100%;
    overflow-x: auto;
    justify-content: flex-start;
  }

  .introduce-nav__actions {
    width: 100%;
    justify-content: space-between;
  }

  .hero {
    padding-top: 40px;
  }

  .hero__stats {
    grid-template-columns: 1fr;
  }

  .hero__stat + .hero__stat {
    border-left: none;
    border-top: 1px solid var(--intro-border);
  }

  .hero__signal {
    width: min(82vw, 272px);
  }
}

@media (max-width: 640px) {
  .introduce-nav,
  .introduce-main,
  .introduce-footer {
    width: min(1120px, calc(100% - 24px));
  }

  .hero__actions,
  .introduce-nav__actions,
  .introduce-footer__actions {
    flex-direction: column;
    align-items: stretch;
  }

  .app-button {
    width: 100%;
  }

  .theme-toggle {
    justify-content: center;
  }

  .section {
    padding: 36px 0;
  }

  .hero__title,
  .section__title,
  .introduce-footer__headline {
    max-width: none;
  }

  .hero__signal-core {
    width: 102px;
    height: 102px;
    margin-left: -51px;
    margin-top: -51px;
  }

  .hero__signal-ring--inner {
    inset: 34px;
  }

  .hero__signal-node {
    font-size: 12px;
  }

  .download-line__aside {
    flex-direction: column;
    align-items: stretch;
  }

  .download-line__button {
    width: 100%;
  }
}

@keyframes intro-gradient {
  0%,
  100% {
    background-position: 0% 50%;
  }
  50% {
    background-position: 100% 50%;
  }
}

@keyframes intro-float {
  0%,
  100% {
    transform: translateY(0);
  }
  50% {
    transform: translateY(-6px);
  }
}

@keyframes intro-pulse {
  0%,
  100% {
    transform: scale(1);
    opacity: 0.9;
  }
  50% {
    transform: scale(1.03);
    opacity: 0.7;
  }
}

@keyframes intro-twinkle {
  0% {
    opacity: 0.45;
  }
  100% {
    opacity: 0.78;
  }
}
</style>
