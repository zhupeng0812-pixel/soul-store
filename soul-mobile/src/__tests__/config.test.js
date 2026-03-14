describe('config API base url resolution', () => {
  const originalEnv = process.env;

  beforeEach(() => {
    jest.resetModules();
    process.env = { ...originalEnv };
    delete global.window;
  });

  afterEach(() => {
    process.env = originalEnv;
    jest.resetModules();
    jest.unmock('react-native');
    jest.unmock('expo-constants');
    delete global.window;
  });

  test('uses current web host with soulstore-core port when explicit API url is not configured', () => {
    delete process.env.EXPO_PUBLIC_API_URL;
    process.env.EXPO_PUBLIC_SERVER_URL = 'http://192.168.31.197:5174';
    process.env.EXPO_PUBLIC_API_PORT = '8000';

    global.window = {
      location: {
        origin: 'https://console.example.com:5174',
      },
    };

    jest.doMock('react-native', () => ({
      NativeModules: {},
      Platform: { OS: 'web' },
    }));
    jest.doMock('expo-constants', () => ({
      expoConfig: {
        extra: {
          soulstoreCoreApiPort: '9100',
        },
      },
    }));

    jest.isolateModules(() => {
      const { API_BASE_URL } = require('../constants/config');
      expect(API_BASE_URL).toBe('https://console.example.com:9100');
    });
  });

  test('keeps native server-to-api port derivation for Expo devices', () => {
    delete process.env.EXPO_PUBLIC_API_URL;
    process.env.EXPO_PUBLIC_SERVER_URL = 'http://10.0.0.8:5174';
    delete process.env.EXPO_PUBLIC_API_PORT;

    jest.doMock('react-native', () => ({
      NativeModules: {
        SourceCode: {
          scriptURL: 'http://10.0.0.8:8081/index.bundle?platform=ios',
        },
      },
      Platform: { OS: 'ios' },
    }));
    jest.doMock('expo-constants', () => ({
      expoConfig: {
        extra: {
          soulstoreCoreApiPort: '9000',
        },
      },
    }));

    jest.isolateModules(() => {
      const { API_BASE_URL } = require('../constants/config');
      expect(API_BASE_URL).toBe('http://10.0.0.8:9000');
    });
  });

  test('prefers configured mobile DingTalk scheme for deep link callback', () => {
    process.env.EXPO_PUBLIC_MOBILE_DINGTALK_SCHEME = 'soulmobile-dev';

    jest.doMock('react-native', () => ({
      NativeModules: {},
      Platform: { OS: 'android' },
    }));
    jest.doMock('expo-constants', () => ({
      expoConfig: {
        scheme: 'soulmobile',
      },
    }));

    jest.isolateModules(() => {
      const {
        MOBILE_DINGTALK_CALLBACK_URL,
        MOBILE_DINGTALK_SCHEME,
      } = require('../constants/config');
      expect(MOBILE_DINGTALK_SCHEME).toBe('soulmobile-dev');
      expect(MOBILE_DINGTALK_CALLBACK_URL).toBe('soulmobile-dev://auth/dingtalk');
    });
  });
});
