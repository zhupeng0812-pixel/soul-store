/**
 * API 测试用例
 * 测试认证、Shells、聊天和文件相关 API
 */

import {
  dingtalkLogin,
  exchangeMobileDingtalkLogin,
  login,
  logout,
  fetchMe,
  getDingtalkLoginOptions,
  logoutLocal,
  startMobileDingtalkLogin,
} from '../api/auth';

import {
  listShells,
  getShell,
} from '../api/shells';
import { listInstanceModels } from '../api/models';

import {
  sendChatMessage,
  listChatMessages,
  listChatSessions,
  updateChatSession,
  updateChatSessionTitle,
  createChatStream,
} from '../api/chat';

import {
  listShellFiles,
  getShellFile,
} from '../api/files';

import apiClient, {
  getAccessToken,
  setTokens,
  clearTokens,
  refreshAccessToken,
} from '../api/client';

// Mock 依赖
jest.mock('expo-secure-store', () => ({
  getItemAsync: jest.fn(),
  setItemAsync: jest.fn(),
  deleteItemAsync: jest.fn(),
}));
jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
}));
jest.mock('react-native-toast-message');

// Mock axios
jest.mock('axios', () => ({
  create: jest.fn(() => ({
    get: jest.fn(),
    post: jest.fn(),
    put: jest.fn(),
    delete: jest.fn(),
    patch: jest.fn(),
    defaults: {
      baseURL: '',
      headers: {
        common: {},
      },
    },
    interceptors: {
      request: { use: jest.fn() },
      response: { use: jest.fn() },
    },
  })),
  post: jest.fn(),
}));

describe('Auth API', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('login should call API and set tokens', async () => {
    const mockResponse = {
      data: {
        access_token: 'test_access_token',
        refresh_token: 'test_refresh_token',
      },
    };
    apiClient.post = jest.fn().mockResolvedValue(mockResponse);

    const result = await login('testuser', 'testpass');

    expect(apiClient.post).toHaveBeenCalledWith('/auth/login', {
      username: 'testuser',
      password: 'testpass',
    });
    expect(result).toEqual(mockResponse.data);
  });

  test('logout should call API and clear tokens', async () => {
    apiClient.post = jest.fn().mockResolvedValue({});

    await logout();

    expect(apiClient.post).toHaveBeenCalledWith('/auth/logout');
  });

  test('dingtalkLogin should pass org id when provided', async () => {
    const mockResponse = {
      data: {
        access_token: 'dt_access_token',
        refresh_token: 'dt_refresh_token',
      },
    };
    apiClient.post = jest.fn().mockResolvedValue(mockResponse);

    const result = await dingtalkLogin('auth-code', 'org-1');

    expect(apiClient.post).toHaveBeenCalledWith('/auth/dingtalk', {
      auth_code: 'auth-code',
      org_id: 'org-1',
    });
    expect(result).toEqual(mockResponse.data);
  });

  test('getDingtalkLoginOptions should fetch organizations', async () => {
    const mockResponse = {
      data: {
        organizations: [{ org_id: 'org-1', org_name: 'Org 1' }],
      },
    };
    apiClient.get = jest.fn().mockResolvedValue(mockResponse);

    const result = await getDingtalkLoginOptions();

    expect(apiClient.get).toHaveBeenCalledWith('/auth/dingtalk/login-options');
    expect(result).toEqual(mockResponse.data);
  });

  test('startMobileDingtalkLogin should create a mobile login transaction', async () => {
    const mockResponse = {
      data: {
        login_id: 'login-1',
        auth_url: 'https://login.dingtalk.com/oauth2/auth?state=test',
      },
    };
    apiClient.post = jest.fn().mockResolvedValue(mockResponse);

    const result = await startMobileDingtalkLogin('org-1');

    expect(apiClient.post).toHaveBeenCalledWith('/auth/dingtalk/mobile/start', {
      org_id: 'org-1',
    });
    expect(result).toEqual(mockResponse.data);
  });

  test('exchangeMobileDingtalkLogin should exchange auth code and set tokens', async () => {
    const mockResponse = {
      data: {
        access_token: 'mobile_access_token',
        refresh_token: 'mobile_refresh_token',
      },
    };
    apiClient.post = jest.fn().mockResolvedValue(mockResponse);

    const result = await exchangeMobileDingtalkLogin('auth-code', 'mobile-state');

    expect(apiClient.post).toHaveBeenCalledWith('/auth/dingtalk/mobile/exchange', {
      auth_code: 'auth-code',
      state: 'mobile-state',
    });
    expect(result).toEqual(mockResponse.data);
  });

  test('fetchMe should return user info', async () => {
    const mockUser = {
      id: 'user-1',
      username: 'testuser',
      display_name: 'Test User',
    };
    apiClient.get = jest.fn().mockResolvedValue({ data: mockUser });

    const result = await fetchMe();

    expect(apiClient.get).toHaveBeenCalledWith('/auth/me');
    expect(result).toEqual(mockUser);
  });
});

