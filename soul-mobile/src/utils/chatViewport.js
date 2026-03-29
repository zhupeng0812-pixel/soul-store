export function getDistanceFromBottom(nativeEvent) {
  const contentHeight = nativeEvent?.contentSize?.height ?? 0;
  const visibleHeight = nativeEvent?.layoutMeasurement?.height ?? 0;
  const offsetY = nativeEvent?.contentOffset?.y ?? 0;
  return Math.max(0, contentHeight - visibleHeight - offsetY);
}

export function shouldAutoScrollMessageViewport({
  hasInitialScroll,
  autoScrollEnabled,
  isStreaming,
}) {
  return !isStreaming && (!hasInitialScroll || autoScrollEnabled);
}

export function createDeferredScrollToBottomController({
  getListRef,
  getMessageCount,
  shouldAutoScroll,
  requestAnimationFrameImpl = requestAnimationFrame,
}) {
  let scheduledScrollToken = 0;

  function hasScrollableList() {
    return Boolean(getListRef?.()?.current);
  }

  function cancelPendingScrollToBottom() {
    scheduledScrollToken += 1;
  }

  function scrollToBottom(animated = true, options = {}) {
    const { force = false } = options;

    if (!hasScrollableList() || getMessageCount?.() === 0) {
      return;
    }

    if (!force && !shouldAutoScroll?.()) {
      return;
    }

    const nextToken = scheduledScrollToken + 1;
    scheduledScrollToken = nextToken;

    requestAnimationFrameImpl(() => {
      requestAnimationFrameImpl(() => {
        if (nextToken !== scheduledScrollToken) {
          return;
        }

        if (!hasScrollableList() || getMessageCount?.() === 0) {
          return;
        }

        if (!force && !shouldAutoScroll?.()) {
          return;
        }

        getListRef?.()?.current?.scrollToEnd({ animated });
      });
    });
  }

  return {
    cancelPendingScrollToBottom,
    scrollToBottom,
  };
}
