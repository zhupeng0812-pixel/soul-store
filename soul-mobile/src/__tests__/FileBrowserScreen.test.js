import React from 'react';
import { fireEvent, render, waitFor } from '@testing-library/react-native';
import { useNavigation, useRoute } from '@react-navigation/native';

import FileBrowserScreen from '../screens/FileBrowserScreen';
import { listShellFiles } from '../api/files';

jest.mock('@react-navigation/native', () => ({
  useRoute: jest.fn(),
  useNavigation: jest.fn(),
}));

jest.mock('react-native-safe-area-context', () => ({
  SafeAreaView: ({ children }) => children,
}));

jest.mock('expo-document-picker', () => ({
  getDocumentAsync: jest.fn(),
}));

jest.mock('expo-image-picker', () => ({
  requestMediaLibraryPermissionsAsync: jest.fn(),
  launchImageLibraryAsync: jest.fn(),
}));

jest.mock('../api/files', () => ({
  listShellFiles: jest.fn(),
  deleteShellFile: jest.fn(),
  uploadShellFile: jest.fn(),
}));

jest.mock('../contexts/ThemeContext', () => {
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
      xl: 32,
    },
    borderRadius: {
      md: 8,
      lg: 16,
      xl: 24,
    },
    typography: {
      body: { fontSize: 16 },
      bodySmall: { fontSize: 14 },
      caption: { fontSize: 12 },
      h3: { fontSize: 20 },
    },
  };

  return {
    useTheme: () => ({ theme }),
  };
});

jest.mock('../components/ui/Cards', () => ({
  SurfaceCard: ({ children }) => children,
}));

jest.mock('../components/ui/Actions', () => {
  const React = require('react');
  const { Text } = require('react-native');

  return {
    IconButton: ({ icon, onPress }) => <Text onPress={onPress}>{icon}</Text>,
    PillButton: ({ label, onPress }) => <Text onPress={onPress}>{label}</Text>,
  };
});

jest.mock('react-native-toast-message', () => ({
  show: jest.fn(),
}));

describe('FileBrowserScreen', () => {
  let navigation;

  beforeEach(() => {
    jest.clearAllMocks();
    navigation = {
      canGoBack: jest.fn(() => true),
      getState: jest.fn(() => ({
        routes: [
          { key: 'chat-1', name: 'Chat' },
          {
            key: 'browser-root',
            name: 'FileBrowser',
            params: { shellId: 'shell-1', initialPath: '' },
          },
        ],
      })),
      goBack: jest.fn(),
      navigate: jest.fn(),
      push: jest.fn(),
    };
    useNavigation.mockReturnValue(navigation);
  });

  test('pushes a new file browser screen for directories and opens files in viewer', async () => {
    useRoute.mockReturnValue({
      params: {
        shellId: 'shell-1',
        shellName: 'Demo Shell',
        initialPath: '',
      },
    });
    listShellFiles.mockResolvedValue({
      entries: [
        { path: 'src', name: 'src', is_dir: true },
        { path: 'README.md', name: 'README.md', is_dir: false, size: 128 },
      ],
    });

    const { getByText } = render(<FileBrowserScreen />);

    await waitFor(() => {
      expect(listShellFiles).toHaveBeenCalledWith('shell-1', '');
    });

    fireEvent.press(getByText('src'));
    expect(navigation.push).toHaveBeenCalledWith('FileBrowser', {
      shellId: 'shell-1',
      shellName: 'Demo Shell',
      initialPath: 'src',
    });

    fireEvent.press(getByText('README.md'));
    expect(navigation.push).toHaveBeenCalledWith('FileViewer', {
      shellId: 'shell-1',
      filePath: 'README.md',
      fileName: 'README.md',
      fileSize: 128,
      returnTo: 'file_browser',
      browserPath: '',
      browserShellName: 'Demo Shell',
    });
  });

  test('shows path in top bar and refreshes current directory', async () => {
    useRoute.mockReturnValue({
      params: {
        shellId: 'shell-1',
        shellName: 'Demo Shell',
        initialPath: 'workspace/src',
      },
    });
    listShellFiles.mockResolvedValue({
      entries: [],
    });

    const { getByText } = render(<FileBrowserScreen />);

    await waitFor(() => {
      expect(listShellFiles).toHaveBeenCalledWith('shell-1', 'workspace/src');
    });

    expect(getByText('workspace/src')).toBeTruthy();
    expect(getByText('+文件')).toBeTruthy();
    fireEvent.press(getByText('刷新'));

    await waitFor(() => {
      expect(listShellFiles).toHaveBeenCalledTimes(2);
      expect(listShellFiles).toHaveBeenLastCalledWith('shell-1', 'workspace/src');
    });
  });
});
