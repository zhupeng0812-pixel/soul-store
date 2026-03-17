const updateBaseUrl = String(process.env.SOUL_DESKTOP_UPDATE_BASE_URL || '').trim().replace(/\/+$/, '')

const config = {}

if (updateBaseUrl) {
  config.generateUpdatesFilesForAllChannels = true
  config.publish = [
    {
      provider: 'generic',
      url: updateBaseUrl,
    },
  ]
}

module.exports = config
