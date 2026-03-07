const fs = require('fs');
const path = require('path');

const appJson = require('./app.json');

function parseEnvFile(filePath) {
  if (!fs.existsSync(filePath)) {
    return {};
  }

  const content = fs.readFileSync(filePath, 'utf8');
  const entries = {};

  content.split(/\r?\n/).forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) {
      return;
    }

    const separatorIndex = trimmed.indexOf('=');
    if (separatorIndex <= 0) {
      return;
    }

    const key = trimmed.slice(0, separatorIndex).trim();
    let value = trimmed.slice(separatorIndex + 1).trim();

    if (
      (value.startsWith('"') && value.endsWith('"'))
      || (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }

    entries[key] = value;
  });

  return entries;
}

function parsePortFromUrl(value) {
  if (typeof value !== 'string' || !value.trim()) {
    return '';
  }

  try {
    const parsed = new URL(value.trim());
    if (parsed.port) {
      return parsed.port;
    }

    if (parsed.protocol === 'https:' || parsed.protocol === 'wss:') {
      return '443';
    }

    if (parsed.protocol === 'http:' || parsed.protocol === 'ws:') {
      return '80';
    }

    return '';
  } catch {
    return '';
  }
}

function parseBridgeWsDefaultPort(repoRoot) {
  const configPath = path.join(repoRoot, 'soulstore-core', 'app', 'config.py');
  if (!fs.existsSync(configPath)) {
    return '';
  }

  const content = fs.readFileSync(configPath, 'utf8');
  const match = content.match(/bridge_ws_url:\s*str\s*=\s*"([^"]+)"/);
  return parsePortFromUrl(match?.[1] || '');
}

function resolveSoulstoreCoreApiPort() {
  const repoRoot = path.resolve(__dirname, '..');
  const envSources = [
    process.env,
    parseEnvFile(path.join(repoRoot, '.env')),
    parseEnvFile(path.join(repoRoot, '.env.local')),
    parseEnvFile(path.join(repoRoot, 'soulstore-core', '.env')),
  ];

  for (const source of envSources) {
    const port = parsePortFromUrl(source.SOULSTORE_CORE_URL)
      || parsePortFromUrl(source.SOULSTORE_BRIDGE_WS_URL_PUBLIC)
      || parsePortFromUrl(source.SOULSTORE_BRIDGE_WS_URL);

    if (port) {
      return port;
    }
  }

  return parseBridgeWsDefaultPort(repoRoot) || '8000';
}

module.exports = {
  expo: {
    ...appJson.expo,
    extra: {
      ...(appJson.expo.extra || {}),
      soulstoreCoreApiPort: resolveSoulstoreCoreApiPort(),
    },
  },
};
