function decodeDataUrl(dataUrl) {
  const value = String(dataUrl || '').trim()
  const match = value.match(/^data:([^;,]+)?(?:;charset=[^;,]+)?(;base64)?,([\s\S]*)$/i)
  if (!match) return null
  const mimeType = match[1] || 'application/octet-stream'
  const isBase64 = Boolean(match[2])
  const payload = match[3] || ''
  try {
    if (isBase64) {
      const binary = atob(payload)
      const bytes = new Uint8Array(binary.length)
      for (let index = 0; index < binary.length; index += 1) {
        bytes[index] = binary.charCodeAt(index)
      }
      return { mimeType, bytes }
    }
    return {
      mimeType,
      bytes: new TextEncoder().encode(decodeURIComponent(payload)),
    }
  } catch {
    return null
  }
}

export function createObjectUrlFromDataUrl(dataUrl) {
  const decoded = decodeDataUrl(dataUrl)
  if (!decoded) return null
  return URL.createObjectURL(new Blob([decoded.bytes], { type: decoded.mimeType }))
}

export function revokeObjectUrl(url) {
  if (!url) return
  try {
    URL.revokeObjectURL(url)
  } catch {
    // Ignore invalid or already-revoked URLs.
  }
}
