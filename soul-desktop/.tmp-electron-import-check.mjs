import('./electron/cloud-manager.mjs').then((m) => {
  console.log('HAS', Object.prototype.hasOwnProperty.call(m, 'getRemoteOfficeConfig'))
  console.log('TYPE', typeof m.getRemoteOfficeConfig)
  process.exit(0)
}).catch((err) => {
  console.error(err)
  process.exit(1)
})
