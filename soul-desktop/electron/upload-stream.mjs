import { createReadStream } from 'node:fs'
import { Transform } from 'node:stream'

export function createRetriableFileUploadBodyFactory(options) {
  const localPath = String(options?.localPath || '').trim()
  if (!localPath) {
    throw new Error('localPath is required for upload body factory')
  }

  return () => {
    const fileStream = createReadStream(localPath)
    const progressStream = new Transform({
      transform(chunk, _encoding, callback) {
        try {
          options?.onChunk?.(chunk)
          callback(null, chunk)
        } catch (error) {
          callback(error)
        }
      },
    })

    const abortHandler = () => {
      const abortError = new Error('Upload aborted')
      fileStream.destroy(abortError)
      progressStream.destroy(abortError)
    }

    options?.signal?.addEventListener('abort', abortHandler, { once: true })
    fileStream.on('error', (error) => {
      progressStream.destroy(error)
    })
    fileStream.pipe(progressStream)

    if (options?.signal?.aborted) {
      abortHandler()
    }

    return {
      body: progressStream,
      cleanup: () => {
        options?.signal?.removeEventListener('abort', abortHandler)
      },
    }
  }
}
