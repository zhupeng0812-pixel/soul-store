export function formatCloudErrorDetail(detail) {
  if (detail == null) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => formatCloudErrorDetail(item)).filter(Boolean).join('; ')
  }
  if (typeof detail === 'object') {
    if (typeof detail.detail === 'string') return detail.detail
    if (detail.detail != null) return formatCloudErrorDetail(detail.detail)
    if (typeof detail.message === 'string') return detail.message
    try {
      return JSON.stringify(detail, null, 2)
    } catch {
      return String(detail)
    }
  }
  return String(detail)
}

function mapServiceUnavailableDetail(detail) {
  const formattedDetail = formatCloudErrorDetail(detail).trim()
  if (/soul-agent/i.test(formattedDetail)) {
    return '远程文件服务未就绪，请刷新远程或重新部署实例'
  }
  if (/openclaw container is offline/i.test(formattedDetail)) {
    return 'OpenClaw 容器离线，当前无法读取运行时技能目录'
  }
  if (/failed to inspect openclaw app skills:/i.test(formattedDetail)) {
    const normalizedDetail = formattedDetail
      .replace(/^failed to inspect openclaw app skills:\s*/i, '')
      .trim()
    return normalizedDetail
      ? `读取运行时技能目录失败：${normalizedDetail}`
      : '读取运行时技能目录失败，请稍后重试。'
  }
  return formattedDetail || '远程实例离线或桥接未连接'
}

export function mapCloudHttpError(status, detail) {
  const formattedDetail = formatCloudErrorDetail(detail)
  if (status === 401) return '登录已过期，请重新登录'
  if (status === 403) return '你没有权限访问该远程资源'
  if (status === 404) return '远程资源不存在或当前账号不可见'
  if (status === 503) return mapServiceUnavailableDetail(formattedDetail)
  return formattedDetail || `请求失败: HTTP ${status}`
}