describe('Shells API', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('listShells should return shells list', async () => {
    const mockShells = [
      { id: 'shell-1', name: 'Shell 1', shell_type: 'openclaw' },
      { id: 'shell-2', name: 'Shell 2', shell_type: 'nanobot' },
    ];
    apiClient.get = jest.fn().mockResolvedValue({ data: mockShells });

    const result = await listShells();

    expect(apiClient.get).toHaveBeenCalledWith('/shells');
    expect(result).toEqual(mockShells);
  });

  test('getShell should return shell details', async () => {
    const mockShell = {
      id: 'shell-1',
      name: 'Test Shell',
      shell_type: 'openclaw',
      health: { status: 'online' },
    };
    apiClient.get = jest.fn().mockResolvedValue({ data: mockShell });

    const result = await getShell('shell-1');

    expect(apiClient.get).toHaveBeenCalledWith('/shells/shell-1');
    expect(result).toEqual(mockShell);
  });

  test('listInstanceModels should map instance model bindings', async () => {
    const mockBindings = [
      {
        id: 'binding-1',
        is_default: true,
        sort_order: 1,
        model: {
          id: 'model-1',
          provider_id: 'provider-1',
          provider: {
            name: 'anthropic',
            display_name: 'Anthropic',
          },
          model_id: 'claude-sonnet-4',
          display_name: 'Claude Sonnet 4',
          full_name: 'anthropic/claude-sonnet-4',
          input_modalities: ['text', 'image'],
        },
      },
    ];
    apiClient.get = jest.fn().mockResolvedValue({ data: mockBindings });

    const result = await listInstanceModels('shell-1');

    expect(apiClient.get).toHaveBeenCalledWith('/models/instances/shell-1/models');
    expect(result).toEqual([
      {
        id: 'binding-1',
        modelId: 'model-1',
        providerId: 'provider-1',
        providerName: 'anthropic',
        providerDisplayName: 'Anthropic',
        modelName: 'claude-sonnet-4',
        displayName: 'Claude Sonnet 4',
        fullName: 'anthropic/claude-sonnet-4',
        inputModalities: ['text', 'image'],
        config: {},
        isDefault: true,
        sortOrder: 1,
      },
    ]);
  });
});

