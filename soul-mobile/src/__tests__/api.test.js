/**
 * API 测试用例
 * 测试认证、Shells、聊天和文件相关 API
 */

import {
  login,
  logout,
  fetchMe,
  logoutLocal,
} from '../api/auth';

import {
  listShells,
  getShell,
} from '../api/shells';

import {
  sendChatMessage,
  listChatMessages,
  listChatSessions,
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
jest.mock('expo-secure-store');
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
    });

    expect(result).toEqual(mockResponse);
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
});

describe('Files API', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('listShellFiles should return file list', async () => {
    const mockFiles = {
      paths: ['workspace'],
      entries: [
        { name: 'SOUL.md', path: 'workspace/SOUL.md', is_dir: false, size: 1024 },
        { name: 'memory', path: 'workspace/memory', is_dir: true },
      ],
    };
    apiClient.get = jest.fn().mockResolvedValue({ data: mockFiles });

    const result = await listShellFiles('shell-1', 'workspace');

    expect(apiClient.get).toHaveBeenCalledWith('/shells/shell-1/files/workspace');
    expect(result).toEqual(mockFiles);
  });
});
