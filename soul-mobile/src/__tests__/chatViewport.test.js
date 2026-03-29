import {
  createDeferredScrollToBottomController,
  shouldAutoScrollMessageViewport,
} from '../utils/chatViewport';

function createAnimationFrameQueue() {
  const queue = [];

  return {
    requestAnimationFrame(callback) {
      queue.push(callback);
      return queue.length;
    },
    flushNextFrame() {
      const pending = queue.splice(0, queue.length);
      pending.forEach((callback) => callback());
    },
    flushAllFrames() {
      while (queue.length > 0) {
        this.flushNextFrame();
      }
    },
  };
}

describe('chat viewport auto-scroll controller', () => {
  test('disables auto-scroll while assistant output is streaming', () => {
    expect(typeof shouldAutoScrollMessageViewport).toBe('function');
    expect(shouldAutoScrollMessageViewport({
      hasInitialScroll: true,
      autoScrollEnabled: true,
      isStreaming: true,
    })).toBe(false);
  });

  test('does not execute a queued auto-scroll after auto-scroll is disabled', () => {
    const animationFrames = createAnimationFrameQueue();
    const scrollToEnd = jest.fn();
    const flatListRef = { current: { scrollToEnd } };
    let autoScrollEnabled = true;

    const controller = createDeferredScrollToBottomController({
      getListRef: () => flatListRef,
      getMessageCount: () => 3,
      shouldAutoScroll: () => autoScrollEnabled,
      requestAnimationFrameImpl: animationFrames.requestAnimationFrame.bind(animationFrames),
    });

    controller.scrollToBottom(false);
    autoScrollEnabled = false;
    animationFrames.flushAllFrames();

    expect(scrollToEnd).not.toHaveBeenCalled();
  });

  test('cancels queued auto-scroll requests explicitly', () => {
    const animationFrames = createAnimationFrameQueue();
    const scrollToEnd = jest.fn();
    const flatListRef = { current: { scrollToEnd } };

    const controller = createDeferredScrollToBottomController({
      getListRef: () => flatListRef,
      getMessageCount: () => 2,
      shouldAutoScroll: () => true,
      requestAnimationFrameImpl: animationFrames.requestAnimationFrame.bind(animationFrames),
    });

    controller.scrollToBottom();
    controller.cancelPendingScrollToBottom();
    animationFrames.flushAllFrames();

    expect(scrollToEnd).not.toHaveBeenCalled();
  });
});
