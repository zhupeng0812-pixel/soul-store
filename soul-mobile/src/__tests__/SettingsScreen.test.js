import React from 'react';
import { Share } from 'react-native';
import { fireEvent, render, waitFor } from '@testing-library/react-native';
import * as Clipboard from 'expo-clipboard';
import Toast from 'react-native-toast-message';

import SettingsScreen from '../screens/SettingsScreen';

const mockUser = {
  username: 'tester',
  display_name: 'Test User',
  email: 'tester@example.com',
  type: 'admin',
  org_id: 'org-001',
};

const mockRefreshUser = jest.fn();
const mockLogout = jest.fn();
const mockSetTheme = jest.fn();

const theme = {
  colors: {
    primary: '#6366f1',
    background: '#ffffff',
    surface: '#f9fafb',
    surfaceVariant: '#f3f4f6',
    text: '#111827',
    textSecondary: '#6b7280',
    textTertiary: '#9ca3af',
    border: '#e5e7eb',
    error: '#ef4444',
    info: '#3b82f6',
  },
  spacing: {
    xs: 4,
    sm: 8,
    md: 16,
    lg: 24,
    xl: 32,
  },
  borderRadius: {
    md: 8,
    lg: 12,
    xl: 16,
  },
  typography: {
    h3: { fontSize: 20, fontWeight: '600' },
    body: { fontSize: 16 },
    bodySmall: { fontSize: 14 },
    caption: { fontSize: 12 },
  },
};

jest.mock('expo-clipboard', () => ({
  setStringAsync: jest.fn(),
}));

jest.mock('@react-native-async-storage/async-storage', () => ({
  getItem: jest.fn(),
  setItem: jest.fn(),
  removeItem: jest.fn(),
}));

jest.mock('react-native-toast-message', () => ({
  show: jest.fn(),
}));

jest.mock('react-native-safe-area-context', () => ({
  useSafeAreaInsets: () => ({
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
  }),
}));

jest.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({
    user: mockUser,
    logout: mockLogout,
    refreshUser: mockRefreshUser,
    isLoggedIn: true,
  }),
}));

jest.mock('../contexts/ThemeContext', () => ({
  useTheme: () => ({
    theme,
    isDark: false,
    themeMode: 'system',
    setTheme: mockSetTheme,
  }),
}));

describe('SettingsScreen', () => {
  let shareSpy;

  beforeEach(() => {
    jest.clearAllMocks();
    mockRefreshUser.mockResolvedValue(mockUser);
    shareSpy = jest.spyOn(Share, 'share').mockResolvedValue({});
  });

  afterEach(() => {
    shareSpy.mockRestore();
  });

  test('copies account field values when info rows are pressed', async () => {
    const { getByTestId } = render(<SettingsScreen />);

    fireEvent.press(getByTestId('info-row-username'));

    await waitFor(() => {
      expect(Clipboard.setStringAsync).toHaveBeenCalledWith('tester');
      expect(Toast.show).toHaveBeenCalledWith(expect.objectContaining({
        text1: '用户名已复制',
      }));
    });
  });

  test('shares diagnostics from settings actions', async () => {
    const { getByTestId } = render(<SettingsScreen />);

    fireEvent.press(getByTestId('action-share-diagnostics'));

    await waitFor(() => {
      expect(shareSpy).toHaveBeenCalledWith(expect.objectContaining({
        title: 'SoulStore 诊断信息',
        message: expect.stringContaining('User: tester'),
      }));
      expect(Toast.show).toHaveBeenCalledWith(expect.objectContaining({
        text1: '诊断信息已发起分享',
      }));
    });
  });
});
