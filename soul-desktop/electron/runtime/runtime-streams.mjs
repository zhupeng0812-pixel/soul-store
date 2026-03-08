export function createJsonLineParser(onJson) {
  let buffer = ''

  function processLine(line) {
    const trimmed = line.trim()
    if (!trimmed) return
    onJson(JSON.parse(trimmed))
  }

  return {
    feed(chunk) {
      buffer += chunk
      const lines = buffer.split(/\r?\n/)
      buffer = lines.pop() || ''
      for (const line of lines) {
        processLine(line)
      }
    },
    flush() {
      if (buffer) {
        processLine(buffer)
        buffer = ''
      }
    },
  }
}

export function createSseDataParser(onJson) {
  let buffer = ''
  let dataLines = []

  function emitEvent() {
    if (!dataLines.length) return
    const payload = dataLines.join('\n').trim()
    dataLines = []
    if (!payload || payload === '[DONE]') return
    onJson(JSON.parse(payload))
  }

  function processLine(line) {
    const normalized = line.replace(/\r$/, '')
    if (!normalized) {
      emitEvent()
      return
    }
    if (normalized.startsWith(':')) return
    if (normalized.startsWith('data:')) {
      dataLines.push(normalized.slice(5).trimStart())
    }
  }

  return {
    feed(chunk) {
      buffer += chunk
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''
      for (const line of lines) {
        processLine(line)
      }
    },
    flush() {
      if (buffer) {
        processLine(buffer)
        buffer = ''
      }
      emitEvent()
    },
  }
}

async function consumeResponseStream(response, parser) {
  if (!response.body) {
    parser.flush()
    return
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    parser.feed(decoder.decode(value, { stream: true }))
  }
  parser.feed(decoder.decode())
  parser.flush()
}

export async function streamOpenAICompatibleResponse(response, onDelta) {
  const chunks = []
  const parser = createSseDataParser((payload) => {
    const choice = payload?.choices?.[0] || {}
    const delta = choice?.delta?.content || choice?.message?.content || ''
    if (!delta) return
    chunks.push(delta)
    onDelta(delta, payload)
  })

  await consumeResponseStream(response, parser)
  return chunks.join('')
}

export async function streamOllamaResponse(response, onDelta) {
  const chunks = []
  const parser = createJsonLineParser((payload) => {
    const delta = payload?.message?.content || ''
    if (!delta) return
    chunks.push(delta)
    onDelta(delta, payload)
  })

  await consumeResponseStream(response, parser)
  return chunks.join('')
}
