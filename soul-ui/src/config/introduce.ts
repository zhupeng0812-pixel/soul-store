export type IntroduceLinkKind = 'internal' | 'external'
export type IntroduceDownloadStatus = 'ready' | 'beta' | 'coming_soon'

export interface IntroduceActionLink {
  label: string
  href: string | null
  kind: IntroduceLinkKind
  note?: string
}

export interface IntroduceValueCard {
  title: string
  description: string
}

export interface IntroducePersonaCard {
  title: string
  description: string
}

export interface IntroducePlatformCard {
  title: string
  description: string
}

export interface IntroduceDownloadItem {
  id: 'windows' | 'macos' | 'ios' | 'android'
  title: string
  description: string
  status: IntroduceDownloadStatus
  href: string | null
  kind: IntroduceLinkKind
  note: string
  version?: string | null
  buildNumber?: number | null
  publishedAt?: string | null
  channel?: 'stable' | 'beta' | 'internal' | null
}

function normalizeValue(value: string | undefined): string | null {
  const normalized = value?.trim()
  return normalized ? normalized : null
}

function resolveLinkKind(href: string | null): IntroduceLinkKind {
  if (!href) return 'internal'
  return /^(https?:)?\/\//.test(href) || href.startsWith('mailto:') || href.startsWith('tel:')
    ? 'external'
    : 'internal'
}

function resolveDownloadStatus(rawStatus: string | undefined, href: string | null): IntroduceDownloadStatus {
  const normalized = rawStatus?.trim().toLowerCase()
  if (normalized === 'ready') return 'ready'
  if (normalized === 'beta' || normalized === 'testing') return 'beta'
  if (normalized === 'coming_soon' || normalized === 'coming-soon' || normalized === 'comingsoon') {
    return 'coming_soon'
  }
  return href ? 'ready' : 'coming_soon'
}

function createDownloadItem(
  id: IntroduceDownloadItem['id'],
  title: string,
  description: string,
  href: string | null,
  rawStatus: string | undefined,
  fallbackNote: string,
): IntroduceDownloadItem {
  const status = resolveDownloadStatus(rawStatus, href)
  return {
    id,
    title,
    description,
    status,
    href,
    kind: resolveLinkKind(href),
    version: null,
    buildNumber: null,
    publishedAt: null,
    channel: null,
    note:
      status === 'ready'
        ? '下载入口已配置，可直接前往。'
        : status === 'beta'
          ? '当前版本仍处于内测阶段，请按说明获取。'
          : fallbackNote,
  }
}

const signupHref = normalizeValue(import.meta.env.VITE_INTRODUCE_SIGNUP_URL)
const supportsDingtalk = import.meta.env.VITE_INTRODUCE_SUPPORTS_DINGTALK !== 'false'

export const introduceMeta = {
  title: 'SoulStore | 灵魂、技能与工作区的统一入口',
  description:
    'SoulStore 是一个面向团队的智能体工作平台，支持 Web 管理、桌面共创和移动访问，让灵魂、技能与工作区真正连起来。',
}

export const introduceNavLinks = [
  { label: '项目介绍', href: '#about' },
  { label: '核心价值', href: '#value' },
  { label: '下载中心', href: '#download' },
]

export const introduceHero = {
  eyebrow: 'SoulStore Introduce',
  title: 'SoulStore，让灵魂、技能与工作区真正连起来',
  description:
    '一个面向团队的智能体工作平台，连接灵魂、技能、工作区和多端入口。',
  supporting:
    '登录、协作和客户端下载都可以从这里开始。',
  highlights: ['统一登录入口', '灵魂与技能', '工作区协作', '多端使用'],
  stats: [
    { label: '平台形态', value: 'Web / Desktop / Mobile' },
    { label: '核心对象', value: '灵魂 / 技能 / 工作区' },
    { label: '适合场景', value: '登录、协作、继续处理' },
  ],
}

export const introduceAbout = {
  title: '一个入口，连接灵魂、技能和工作区',
  body:
    'SoulStore 把灵魂、技能、实例和工作区放到同一个平台里。Web 端适合管理和协同，桌面端适合高频共创，移动端适合随时继续处理。',
  secondary:
    '不是单一聊天页，而是持续工作的统一入口。',
  steps: ['登录并进入平台', '连接实例与工作区', '在多端继续处理'],
}

export const introduceValueCards: IntroduceValueCard[] = [
  {
    title: '让 AI 能力真正可拥有',
    description:
      '不把能力和入口锁死在单一设备里，让灵魂、技能和结果更可控。',
  },
  {
    title: '让协作不止停留在聊天窗口',
    description:
      '把灵魂、技能、实例、聊天和文件协作收口到同一个平台。',
  },
  {
    title: '让工作在多端之间连续发生',
    description:
      'Web、桌面端和移动端各有侧重，但共享同一条工作主线。',
  },
  {
    title: '让组织级接入和使用更顺畅',
    description:
      '支持组织成员登录、受控开通和实例协作，适合团队日常使用。',
  },
]

