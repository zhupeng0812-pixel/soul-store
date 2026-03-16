import WebSocket from 'ws';

import {
  buildDeviceAuthPayloadV3,
  clearDeviceAuthToken,
  loadDeviceAuthToken,
  loadOrCreateDeviceIdentity,
  publicKeyRawBase64UrlFromPem,
  signDevicePayload,
  storeDeviceAuthToken,
} from './device-auth.js';
import { ConnectFrame, Logger, RetryConfig } from './ws-client.js';

interface LivenessConfig {
  pingIntervalMs: number;
  checkIntervalMs: number;
  timeoutMs: number;
}

interface GatewayResponseFrame {
  type: 'res';
  id: string;
  ok: boolean;
  payload?: Record<string, unknown>;
  error?: {
    code?: string;
    message?: string;
    details?: Record<string, unknown>;
  };
}

interface GatewayEventFrame {
  type: 'event';
  event?: string;
  payload?: Record<string, unknown>;
}

interface ConnectRecoveryAdvice {
  canRetryWithDeviceToken?: boolean;
  recommendedNextStep?: 'retry_with_device_token';
}

const DEFAULT_LIVENESS: LivenessConfig = {
  pingIntervalMs: 15000,
  checkIntervalMs: 5000,
  timeoutMs: 60000,
};

const FATAL_CONNECT_DETAIL_CODES = new Set([
  'AUTH_REQUIRED',
  'AUTH_UNAUTHORIZED',
  'AUTH_TOKEN_MISSING',
  'AUTH_TOKEN_NOT_CONFIGURED',
  'AUTH_PASSWORD_MISSING',
  'AUTH_PASSWORD_MISMATCH',
  'AUTH_PASSWORD_NOT_CONFIGURED',
  'AUTH_BOOTSTRAP_TOKEN_INVALID',
  'AUTH_RATE_LIMITED',
  'CONTROL_UI_DEVICE_IDENTITY_REQUIRED',
  'DEVICE_IDENTITY_REQUIRED',
  'DEVICE_AUTH_INVALID',
  'DEVICE_AUTH_DEVICE_ID_MISMATCH',
  'DEVICE_AUTH_SIGNATURE_EXPIRED',
  'DEVICE_AUTH_NONCE_REQUIRED',
  'DEVICE_AUTH_NONCE_MISMATCH',
  'DEVICE_AUTH_SIGNATURE_INVALID',
  'DEVICE_AUTH_PUBLIC_KEY_INVALID',
  'PAIRING_REQUIRED',
]);

export interface GatewayWsClientOptions {
  name: string;
  url: string;
  token?: string;
  headers?: Record<string, string>;
  retry: RetryConfig;
  protocol?: number;
  clientId: string;
  clientMode?: string;
  clientDisplayName?: string;
  version?: string;
  role?: string;
  scopes?: string[];
  caps?: string[];
  liveness?: Partial<LivenessConfig>;
  connectTimeoutMs?: number;
  logger?: Logger;
  onMessage?: (data: unknown) => void;
  onReady?: () => void;
  onClose?: () => void;
}

export class GatewayWsClient {
  private readonly deviceIdentity = loadOrCreateDeviceIdentity();
  private ws: WebSocket | null = null;
  private ready = false;
  private closing = false;
  private authFailed = false;
  private attempts = 0;
  private backoffMs: number;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private pingTimer: NodeJS.Timeout | null = null;
  private checkTimer: NodeJS.Timeout | null = null;
  private connectTimer: NodeJS.Timeout | null = null;
  private lastSeenAt = 0;
  private connectionSeq = 0;
  private connectNonce: string | null = null;
  private connectSent = false;
  private pendingDeviceTokenRetry = false;
  private deviceTokenRetryBudgetUsed = false;

  constructor(private options: GatewayWsClientOptions) {
    this.backoffMs = options.retry.baseMs;
  }

  start(): void {
    this.closing = false;
    this.authFailed = false;
    this.connect();
  }

  stop(): void {
    this.closing = true;
    this.ready = false;
    this.clearTimers();
    if (this.ws) {
      try {
        this.ws.close();
      } catch {}
      this.ws = null;
    }
  }

  isReady(): boolean {
    return this.ready;
  }

  send(data: unknown): boolean {
    if (!this.ready) {
      return false;
    }
    return this.sendRaw(data);
  }

