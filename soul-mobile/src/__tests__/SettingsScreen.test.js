import React from 'react';
import { Alert } from 'react-native';
import { fireEvent, render, waitFor } from '@testing-library/react-native';
import Toast from 'react-native-toast-message';

import SettingsScreen from '../screens/SettingsScreen';

const mockUser = {
  username: 'tester',
  display_name: 'Test User',
  email: 'tester@example.com',
  type: 'admin',
  org_id: 'org-001',
};

const mockLogout = jest.fn();
const mockSetTheme = jest.fn();

const theme = {
  colors: {
    primary: '#16a34a',
    primaryDark: '#15803d',
    primarySoft: 'rgba(22, 163, 74, 0.14)',
    background: '#ffffff',
    surface: '#f3f8f3',
    surfaceVariant: '#e9f3eb',
    text: '#0d1b12',
    textSecondary: '#516456',
    textTertiary: '#78917c',
    border: 'rgba(21, 101, 52, 0.14)',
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
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('renders user profile information', () => {
    const { getAllByText, getByText } = render(<SettingsScreen />);

    expect(getAllByText('Test User').length).toBeGreaterThanOrEqual(1);
    expect(getByText('@tester')).toBeTruthy();
  });

  test('renders account info section', () => {
    const { getByText } = render(<SettingsScreen />);

    expect(getByText('账户信息')).toBeTruthy();
    expect(getByText('tester')).toBeTruthy();
    expect(getByText('tester@example.com')).toBeTruthy();
  });

  test('selects theme mode', async () => {
    const { getByText } = render(<SettingsScreen />);

    fireEvent.press(getByText('深色模式'));

    await waitFor(() => {
      expect(mockSetTheme).toHaveBeenCalledWith('dark');
      expect(Toast.show).toHaveBeenCalledWith(expect.objectContaining({
        text1: '外观已更新',
      }));
    });
  });

  test('shows logout confirmation', () => {
    const alertSpy = jest.spyOn(Alert, 'alert');
    const { getByText } = render(<SettingsScreen />);

    fireEvent.press(getByText('退出登录'));

    expect(alertSpy).toHaveBeenCalledWith(
      '确认退出',
      expect.any(String),
      expect.any(Array),
    );

    alertSpy.mockRestore();
  });
});
