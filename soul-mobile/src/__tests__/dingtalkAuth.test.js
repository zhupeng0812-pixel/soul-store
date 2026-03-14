describe('dingtalk auth native bridge', () => {
  beforeEach(() => {
    jest.resetModules();
    jest.clearAllMocks();
  });

  afterEach(() => {
    jest.resetModules();
    jest.unmock('react-native');
  });

  test('reports unsupported when native module is absent', async () => {
    jest.doMock('react-native', () => ({
      NativeModules: {},
      Platform: { OS: 'android' },
    }));

    await jest.isolateModulesAsync(async () => {
      const {
        consumePendingDingtalkSdkResult,
        getDingtalkSdkStatus,
        isDingtalkSdkLoginSupported,
      } = require('../native/dingtalkAuth');

      expect(isDingtalkSdkLoginSupported()).toBe(false);
      expect(await getDingtalkSdkStatus()).toEqual({
        available: false,
        installed: false,
        supportedApi: false,
      });
      expect(await consumePendingDingtalkSdkResult()).toBeNull();
    });
  });

  test('delegates Android SDK calls to native module', async () => {
    const startLogin = jest.fn().mockResolvedValue({ started: true });
    const consumePendingResult = jest.fn().mockResolvedValue({ authCode: 'code-1' });
    const getSdkStatus = jest.fn().mockResolvedValue({
      available: true,
      installed: true,
      supportedApi: true,
    });

    jest.doMock('react-native', () => ({
      NativeModules: {
        DingTalkAuth: {
          startLogin,
          consumePendingResult,
          getSdkStatus,
        },
      },
      Platform: { OS: 'android' },
    }));

    await jest.isolateModulesAsync(async () => {
      const {
        consumePendingDingtalkSdkResult,
        getDingtalkSdkStatus: loadSdkStatus,
        isDingtalkSdkLoginSupported,
        startDingtalkSdkLogin,
      } = require('../native/dingtalkAuth');

      expect(isDingtalkSdkLoginSupported()).toBe(true);
      expect(await loadSdkStatus()).toEqual({
        available: true,
        installed: true,
        supportedApi: true,
      });
      expect(await startDingtalkSdkLogin({ appId: 'ding-app' })).toEqual({ started: true });
      expect(startLogin).toHaveBeenCalledWith({ appId: 'ding-app' });
      expect(await consumePendingDingtalkSdkResult()).toEqual({ authCode: 'code-1' });
    });
  });
});