  private connect(): void {
    if (this.closing) {
      return;
    }

    const connId = `${this.options.name}-${++this.connectionSeq}`;
    const startTime = Date.now();
    let connected = false;
    let failed = false;
    const liveness = { ...DEFAULT_LIVENESS, ...this.options.liveness };

    const headers: Record<string, string> = { ...this.options.headers };
    if (this.options.token) {
      headers['X-Bot-Token'] = this.options.token;
    }

    this.log('info', `[${connId}] connecting to ${this.options.url}`);
    this.ws = new WebSocket(this.options.url, { headers });

    this.ws.on('open', () => {
      connected = true;
      this.ready = false;
      this.connectNonce = null;
      this.connectSent = false;
      this.lastSeenAt = Date.now();
      this.startLiveness(liveness);
      this.queueConnect();
      this.log('info', `[${connId}] socket open (${Date.now() - startTime}ms), waiting for connect.challenge`);
    });

    this.ws.on('message', (data) => {
      this.lastSeenAt = Date.now();
      const text = data.toString();

      if (this.handleHeartbeat(text)) {
        return;
      }

      let parsed: unknown;
      try {
        parsed = JSON.parse(text);
      } catch {
        this.log('warn', 'invalid json payload');
        return;
      }

      if (this.handleControlFrame(parsed)) {
        return;
      }

      if (!this.ready) {
        this.log('debug', 'dropping pre-connect frame');
        return;
      }

      this.options.onMessage?.(parsed);
    });

    this.ws.on('pong', () => {
      this.lastSeenAt = Date.now();
    });

    this.ws.on('close', (code, reason) => {
      const reasonText = reason.toString();
      this.ready = false;
      this.clearLivenessTimers();
      this.clearConnectTimer();
      this.log('warn', `[${connId}] closed code=${code} reason=${reasonText}`);
      this.options.onClose?.();

      if (
        code === 1008 &&
        reasonText.toLowerCase().includes('device token mismatch') &&
        !this.options.token
      ) {
        clearDeviceAuthToken({
          deviceId: this.deviceIdentity.deviceId,
          role: this.options.role ?? 'operator',
        });
      }

      if (code !== 4001 && !this.authFailed) {
        this.scheduleReconnect();
      } else if (code === 4001) {
        this.authFailed = true;
        this.log('error', 'gateway auth failed, will not retry');
      }
    });

    this.ws.on('unexpected-response', (_, res) => {
      if (!connected && !failed) {
        failed = true;
        if (res.statusCode === 401) {
          this.log('error', `[${connId}] auth failed (401)`);
          this.authFailed = true;
          return;
        }
        this.log('warn', `[${connId}] unexpected response: ${res.statusCode}`);
      }
      this.scheduleReconnect();
    });

    this.ws.on('error', (err) => {
      const msg = err instanceof Error ? err.message : String(err);
      this.log('warn', `[${connId}] error: ${msg}`);
      if (!connected && !failed) {
        failed = true;
      }
      if (msg.includes('401')) {
        this.authFailed = true;
      }
    });
  }

  private handleControlFrame(data: unknown): boolean {
    const frame = data as Record<string, unknown>;

    if (frame.type === 'event' && frame.event === 'connect.challenge') {
      const payload = (frame.payload ?? {}) as Record<string, unknown>;
      const nonce = typeof payload.nonce === 'string' ? payload.nonce.trim() : '';
      if (!nonce) {
        this.log('error', 'gateway connect challenge missing nonce');
        this.ws?.close(1008, 'connect challenge missing nonce');
        return true;
      }
      this.connectNonce = nonce;
      this.sendConnect();
      return true;
    }

    if (frame.type === 'res' && frame.id === 'connect') {
      this.handleConnectResponse(frame as unknown as GatewayResponseFrame);
      return true;
    }

    return false;
  }

  private sendConnect(): void {
    if (this.connectSent) {
      return;
    }

    const nonce = this.connectNonce?.trim() ?? '';
    if (!nonce) {
      this.log('error', 'gateway connect challenge missing nonce');
      this.ws?.close(1008, 'connect challenge missing nonce');
      return;
    }

    this.connectSent = true;
    this.clearConnectTimer();

    const role = this.options.role ?? 'operator';
    const scopes = this.options.scopes ?? ['operator.admin'];
    const clientMode = this.options.clientMode ?? 'backend';
    const authSelection = this.selectConnectAuth(role);
    const signedAtMs = Date.now();
    const platform = process.platform;

    const payload = buildDeviceAuthPayloadV3({
      deviceId: this.deviceIdentity.deviceId,
      clientId: this.options.clientId,
      clientMode,
      role,
      scopes,
      signedAtMs,
      token: authSelection.signatureToken ?? null,
      nonce,
      platform,
    });

    const auth: Record<string, string> = {};
    if (authSelection.authToken) {
      auth.token = authSelection.authToken;
    }
    if (authSelection.authDeviceToken) {
      auth.deviceToken = authSelection.authDeviceToken;
    }

    const frame: ConnectFrame = {
      type: 'req',
      id: 'connect',
      method: 'connect',
      params: {
        minProtocol: this.options.protocol ?? 3,
        maxProtocol: this.options.protocol ?? 3,
        client: {
          id: this.options.clientId,
          version: this.options.version ?? '1.0.0',
          platform,
          mode: clientMode,
          displayName: this.options.clientDisplayName ?? 'soul-bridge',
        },
        role,
        scopes,
        caps: this.options.caps ?? ['tool-events'],
        auth: Object.keys(auth).length > 0 ? auth : undefined,
        device: {
          id: this.deviceIdentity.deviceId,
          publicKey: publicKeyRawBase64UrlFromPem(this.deviceIdentity.publicKeyPem),
          signature: signDevicePayload(this.deviceIdentity.privateKeyPem, payload),
          signedAt: signedAtMs,
          nonce,
        },
      },
    };

    this.sendRaw(frame);
  }

