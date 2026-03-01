/**
 * WebSocket Client - Handles connection, reconnection, and heartbeat
 */
import WebSocket from 'ws';

export interface RetryConfig {
  baseMs: number;
  maxMs: number;
  maxAttempts: number;
}

export interface LivenessConfig {
  pingIntervalMs: number;
  checkIntervalMs: number;
  timeoutMs: number;
}

export interface WsClientOptions {
  name: string;
  url: string;
  token?: string;
  headers?: Record<string, string>;
  retry: RetryConfig;
  liveness?: Partial<LivenessConfig>;
  buildConnect: (nonce?: string) => ConnectFrame;
  onMessage?: (data: unknown) => void;
  onReady?: () => void;
  onClose?: () => void;
  logger?: Logger;
}

export interface Logger {
  info: (msg: string) => void;
  warn: (msg: string) => void;
  error: (msg: string) => void;
  debug?: (msg: string) => void;
}

export interface ConnectFrame {
  type: 'req';
  id: string;
  method: 'connect';
  params: Record<string, unknown>;
}

const DEFAULT_LIVENESS: LivenessConfig = {
  pingIntervalMs: 15000,   // 15s send ping
  checkIntervalMs: 5000,   // 5s check timeout
  timeoutMs: 60000,        // 60s timeout
};

export class WsClient {
  private ws: WebSocket | null = null;
  private ready = false;
  private closing = false;
  private authFailed = false;
  private attempts = 0;
  private backoffMs: number;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private pingTimer: NodeJS.Timeout | null = null;
  private checkTimer: NodeJS.Timeout | null = null;
  private lastSeenAt = 0;
  private connectionSeq = 0;

  constructor(private options: WsClientOptions) {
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
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN || !this.ready) {
      return false;
    }
    try {
      this.ws.send(JSON.stringify(data));
      return true;
    } catch (e) {
      this.log('warn', `send failed: ${String(e)}`);
      return false;
    }
  }

  private connect(): void {
    if (this.closing) return;

    const connId = `${this.options.name}-${++this.connectionSeq}`;
    const startTime = Date.now();
    let connected = false;
    let failed = false;

    const liveness = { ...DEFAULT_LIVENESS, ...this.options.liveness };

    const headers: Record<string, string> = {
      ...this.options.headers,
    };
    if (this.options.token) {
      headers['X-Bot-Token'] = this.options.token;
    }

    this.log('info', `[${connId}] connecting to ${this.options.url}`);

    this.ws = new WebSocket(this.options.url, { headers });

    this.ws.on('open', () => {
      connected = true;
      this.ready = true;
      this.lastSeenAt = Date.now();
      this.startLiveness(liveness);
      this.backoffMs = this.options.retry.baseMs;
      this.attempts = 0;
      this.log('info', `[${connId}] connected (${Date.now() - startTime}ms)`);

      // Send connect frame
      const connectFrame = this.options.buildConnect();
      this.send(connectFrame);

      this.options.onReady?.();
    });

    this.ws.on('message', (data) => {
      this.lastSeenAt = Date.now();
      const text = data.toString();

      // Handle text heartbeat
      if (this.handleHeartbeat(text)) return;

      // Parse JSON
      let parsed: unknown;
      try {
        parsed = JSON.parse(text);
      } catch {
        this.log('warn', 'invalid json payload');
        return;
      }

      this.options.onMessage?.(parsed);
    });

    this.ws.on('pong', () => {
      this.lastSeenAt = Date.now();
    });

    this.ws.on('close', (code, reason) => {
      this.ready = false;
      this.clearLivenessTimers();
      this.log('warn', `[${connId}] closed code=${code} reason=${reason.toString()}`);
      this.options.onClose?.();

      // 4001 = auth failed, don't retry
      if (code !== 4001) {
        this.scheduleReconnect();
      } else {
        this.authFailed = true;
        this.log('error', 'auth failed, will not retry');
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

  private startLiveness(config: LivenessConfig): void {
    this.clearLivenessTimers();

    // Send ping every interval
    this.pingTimer = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) {
        try {
          this.ws.send(JSON.stringify({ type: 'ping' }));
        } catch (e) {
          this.log('warn', `ping failed: ${String(e)}`);
        }
      }
    }, config.pingIntervalMs);

    // Check for timeout
    this.checkTimer = setInterval(() => {
      if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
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
    this.clearLivenessTimers();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private scheduleReconnect(): void {
    if (this.closing || this.authFailed) return;

    const { retry } = this.options;
    if (retry.maxAttempts > 0 && this.attempts >= retry.maxAttempts) {
      this.log('error', 'retry limit reached, giving up');
      return;
    }

    const delay = Math.min(this.backoffMs, retry.maxMs);
    this.attempts++;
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
