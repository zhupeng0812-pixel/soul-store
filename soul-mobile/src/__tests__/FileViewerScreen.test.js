import React from 'react';
import { fireEvent, render, waitFor } from '@testing-library/react-native';
import { useNavigation, useRoute } from '@react-navigation/native';

import FileViewerScreen from '../screens/FileViewerScreen';
import { getShellFile } from '../api/files';

jest.mock('@react-navigation/native', () => ({
  useRoute: jest.fn(),
  useNavigation: jest.fn(),
}));

jest.mock('react-native-safe-area-context', () => ({
  SafeAreaView: ({ children }) => children,
  useSafeAreaInsets: () => ({
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
  }),
}));

jest.mock('../api/files', () => ({
  getShellFile: jest.fn(),
  putShellFile: jest.fn(),
}));

jest.mock('../contexts/ThemeContext', () => {
  const React = require('react');
  const theme = {
    colors: {
      background: '#ffffff',
      surface: '#f8fafc',
      surfaceVariant: '#e2e8f0',
      border: '#cbd5e1',
      text: '#0f172a',
      textSecondary: '#475569',
      textTertiary: '#64748b',
      primary: '#2563eb',
      error: '#dc2626',
    },
    spacing: {
      xs: 4,
      sm: 8,
      md: 16,
      lg: 24,
    },
    borderRadius: {
      xs: 4,
      md: 8,
    },
    typography: {
      body: { fontSize: 16 },
      bodySmall: { fontSize: 14 },
      h3: { fontSize: 20 },
    },
  };

  return {
    ThemeProvider: ({ children }) => children,
    useTheme: () => ({ theme }),
  };
});

jest.mock('react-native-toast-message', () => ({
  show: jest.fn(),
}));

jest.mock('react-native-markdown-display', () => {
  const React = require('react');
  const { Text } = require('react-native');
  return function MockMarkdown({ children }) {
    return <Text>{children}</Text>;
  };
});

function renderWithTheme(ui) {
  return render(ui);
}

describe('FileViewerScreen', () => {
  let consoleLogSpy;
  let navigation;

  beforeEach(() => {
    jest.clearAllMocks();
    consoleLogSpy = jest.spyOn(console, 'log').mockImplementation(() => {});
    navigation = {
      addListener: jest.fn(() => jest.fn()),
      canGoBack: jest.fn(() => true),
      goBack: jest.fn(),
      getState: jest.fn(() => ({
        routes: [
          { key: 'chat-1', name: 'Chat' },
          { key: 'browser-1', name: 'FileBrowser' },
          { key: 'viewer-1', name: 'FileViewer' },
        ],
      })),
      navigate: jest.fn(),
      reset: jest.fn(),
    };
    useNavigation.mockReturnValue(navigation);
  });

  afterEach(() => {
    consoleLogSpy.mockRestore();
  });

  test('renders text file content from chat/file navigation params', async () => {
    useRoute.mockReturnValue({
      params: {
        shellId: 'shell-1',
        filePath: 'workspace/README.md',
        fileName: 'README.md',
        fileSize: 128,
      },
    });
    getShellFile.mockResolvedValue('# Hello world');

    const { getByText } = renderWithTheme(<FileViewerScreen />);

    await waitFor(() => {
      expect(getShellFile).toHaveBeenCalledWith('shell-1', 'workspace/README.md');
      expect(getByText('# Hello world')).toBeTruthy();
      expect(getByText('编辑')).toBeTruthy();
    });
  });

  test('shows an error state instead of crashing when params are missing', async () => {
    useRoute.mockReturnValue({ params: {} });

    const { getByText } = renderWithTheme(<FileViewerScreen />);

    await waitFor(() => {
      expect(getByText('文件参数缺失')).toBeTruthy();
      expect(getByText('重试')).toBeTruthy();
    });
  });

  test('returns to file browser when opened from file management', async () => {
    useRoute.mockReturnValue({
      params: {
        shellId: 'shell-1',
        filePath: 'workspace/README.md',
        fileName: 'README.md',
        fileSize: 128,
        returnTo: 'file_browser',
        browserPath: 'workspace',
        browserShellName: 'Demo Shell',
      },
    });
    getShellFile.mockResolvedValue('# Hello world');

    const { getByText } = renderWithTheme(<FileViewerScreen />);

    await waitFor(() => {
      expect(getByText('# Hello world')).toBeTruthy();
    });

    fireEvent.press(getByText('‹'));

    expect(navigation.reset).toHaveBeenCalledWith({
      index: 1,
      routes: [
        { key: 'chat-1', name: 'Chat' },
        { key: 'browser-1', name: 'FileBrowser' },
      ],
    });
  });
});