  private handleConnectResponse(frame: GatewayResponseFrame): void {
    const role = this.options.role ?? 'operator';
    this.clearConnectTimer();

    if (frame.ok) {
      this.ready = true;
      this.authFailed = false;
      this.pendingDeviceTokenRetry = false;
      this.deviceTokenRetryBudgetUsed = false;
      this.backoffMs = this.options.retry.baseMs;
      this.attempts = 0;

      const payload = frame.payload ?? {};
      const authInfo = (payload.auth ?? {}) as Record<string, unknown>;
      if (typeof authInfo.deviceToken === 'string' && authInfo.deviceToken.trim()) {
        storeDeviceAuthToken({
          deviceId: this.deviceIdentity.deviceId,
          role: typeof authInfo.role === 'string' && authInfo.role.trim() ? authInfo.role : role,
          token: authInfo.deviceToken,
          scopes: Array.isArray(authInfo.scopes)
            ? authInfo.scopes.filter((scope): scope is string => typeof scope === 'string')
            : [],
        });
      }

      this.log('info', 'gateway connect authenticated');
      this.options.onReady?.();
      return;
    }

    this.ready = false;
    const errorCode = frame.error?.code ?? 'CONNECT_FAILED';
    const errorMessage = frame.error?.message ?? 'gateway connect failed';
    const detailCode = readConnectErrorDetailCode(frame.error?.details);
    const storedToken = loadDeviceAuthToken({
      deviceId: this.deviceIdentity.deviceId,
      role,
    })?.token;
    const explicitGatewayToken = this.options.token?.trim() || undefined;

    if (
      this.shouldRetryWithStoredDeviceToken({
        detailCode,
        details: frame.error?.details,
        explicitGatewayToken,
        storedToken,
      })
    ) {
      this.pendingDeviceTokenRetry = true;
      this.deviceTokenRetryBudgetUsed = true;
      this.backoffMs = Math.min(this.backoffMs, 250);
      this.log('warn', `gateway connect rejected (${errorCode}/${detailCode ?? 'n/a'}), retrying with stored device token`);
    } else {
      this.pendingDeviceTokenRetry = false;
      this.authFailed = this.shouldPauseReconnectAfterAuthFailure(detailCode);
      this.log('error', `gateway connect rejected: ${errorCode} ${errorMessage}${detailCode ? ` detail=${detailCode}` : ''}`);
    }

    this.ws?.close(1008, 'connect failed');
  }

  private selectConnectAuth(role: string): {
    authToken?: string;
    authDeviceToken?: string;
    signatureToken?: string;
  } {
    const explicitGatewayToken = this.options.token?.trim() || undefined;
    const storedToken = loadDeviceAuthToken({
      deviceId: this.deviceIdentity.deviceId,
      role,
    })?.token;
    const shouldUseDeviceRetryToken =
      this.pendingDeviceTokenRetry &&
      Boolean(explicitGatewayToken) &&
      Boolean(storedToken) &&
      isTrustedDeviceRetryEndpoint(this.options.url);
    const resolvedDeviceToken = !explicitGatewayToken ? storedToken || undefined : undefined;
    const authToken = explicitGatewayToken ?? resolvedDeviceToken;

    return {
      authToken,
      authDeviceToken: shouldUseDeviceRetryToken ? storedToken : undefined,
      signatureToken: authToken,
    };
  }

  private shouldRetryWithStoredDeviceToken(params: {
    detailCode: string | null;
    details?: Record<string, unknown>;
    explicitGatewayToken?: string;
    storedToken?: string;
  }): boolean {
    if (this.deviceTokenRetryBudgetUsed) {
      return false;
    }
    if (!params.explicitGatewayToken || !params.storedToken) {
      return false;
    }
    if (!isTrustedDeviceRetryEndpoint(this.options.url)) {
      return false;
    }

    const advice = readConnectErrorRecoveryAdvice(params.details);
    return (
      advice.canRetryWithDeviceToken === true ||
      advice.recommendedNextStep === 'retry_with_device_token' ||
      params.detailCode === 'AUTH_TOKEN_MISMATCH'
    );
  }

