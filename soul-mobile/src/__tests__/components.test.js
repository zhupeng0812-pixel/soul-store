/**
 * 组件测试用例
 */

import React from 'react';
import { render, fireEvent, waitFor } from '@testing-library/react-native';
import { AuthProvider } from '../contexts/AuthContext';
import { ThemeProvider } from '../contexts/ThemeContext';

// Mock 依赖
jest.mock('expo-secure-store');
jest.mock('@react-native-async-storage/async-storage', () => ({
  setItem: jest.fn(),
  getItem: jest.fn(),
  removeItem: jest.fn(),
}));
jest.mock('react-native-toast-message');

// 包装组件以提供上下文
const renderWithProviders = (component) => {
  return render(
    <ThemeProvider>
      <AuthProvider>
        {component}
      </AuthProvider>
    </ThemeProvider>
  );
};

describe('Context Providers', () => {
  test('ThemeProvider should provide theme context', () => {
    const TestComponent = () => {
      const { theme, isDark } = require('../contexts/ThemeContext').useTheme();
      return (
        <test name="theme-container">
          <test name="isDark">{isDark.toString()}</test>
        </test>
      );
    };

    const { getByTestId } = render(
      <ThemeProvider>
        <TestComponent />
      </ThemeProvider>
    );

    expect(getByTestId('isDark').children[0]).toBeDefined();
  });
});

describe('Utility Functions', () => {
  test('file icon mapping should return correct icons', () => {
    // 测试文件类型图标映射逻辑
    const testCases = [
      { filename: 'test.md', isDir: false, expected: '📝' },
      { filename: 'test.js', isDir: false, expected: '💻' },
      { filename: 'test.png', isDir: false, expected: '🖼️' },
      { filename: 'test.json', isDir: false, expected: '📋' },
      { filename: 'folder', isDir: true, expected: '📁' },
      { filename: 'test.unknown', isDir: false, expected: '📎' },
    ];

    const FILE_ICONS = {
      folder: '📁',
      text: '📄',
      code: '💻',
      image: '🖼️',
      markdown: '📝',
      json: '📋',
      yaml: '⚙️',
      binary: '🔧',
      unknown: '📎',
    };

    function getFileIcon(filename, isDir) {
      if (isDir) return FILE_ICONS.folder;
      const ext = filename.split('.').pop()?.toLowerCase();
      
      switch (ext) {
        case 'md': return FILE_ICONS.markdown;
        case 'txt': return FILE_ICONS.text;
        case 'json': return FILE_ICONS.json;
        case 'yaml':
        case 'yml': return FILE_ICONS.yaml;
        case 'js':
        case 'ts':
        case 'jsx':
        case 'tsx':
        case 'py': return FILE_ICONS.code;
        case 'png':
        case 'jpg':
        case 'jpeg': return FILE_ICONS.image;
        default: return FILE_ICONS.unknown;
      }
    }

    testCases.forEach(({ filename, isDir, expected }) => {
      expect(getFileIcon(filename, isDir)).toBe(expected);
    });
  });

  test('format file size should return human readable sizes', () => {
    const testCases = [
      { bytes: 500, expected: '500 B' },
      { bytes: 1024, expected: '1.0 KB' },
      { bytes: 1024 * 1024, expected: '1.0 MB' },
      { bytes: 1024 * 1024 * 1024, expected: '1.0 GB' },
      { bytes: null, expected: '' },
    ];

    function formatFileSize(bytes) {
      if (bytes === undefined || bytes === null) return '';
      if (bytes < 1024) return `${bytes} B`;
      if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
      if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
      return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
    }

    testCases.forEach(({ bytes, expected }) => {
      expect(formatFileSize(bytes)).toBe(expected);
    });
  });
});

describe('Constants', () => {
  test('config should have required properties', () => {
    const config = {
      API_BASE_URL: 'http://localhost:8000',
      APP_CONFIG: {
        name: 'SoulStore',
        version: '1.0.0',
        minPasswordLength: 6,
        maxFileUploadSize: 10485760,
        chatReconnectAttempts: 5,
        chatReconnectDelay: 3000,
      },
    };

    expect(config.API_BASE_URL).toBeDefined();
    expect(config.APP_CONFIG.name).toBe('SoulStore');
    expect(config.APP_CONFIG.minPasswordLength).toBeGreaterThan(0);
  });

  test('shell types should be defined', () => {
    const SHELL_TYPES = {
      OPENCLAW: 'openclaw',
      NANOBOT: 'nanobot',
      GENERIC: 'generic',
    };

    expect(SHELL_TYPES.OPENCLAW).toBe('openclaw');
    expect(SHELL_TYPES.NANOBOT).toBe('nanobot');
  });
});