export const introducePersonas: IntroducePersonaCard[] = [
  {
    title: '产品经理',
    description: '整理需求、生成文档、沉淀上下文。',
  },
  {
    title: '运营 / 客服',
    description: '处理 FAQ、回复和资料整理。',
  },
  {
    title: '销售 / 售前',
    description: '管理客户资料、方案内容和跟进记录。',
  },
  {
    title: 'HR / 行政 / 助理',
    description: '处理通知、流程文档和会议纪要。',
  },
]

export const introducePlatforms: IntroducePlatformCard[] = [
  {
    title: 'Web 入口',
    description: '适合登录、查看和统一协同。',
  },
  {
    title: '桌面端工作台',
    description: '适合文件、工作区和高频共创。',
  },
  {
    title: '移动端继续处理',
    description: '适合随时登录、查看和继续聊天。',
  },
]

export const introduceAccess = {
  login: {
    title: '立即登录',
    description: '已有账号或组织已开通时，直接进入工作台。',
  },
  signup: {
    title: '注册 / 开通',
    description: signupHref
      ? '如果你还没有账号，可按当前环境进入注册或开通流程。'
      : '当前环境默认采用管理员建号或组织登录方式。',
    actionLabel: normalizeValue(import.meta.env.VITE_INTRODUCE_SIGNUP_LABEL) ?? (signupHref ? '注册 / 开通' : '联系管理员开通'),
    actionNote:
      normalizeValue(import.meta.env.VITE_INTRODUCE_SIGNUP_HINT) ??
      (signupHref
        ? '根据当前环境进入注册或开通流程。'
        : '当前环境未开放公开注册，请按组织流程申请开通。'),
  },
  dingtalkHint: supportsDingtalk ? '支持组织维度登录的环境下，可通过组织账号或扫码进入平台。' : '',
}

export const introduceFooter = {
  headline: 'SoulStore，把灵魂、技能和工作区接起来。',
  description: '从统一登录入口到多端继续协作，帮助团队更顺畅地使用 AI。',
}

export const introduceLoginAction: IntroduceActionLink = {
  label: '立即登录',
  href: '/login',
  kind: 'internal',
  note: '已有账号或组织已开通时，直接进入登录页。',
}

export const introduceSignupAction: IntroduceActionLink = {
  label: introduceAccess.signup.actionLabel,
  href: signupHref ?? '/login',
  kind: resolveLinkKind(signupHref ?? '/login'),
  note: introduceAccess.signup.actionNote,
}

export const introduceDownloads = {
  desktop: {
    title: '桌面端下载',
    description: '适合高频共创和文件处理。',
    items: [
      createDownloadItem(
        'windows',
        'Windows',
        '适合长期工作区使用。',
        normalizeValue(import.meta.env.VITE_INTRODUCE_DESKTOP_WINDOWS_URL),
        import.meta.env.VITE_INTRODUCE_DESKTOP_WINDOWS_STATUS,
        'Windows 客户端即将开放下载。',
      ),
      createDownloadItem(
        'macos',
        'macOS',
        '适合创作和桌面共创场景。',
        normalizeValue(import.meta.env.VITE_INTRODUCE_DESKTOP_MACOS_URL),
        import.meta.env.VITE_INTRODUCE_DESKTOP_MACOS_STATUS,
        'macOS 客户端即将开放下载。',
      ),
    ] as IntroduceDownloadItem[],
  },
  mobile: {
    title: '移动端下载',
    description: '适合随时登录和轻量处理。',
    items: [
      createDownloadItem(
        'ios',
        'iOS',
        '适合在 iPhone 和 iPad 上继续处理任务。',
        normalizeValue(import.meta.env.VITE_INTRODUCE_MOBILE_IOS_URL),
        import.meta.env.VITE_INTRODUCE_MOBILE_IOS_STATUS,
        'iOS 客户端即将开放下载。',
      ),
      createDownloadItem(
        'android',
        'Android',
        '适合在 Android 设备上随时进入 SoulStore。',
        normalizeValue(import.meta.env.VITE_INTRODUCE_MOBILE_ANDROID_URL),
        import.meta.env.VITE_INTRODUCE_MOBILE_ANDROID_STATUS,
        'Android 客户端即将开放下载。',
      ),
    ] as IntroduceDownloadItem[],
  },
}

export const introduceStatusLabels: Record<IntroduceDownloadStatus, string> = {
  ready: '正式可用',
  beta: '内测中',
  coming_soon: '即将上线',
}