  private shouldPauseReconnectAfterAuthFailure(detailCode: string | null): boolean {
    if (!detailCode) {
      return false;
    }
    if (detailCode === 'AUTH_TOKEN_MISMATCH') {
      return !this.pendingDeviceTokenRetry;
    }
    return FATAL_CONNECT_DETAIL_CODES.has(detailCode);
  }

  private sendRaw(data: unknown): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      return false;
    }
    try {
      this.ws.send(JSON.stringify(data));
      return true;
    } catch (err) {
      this.log('warn', `send failed: ${String(err)}`);
      return false;
    }
  }

  private handleHeartbeat(text: string): boolean {
    const trimmed = text.trim().toLowerCase();
    if (trimmed === 'ping') {
      this.ws?.send('pong');
      return true;
    }
    if (trimmed === 'pong') {
      return true;
    }
    return false;
  }

  private queueConnect(): void {
    this.connectNonce = null;
    this.connectSent = false;
    this.clearConnectTimer();

    const raw = this.options.connectTimeoutMs;
    const timeoutMs =
      typeof raw === 'number' && Number.isFinite(raw)
        ? Math.max(250, Math.min(10000, raw))
        : 2000;

    this.connectTimer = setTimeout(() => {
      if (this.connectSent || this.ws?.readyState !== WebSocket.OPEN) {
        return;
      }
      this.log('error', 'gateway connect challenge timeout');
      this.ws?.close(1008, 'connect challenge timeout');
    }, timeoutMs);
  }

  private startLiveness(config: LivenessConfig): void {
    this.clearLivenessTimers();
    this.pingTimer = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        try {
          this.ws.ping();
        } catch {}
      }
    }, config.pingIntervalMs);

    this.checkTimer = setInterval(() => {
      if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
        return;
      }
      const stale = Date.now() - this.lastSeenAt;
      if (stale > config.timeoutMs) {
        this.log('warn', `liveness timeout (${stale}ms), forcing reconnect`);
        this.clearLivenessTimers();
        try {
          this.ws.terminate();
        } catch {}
      }
    }, config.checkIntervalMs);
  }

  private clearConnectTimer(): void {
    if (this.connectTimer) {
      clearTimeout(this.connectTimer);
      this.connectTimer = null;
    }
  }

  private clearLivenessTimers(): void {
    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
    if (this.checkTimer) {
      clearInterval(this.checkTimer);
      this.checkTimer = null;
    }
  }

  private clearTimers(): void {
    this.clearConnectTimer();
    this.clearLivenessTimers();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private scheduleReconnect(): void {
    if (this.closing || this.authFailed) {
      return;
    }

    const { retry } = this.options;
    if (retry.maxAttempts > 0 && this.attempts >= retry.maxAttempts) {
      this.log('error', 'retry limit reached, giving up');
      return;
    }

    const delay = Math.min(this.backoffMs, retry.maxMs);
    this.attempts += 1;
    this.backoffMs = Math.min(this.backoffMs * 2, retry.maxMs);

    this.log('info', `reconnecting in ${delay}ms (attempt ${this.attempts})`);
    this.reconnectTimer = setTimeout(() => this.connect(), delay);
  }

  private log(level: keyof Logger, msg: string): void {
    const prefix = `[${this.options.name}]`;
    const fullMsg = `${prefix} ${msg}`;
    if (this.options.logger) {
      this.options.logger[level]?.(fullMsg);
    } else {
      console[level === 'debug' ? 'log' : level](fullMsg);
    }
  }
}

function readConnectErrorDetailCode(details?: Record<string, unknown>): string | null {
  const code = details?.code;
  return typeof code === 'string' && code.trim() ? code.trim() : null;
}

function readConnectErrorRecoveryAdvice(details?: Record<string, unknown>): ConnectRecoveryAdvice {
  const canRetryWithDeviceToken =
    typeof details?.canRetryWithDeviceToken === 'boolean'
      ? details.canRetryWithDeviceToken
      : undefined;
  const recommendedNextStep =
    details?.recommendedNextStep === 'retry_with_device_token'
      ? 'retry_with_device_token'
      : undefined;
  return { canRetryWithDeviceToken, recommendedNextStep };
}

function isTrustedDeviceRetryEndpoint(rawUrl: string): boolean {
  try {
    const parsed = new URL(rawUrl);
    return isLoopbackHost(parsed.hostname) || parsed.protocol === 'wss:';
  } catch {
    return false;
  }
}

function isLoopbackHost(hostname: string): boolean {
  return hostname === '127.0.0.1' || hostname === 'localhost' || hostname === '::1';
}