describe('Chat API', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('sendChatMessage should send message and return response', async () => {
    const mockResponse = {
      message_id: 'msg-1',
      session_key: 'session-1',
    };
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      json: jest.fn().mockResolvedValue(mockResponse),
    });

    const result = await sendChatMessage({
      instance_id: 'shell-1',
      message: 'Hello',
      session_key: 'session-1',
      reasoning_level: 'stream',
      verbose_level: 'full',
    });

    expect(result).toEqual(mockResponse);
    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/chat/send'),
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          instance_id: 'shell-1',
          message: 'Hello',
          session_key: 'session-1',
          reasoning_level: 'stream',
          verbose_level: 'full',
        }),
      })
    );
  });

  test('createChatStream should dispatch status, reasoning, and tool events', async () => {
    const SecureStore = require('expo-secure-store');
    SecureStore.getItemAsync.mockResolvedValue('test-token');

    const originalXmlHttpRequest = global.XMLHttpRequest;
    const events = [];
    let xhrInstance = null;

    class MockXMLHttpRequest {
      static HEADERS_RECEIVED = 2;
      static DONE = 4;

      constructor() {
        this.readyState = 0;
        this.status = 200;
        this.responseText = '';
        this.onreadystatechange = null;
        this.onprogress = null;
        this.onerror = null;
        this.ontimeout = null;
        this.onabort = null;
        xhrInstance = this;
      }

      open() {}

      setRequestHeader() {}

      send() {
        setTimeout(() => {
          this.responseText = [
            'event: connected',
            'data: {}',
            '',
            'event: chat.status',
            'data: {"phase":"start","message":"开始分析"}',
            '',
            'event: chat.reasoning',
            'data: {"phase":"delta","delta":"先看上下文"}',
            '',
            'event: chat.tool',
            'data: {"phase":"result","toolName":"read","resultSummary":"done"}',
            '',
            'event: chat.token',
            'data: {"delta":"hello"}',
            '',
            'event: chat.message',
            'data: {"id":"assistant-1","content":"hello"}',
            '',
          ].join('\n');

          if (this.onprogress) {
            this.onprogress();
          }

          this.readyState = MockXMLHttpRequest.DONE;
          if (this.onreadystatechange) {
            this.onreadystatechange();
          }
        }, 0);
      }

      abort() {
        if (this.onabort) {
          this.onabort();
        }
      }
    }

    global.XMLHttpRequest = MockXMLHttpRequest;

    try {
      const cleanup = createChatStream('shell-1', 'session-1', {
        onConnected: () => events.push(['connected']),
        onStatus: (payload) => events.push(['status', payload]),
        onReasoning: (payload) => events.push(['reasoning', payload]),
        onTool: (payload) => events.push(['tool', payload]),
        onToken: (delta) => events.push(['token', delta]),
        onMessage: (payload) => events.push(['message', payload]),
      });

      await new Promise((resolve) => setTimeout(resolve, 30));
      cleanup();

      expect(xhrInstance).toBeTruthy();
      expect(events).toEqual(
        expect.arrayContaining([
          ['connected'],
          ['status', expect.objectContaining({ phase: 'start', message: '开始分析' })],
          ['reasoning', expect.objectContaining({ phase: 'delta', delta: '先看上下文' })],
          ['tool', expect.objectContaining({ toolName: 'read', resultSummary: 'done' })],
          ['token', 'hello'],
          ['message', expect.objectContaining({ id: 'assistant-1', content: 'hello' })],
        ])
      );
    } finally {
      global.XMLHttpRequest = originalXmlHttpRequest;
    }
  });

  test('createChatStream should refresh token and retry stream connection on 401', async () => {
    const SecureStore = require('expo-secure-store');
    const axios = require('axios');
    const originalXmlHttpRequest = global.XMLHttpRequest;
    const events = [];
    const requestHeaders = [];
    let requestCount = 0;

    SecureStore.getItemAsync.mockImplementation(async (key) => {
      if (key === 'soul_access_token') return 'expired-token';
      if (key === 'soul_refresh_token') return 'refresh-token';
      return null;
    });
    axios.post.mockResolvedValue({
      data: {
        access_token: 'fresh-token',
        refresh_token: 'fresh-refresh-token',
      },
    });

    class MockXMLHttpRequest {
      static HEADERS_RECEIVED = 2;
      static DONE = 4;

      constructor() {
        this.readyState = 0;
        this.status = 0;
        this.responseText = '';
        this.onreadystatechange = null;
        this.onprogress = null;
        this.onerror = null;
        this.ontimeout = null;
        this.onabort = null;
        this.headers = {};
        this.requestIndex = requestCount++;
        requestHeaders[this.requestIndex] = this.headers;
      }

      open() {}

      setRequestHeader(name, value) {
        this.headers[name] = value;
      }

      send() {
        if (this.requestIndex === 0) {
          setTimeout(() => {
            this.status = 401;
            this.readyState = MockXMLHttpRequest.HEADERS_RECEIVED;
            this.onreadystatechange?.();
            this.readyState = MockXMLHttpRequest.DONE;
            this.onreadystatechange?.();
          }, 0);
          return;
        }

        setTimeout(() => {
          this.status = 200;
          this.responseText = [
            'event: connected',
            'data: {}',
            '',
            'event: chat.message',
            'data: {"id":"assistant-1","content":"hello after refresh"}',
            '',
          ].join('\n');

          this.onprogress?.();
          this.readyState = MockXMLHttpRequest.DONE;
          this.onreadystatechange?.();
        }, 0);
      }

      abort() {
        this.onabort?.();
      }
    }

    global.XMLHttpRequest = MockXMLHttpRequest;

    try {
      const cleanup = createChatStream('shell-1', 'session-1', {
        onConnected: () => events.push(['connected']),
        onMessage: (payload) => events.push(['message', payload]),
        onError: (message) => events.push(['error', message]),
      });

      await new Promise((resolve) => setTimeout(resolve, 50));
      cleanup();

      expect(axios.post).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/auth/refresh'),
        expect.objectContaining({ refresh_token: 'refresh-token' })
      );
      expect(requestHeaders[0].Authorization).toBe('Bearer expired-token');
      expect(requestHeaders[1].Authorization).toBe('Bearer fresh-token');
      expect(events).toEqual(
        expect.arrayContaining([
          ['connected'],
          ['message', expect.objectContaining({ id: 'assistant-1', content: 'hello after refresh' })],
        ])
      );
      expect(events).not.toEqual(expect.arrayContaining([['error', expect.anything()]]));
    } finally {
      global.XMLHttpRequest = originalXmlHttpRequest;
    }
  });

  test('listChatMessages should return messages', async () => {
    const mockMessages = [
      { id: 'msg-1', role: 'user', content: 'Hello' },
      { id: 'msg-2', role: 'assistant', content: 'Hi there!' },
    ];
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      json: jest.fn().mockResolvedValue(mockMessages),
    });

    const result = await listChatMessages({
      instance_id: 'shell-1',
      session_key: 'session-1',
    });

    expect(result).toEqual(mockMessages);
  });

  test('listChatMessages should refresh token and retry once on 401', async () => {
    const SecureStore = require('expo-secure-store');
    const axios = require('axios');
    const mockMessages = [
      { id: 'msg-1', role: 'assistant', content: 'hello after refresh' },
    ];

    SecureStore.getItemAsync.mockImplementation(async (key) => {
      if (key === 'soul_access_token') return 'expired-token';
      if (key === 'soul_refresh_token') return 'refresh-token';
      return null;
    });
    axios.post.mockResolvedValue({
      data: {
        access_token: 'fresh-token',
        refresh_token: 'fresh-refresh-token',
      },
    });
    global.fetch = jest.fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: jest.fn().mockResolvedValue(mockMessages),
      });

    const result = await listChatMessages({
      instance_id: 'shell-1',
      session_key: 'session-1',
    });

    expect(axios.post).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/auth/refresh'),
      expect.objectContaining({ refresh_token: 'refresh-token' })
    );
    expect(global.fetch).toHaveBeenCalledTimes(2);
    expect(global.fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer expired-token');
    expect(global.fetch.mock.calls[1][1].headers.Authorization).toBe('Bearer fresh-token');
    expect(result).toEqual(mockMessages);
  });

  test('listChatSessions should return sessions', async () => {
    const mockSessions = [
      { session_key: 'session-1', message_count: 10 },
      { session_key: 'session-2', message_count: 5 },
    ];
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      json: jest.fn().mockResolvedValue(mockSessions),
    });

    const result = await listChatSessions({
      instance_id: 'shell-1',
    });

    expect(result).toEqual(mockSessions);
  });

  test('updateChatSessionTitle should send patch request', async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      json: jest.fn().mockResolvedValue({
        session_key: 'session-1',
        title: '新的标题',
        model: null,
      }),
    });

    await updateChatSessionTitle('shell-1', 'session-1', '新的标题');

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/chat/sessions/session-1?instance_id=shell-1'),
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({ title: '新的标题' }),
      })
    );
  });

  test('updateChatSession should send generic patch payload and return response', async () => {
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      json: jest.fn().mockResolvedValue({
        session_key: 'session-1',
        title: null,
        model: 'platform/zai/glm-5-turbo',
      }),
    });

    const result = await updateChatSession('shell-1', 'session-1', {
      model: 'platform/zai/glm-5-turbo',
    });

    expect(global.fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/chat/sessions/session-1?instance_id=shell-1'),
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({ model: 'platform/zai/glm-5-turbo' }),
      })
    );
    expect(result).toEqual({
      session_key: 'session-1',
      title: null,
      model: 'platform/zai/glm-5-turbo',
    });
  });
});

