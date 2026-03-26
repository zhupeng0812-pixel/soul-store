export function mapDingtalkDocsHttpError(status, detail) {
  const formattedDetail = String(detail || '').trim()
  if (status === 404) {
    return formattedDetail
      ? `钉钉文档能力未就绪: ${formattedDetail}`
      : '钉钉文档能力未就绪，请检查云端服务是否已部署最新 docs 能力'
  }
  if (status === 409) {
    return formattedDetail
      ? `钉钉文档能力配置不完整: ${formattedDetail}`
      : '钉钉文档能力配置不完整，请检查 gateway 与云端配置'
  }
  return formattedDetail
}
