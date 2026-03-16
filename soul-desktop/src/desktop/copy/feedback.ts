import { normalizeDesktopErrorMessage } from '../utils/remote-workspace.mjs'

export function resolveDesktopFeedbackMessage(errorLike: unknown, fallback: string) {
  return normalizeDesktopErrorMessage(errorLike) || fallback
}

export const desktopFeedbackCopy = {
  home: {
    onboardingCompleted: '桌面引导已完成。',
    recentWorkspacesEmpty:
      '还没有最近使用的远程工作区。先去工作区列表申请实例，或打开一个已有工作区。',
    remoteRestarted: '远程实例重启请求已提交。',
    remoteRestartFailed: '远程实例重启失败，请稍后重试。',
    remoteDeleted: '远程实例已删除。',
    remoteDeleteFailed: '远程实例删除失败，请稍后重试。',
    remoteDeleteMessage:
      '这会删除云端远程实例，并移除桌面端保存的远程工作区索引。',
  },
  workspaces: {
    remoteListLoadFailed:
      '远程工作区列表加载失败，请稍后重试。',
    remoteRequestListLoadFailed:
      '远程实例申请记录加载失败，请稍后重试。',
    requestCreated: '远程实例申请已提交。',
    requestCreatedDone: (name: string) => `远程实例已创建完成：${name}`,
    requestCreatedFailed: (name: string) => `远程实例创建失败：${name}`,
    remoteRestarted: '远程实例重启请求已提交。',
    remoteRestartFailed: '远程实例重启失败，请稍后重试。',
    remoteDeleted: '远程实例已删除。',
    remoteDeleteFailed: '远程实例删除失败，请稍后重试。',
    requestRetried: '远程实例申请已重新提交。',
    requestRetryFailed:
      '远程实例申请重新提交失败，请稍后重试。',
    requestDeleted: '远程实例申请记录已删除。',
    requestDeleteFailed:
      '远程实例申请删除失败，请稍后重试。',
    loggedOutEmpty:
      '登录云端账号后，这里会显示远程实例申请进度和可用工作区。',
    noEntriesEmpty:
      '当前账号下还没有远程实例或申请记录。先申请一个实例，或稍后再来查看。',
    requestDeleteMessage:
      '删除后会清理这次失败或已取消的申请记录，并尝试移除它关联的半成品远程实例。',
    remoteDeleteMessage:
      '这会删除云端远程实例，并移除桌面端保存的远程工作区索引。',
  },
  workspace: {
    loading: '正在打开工作区...',
    remoteValidateFailed:
      '远程工作区校验失败，请稍后重试。',
    remoteRefreshFailed:
      '远程工作区刷新失败，请稍后重试。',
    remoteAccessUnavailable: '当前工作区暂时不可访问。',
    missing: '当前工作区不存在，或已从当前账号移除。',
    backToList: '返回工作区列表',
    goToLogin: '前往登录页',
  },
  skills: {
    loadFailed: '技能中心加载失败，请稍后重试。',
    loadInstanceFailed:
      '实例技能加载失败，请稍后重试。',
    loginTitle: '登录后查看实例技能',
    loginDescription:
      '登录后即可查看远程实例当前可发现的运行时技能，并按当前 agent 配置确认启用状态。',
    loginAction: '去登录',
    catalogNeedTarget:
      '先选择一个远程实例，再查看运行时技能目录。',
    installedNeedTarget:
      '先选择一个远程实例，再查看已启用技能。',
    rootMissing: (root: string) => `${root} 当前不存在，暂时无法读取技能目录。`,
    filterNoCatalog: '没有匹配当前筛选条件的技能。',
    filterNoInstalled:
      '没有匹配当前筛选条件的已启用技能。',
    emptyCatalog: '当前运行时技能目录下还没有可展示的技能。',
    emptyInstalled: '当前 agent 配置下还没有已启用技能。',
    toggleEnabledApplied: '配置已写入，重启实例后生效。',
    toggleDisabledApplied:
      '停用配置已写入，重启实例后生效。',
    toggleFailed: '技能状态更新失败，请稍后重试。',
    runtimeConfigNotReady: 'openclaw.json 未就绪，暂时无法启用技能。',
    legacyElectron:
      '当前 Electron 主进程还是旧版本，请重启桌面应用后再试。',
    installFailed: '启用技能失败，请稍后重试。',
    jsonParseFailed: 'JSON 解析失败，请检查格式。',
    configSaved: '技能配置已保存。',
    configSaveFailed: '技能配置保存失败，请稍后重试。',
    platformRecordRemoved: '平台安装记录已移除。',
    platformRecordRemoveFailed:
      '平台安装记录移除失败，请稍后重试。',
    environmentCheckFailed: '技能依赖检查失败，请稍后重试。',
  },
  settings: {
    settingsSaved: '设置已保存。',
    settingsSaveFailed: '设置保存失败，请稍后重试。',
    themeSwitchFailed: '主题切换失败，请稍后重试。',
    modelCatalogSaved: '模型目录已保存。',
    modelCatalogSaveFailed: '模型目录保存失败，请稍后重试。',
    diagnosticsExported: (target: string) => `诊断信息已导出到 ${target}`,
    diagnosticsExportFailed:
      '诊断信息导出失败，请稍后重试。',
    cloudLoggedOut: '云端账号已退出。',
    cloudLogoutFailed: '退出云端账号失败，请稍后重试。',
    providerRequired: '先填写 Provider 的必填字段。',
    providerSaved: 'Provider 已保存。',
    providerUpdated: 'Provider 已更新。',
    modelRequired: '先填写模型的必填字段。',
    modelSaved: '模型已保存。',
    modelUpdated: '模型已更新。',
    modelNeedProvider:
      '先为这个 Provider 添加至少一个模型，再进行连通测试。',
    providerConnected: (name: string) => `${name} 连通成功。`,
    providerConnectFailed: 'Provider 连通失败，请稍后重试。',
    modelConnected: (name: string) => `${name} 连通成功。`,
    modelConnectFailed: '模型连通失败，请稍后重试。',
    providersEmpty:
      '还没有可用的 Provider。先添加一个 OpenAI 兼容接口，或接入 Ollama。',
    cloudDisconnectedTitle: '云端账号未连接',
    cloudDisconnectedDescription:
      '远程工作区、远程会话和实例技能都依赖登录状态。',
    legacyElectron:
      '当前 Electron 主进程还是旧版本，请重启桌面应用后再试。',
    notLoggedInTag: '未登录',
    lastServerUrlPrefix: '上次服务地址：',
    refreshStateAction: '刷新状态',
    goToLogin: '前往登录页',
    environmentLoadFailed: '环境配置加载失败，请稍后重试。',
    environmentRefreshFailed: '环境信息刷新失败，请稍后重试。',
    environmentRefreshed: '环境信息已刷新。',
    environmentTaskCreateFailed: '环境安装任务创建失败，请稍后重试。',
    environmentTaskCreated: (label: string) => `${label} 安装任务已创建。`,
  },
} as const