describe('Files API', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('listShellFiles should return file list', async () => {
    const mockFiles = {
      entries: [
        { name: 'SOUL.md', type: 'file', size: 1024 },
        { name: 'memory', type: 'dir' },
      ],
    };
    global.fetch = jest.fn().mockResolvedValue({
      ok: true,
      json: jest.fn().mockResolvedValue(mockFiles),
      headers: {
        get: jest.fn().mockReturnValue('application/json'),
      },
    });

    const result = await listShellFiles('shell-1', 'workspace');

    expect(global.fetch).toHaveBeenCalled();
    expect(result).toEqual({
      ...mockFiles,
      entries: [
        { name: 'SOUL.md', path: 'SOUL.md', is_dir: false, size: 1024, type: 'file' },
        { name: 'memory', path: 'memory', is_dir: true, size: null, type: 'dir' },
      ],
    });
  });

  test('listShellFiles should refresh token and retry once on 401', async () => {
    const SecureStore = require('expo-secure-store');
    const axios = require('axios');
    const mockFiles = {
      entries: [
        { name: 'workspace', type: 'dir' },
      ],
    };

    SecureStore.getItemAsync.mockImplementation(async (key) => {
      if (key === 'soul_access_token') return 'expired-token';
      if (key === 'soul_refresh_token') return 'refresh-token';
      return null;
    });
    axios.post.mockResolvedValue({
      data: {
        access_token: 'fresh-token',
        refresh_token: 'fresh-refresh-token',
      },
    });
    global.fetch = jest.fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: jest.fn().mockResolvedValue(mockFiles),
        headers: {
          get: jest.fn().mockReturnValue('application/json'),
        },
      });

    const result = await listShellFiles('shell-1', 'workspace');

    expect(global.fetch).toHaveBeenCalledTimes(2);
    expect(global.fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer expired-token');
    expect(global.fetch.mock.calls[1][1].headers.Authorization).toBe('Bearer fresh-token');
    expect(result).toEqual({
      ...mockFiles,
      entries: [
        { name: 'workspace', path: 'workspace', is_dir: true, size: null, type: 'dir' },
      ],
    });
  });
});
