/** @typedef {import('../types').DesktopMessage} DesktopMessage */

import { isRemoteTraceMessage } from './remote-chat-format.mjs'

export function resolveRemoteSessionKeyAfterRefresh({
  currentSessionKey,
  restoredSessionKey,
  remoteSessionKeys,
  preserveMissingCurrentSession = false,
}) {
  const availableKeys = Array.isArray(remoteSessionKeys)
    ? remoteSessionKeys.filter((item) => typeof item === 'string' && item)
    : []

  if (
    currentSessionKey &&
    (availableKeys.includes(currentSessionKey) || preserveMissingCurrentSession)
  ) {
    return currentSessionKey
  }

  if (restoredSessionKey && availableKeys.includes(restoredSessionKey)) {
    return restoredSessionKey
  }

  return availableKeys[0] || ''
}

export function shouldRefreshRemoteSessionAfterSwitch({
  previousSessionKey,
  nextSessionKey,
  pendingReplySessionKey,
  activeStreamSessionKey,
  awaitingRemoteReply = false,
  sending = false,
  liveRemoteReply = '',
  streamStatus = 'idle',
}) {
  const previousKey = String(previousSessionKey || '').trim()
  const nextKey = String(nextSessionKey || '').trim()
  if (!previousKey || previousKey === nextKey) {
    return false
  }

  if (String(pendingReplySessionKey || '').trim() === previousKey) {
    return true
  }

  if (String(activeStreamSessionKey || '').trim() !== previousKey) {
    return false
  }

  return Boolean(
    awaitingRemoteReply ||
    sending ||
    String(liveRemoteReply || '').trim() ||
    streamStatus === 'connecting' ||
    streamStatus === 'connected',
  )
}

export function isRemoteChatViewportNearBottom({
  scrollTop,
  clientHeight,
  scrollHeight,
  thresholdPx = 96,
}) {
  const normalizedScrollTop = Number(scrollTop)
  const normalizedClientHeight = Number(clientHeight)
  const normalizedScrollHeight = Number(scrollHeight)
  const normalizedThreshold = Number(thresholdPx)

  if (
    !Number.isFinite(normalizedScrollTop) ||
    !Number.isFinite(normalizedClientHeight) ||
    !Number.isFinite(normalizedScrollHeight)
  ) {
    return true
  }

  const remainingDistance = normalizedScrollHeight - normalizedScrollTop - normalizedClientHeight
  return remainingDistance <= (Number.isFinite(normalizedThreshold) ? normalizedThreshold : 96)
}

const MESSAGE_EQUIVALENCE_WINDOW_MS = 30_000
function toTimestamp(value) {
  const timestamp = Date.parse(String(value || ''))
  return Number.isFinite(timestamp) ? timestamp : null
}

function buildAttachmentSignature(attachments = []) {
  return attachments
    .map((attachment) =>
      [
        attachment.type || 'file',
        attachment.path || '',
        attachment.name || '',
        Number.isFinite(attachment.size) ? attachment.size : '',
      ].join(':'),
    )
    .sort()
    .join('|')
}

function buildMessageSignature(message) {
  return [
    message.role || '',
    String(message.content || '').trim(),
    buildAttachmentSignature(message.attachments),
  ].join('::')
}

/**
 * @param {DesktopMessage[]} [fetchedMessages=[]]
 * @param {DesktopMessage[]} [localMessages=[]]
 * @returns {DesktopMessage[]}
 */
export function mergeRemoteChatMessages(fetchedMessages = [], localMessages = []) {
  if (!Array.isArray(fetchedMessages) || fetchedMessages.length === 0) {
    return Array.isArray(localMessages) ? [...localMessages] : []
  }
  if (!Array.isArray(localMessages) || localMessages.length === 0) {
    return [...fetchedMessages]
  }

  const fetchedIds = new Set(
    fetchedMessages.map((message) => String(message?.messageId || '')).filter(Boolean),
  )
  const fetchedSignatureTimes = new Map()
  let earliestFetchedAt = null
  let latestFetchedAt = null

  for (const message of fetchedMessages) {
    const signature = buildMessageSignature(message)
    const timestamp = toTimestamp(message.createdAt)
    if (timestamp != null) {
      earliestFetchedAt = earliestFetchedAt == null ? timestamp : Math.min(earliestFetchedAt, timestamp)
      latestFetchedAt = latestFetchedAt == null ? timestamp : Math.max(latestFetchedAt, timestamp)
      const bucket = fetchedSignatureTimes.get(signature) || []
      bucket.push(timestamp)
      fetchedSignatureTimes.set(signature, bucket)
    }
  }

  const preservedLocalMessages = []
  for (const message of localMessages) {
    const messageId = String(message?.messageId || '')
    if (messageId && fetchedIds.has(messageId)) {
      continue
    }

    if (isRemoteTraceMessage(message)) {
      preservedLocalMessages.push(message)
      continue
    }

    const signature = buildMessageSignature(message)
    const localTimestamp = toTimestamp(message.createdAt)
    const duplicateTimestamps = fetchedSignatureTimes.get(signature) || []
    const hasEquivalentFetchedMessage =
      duplicateTimestamps.length > 0 &&
      (localTimestamp == null ||
        duplicateTimestamps.some(
          (timestamp) => Math.abs(timestamp - localTimestamp) <= MESSAGE_EQUIVALENCE_WINDOW_MS,
        ))
    if (hasEquivalentFetchedMessage) {
      continue
    }

    const isOlderLoadedHistory =
      earliestFetchedAt != null && localTimestamp != null && localTimestamp <= earliestFetchedAt
    if (
      latestFetchedAt == null ||
      localTimestamp == null ||
      localTimestamp >= latestFetchedAt ||
      isOlderLoadedHistory
    ) {
      preservedLocalMessages.push(message)
    }
  }

  return [...fetchedMessages, ...preservedLocalMessages]
    .map((message, index) => ({ message, index }))
    .sort((left, right) => {
      const leftTimestamp = toTimestamp(left.message.createdAt)
      const rightTimestamp = toTimestamp(right.message.createdAt)
      if (leftTimestamp == null && rightTimestamp == null) return left.index - right.index
      if (leftTimestamp == null) return 1
      if (rightTimestamp == null) return -1
      if (leftTimestamp === rightTimestamp) return left.index - right.index
      return leftTimestamp - rightTimestamp
    })
    .map((entry) => entry.message)
}

/**
 * @param {{
 *   incomingSessionKey: string,
 *   loadedSessionKey: string,
 *   fetchedMessages?: DesktopMessage[],
 *   localMessages?: DesktopMessage[],
 * }} params
 * @returns {DesktopMessage[]}
 */
export function resolveRemoteChatMessagesForSession({
  incomingSessionKey,
  loadedSessionKey,
  fetchedMessages = [],
  localMessages = [],
}) {
  if (!incomingSessionKey || !loadedSessionKey || incomingSessionKey !== loadedSessionKey) {
    return Array.isArray(fetchedMessages) ? [...fetchedMessages] : []
  }
  return mergeRemoteChatMessages(fetchedMessages, localMessages)
}
