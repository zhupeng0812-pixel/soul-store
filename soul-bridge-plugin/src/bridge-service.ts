/**
 * Bridge Service — dual-WS relay between SoulStore Core and local OpenClaw Gateway.
 *
 * Data flow:
 *   Core  --[req]--> bridgeClient --> gatewayClient --> Gateway
 *   Core <--[res/event]-- bridgeClient <-- gatewayClient <-- Gateway
 */
import { GatewayWsClient } from './gateway-ws-client.js';
import { WsClient, Logger, RetryConfig } from './ws-client.js';

export interface BridgeConfig {
  url: string;
  token: string;
  userId: string;
  protocol?: number;
}

export interface LocalGatewayConfig {
  url: string;
  token: string;
  clientId: string;
  clientMode?: string;
  protocol?: number;
}

export interface PluginConfig {
  bridge: BridgeConfig;
  gateway: LocalGatewayConfig;
  retry: RetryConfig;
}

export interface BridgeServiceOptions {
  config: PluginConfig;
  logger?: Logger;
  version?: string;
  shouldForwardGatewayFrame?: (frame: Record<string, unknown>) => boolean;
}

interface RelayClient {
  start: () => void;
  stop: () => void;
  isReady: () => boolean;
  send: (data: unknown) => boolean;
}

const ALLOWED_GATEWAY_CLIENT_IDS = new Set([
  'webchat-ui',
  'openclaw-control-ui',
  'webchat',
  'cli',
  'gateway-client',
  'openclaw-macos',
  'openclaw-ios',
  'openclaw-android',
  'node-host',
  'test',
  'fingerprint',
  'openclaw-probe',
]);

export class BridgeService {
  private bridgeClient: RelayClient | null = null;
  private gatewayClient: RelayClient | null = null;
  private stopped = true;

  constructor(private options: BridgeServiceOptions) {}

  start(): void {
    this.stop();
    this.stopped = false;

    const { config, logger, version = '1.0.0' } = this.options;

    this.bridgeClient = new WsClient({
      name: 'bridge',
      url: config.bridge.url,
      token: config.bridge.token,
      headers: { 'X-Bridge-Version': version },
      retry: config.retry,
      buildConnect: () => this.buildBridgeConnectFrame(config, version),
      onMessage: (data) => this.handleBridgeMessage(data),
      onReady: () => logger?.info(`bridge connected: user_id=${config.bridge.userId}`),
      onClose: () => logger?.warn('bridge disconnected'),
      logger,
    });

    this.gatewayClient = new GatewayWsClient({
      name: 'gateway',
      url: config.gateway.url,
      token: config.gateway.token,
      headers: { 'X-Bridge-Version': version },
      retry: config.retry,
      protocol: 3,
      clientId: this.resolveGatewayClientId(config.gateway.clientId),
      clientMode: config.gateway.clientMode ?? 'backend',
      clientDisplayName: 'soul-bridge',
      version,
      role: 'operator',
      scopes: ['operator.read', 'operator.write', 'operator.admin'],
      caps: ['tool-events'],
      onMessage: (data) => this.handleGatewayMessage(data),
      onReady: () => logger?.info(`gateway connected: ${config.gateway.url}`),
      onClose: () => logger?.warn('gateway disconnected'),
      logger,
    });

    this.bridgeClient.start();
    this.gatewayClient?.start();
  }

  stop(): void {
    this.stopped = true;
    this.bridgeClient?.stop();
    this.gatewayClient?.stop();
    this.bridgeClient = null;
    this.gatewayClient = null;
  }

  isRunning(): boolean {
    return !this.stopped;
  }

  /** Send a frame to Core via the bridge WebSocket (used by hook handlers). */
  sendToBridge(data: unknown): boolean {
    if (this.stopped || !this.bridgeClient?.isReady()) {
      return false;
    }
    return this.bridgeClient.send(data);
  }

  /** Core -> Gateway: forward req frames from bridge to local gateway */
  private handleBridgeMessage(data: unknown): void {
    if (this.stopped) return;

    const frame = data as Record<string, unknown>;

    if (frame.type !== 'req') {
      this.options.logger?.debug?.(`ignoring non-req frame from bridge: ${frame.type}`);
      return;
    }

    const requestId = frame.id as string;

    if (!this.gatewayClient?.isReady()) {
      this.options.logger?.warn(`gateway offline for request_id=${requestId}`);
      this.bridgeClient?.send({
        type: 'res',
        id: requestId,
        ok: false,
        error: { code: 'GATEWAY_OFFLINE', message: 'local gateway is offline' },
      });
      return;
    }

    this.options.logger?.debug?.(`forwarding to gateway: request_id=${requestId}`);
    this.gatewayClient.send(frame);
  }

  /** Gateway -> Core: forward res/event frames from gateway to bridge. */
  private handleGatewayMessage(data: unknown): void {
    if (this.stopped) return;

    const frame = data as Record<string, unknown>;
    const frameType = frame.type as string;

    // Skip system events that shouldn't be forwarded to Core
    if (frameType === 'event') {
      const event = frame.event as string;
      if (event === 'connect.challenge' || event === 'presence' || event === 'tick' || event === 'health' || event === 'heartbeat') {
        return;
      }
      this.options.logger?.info(`[gw->bridge] forwarding event=${event}`);
    }

    // Skip connect response
    if (frameType === 'res' && frame.id === 'connect') {
      return;
    }

    if (this.options.shouldForwardGatewayFrame && !this.options.shouldForwardGatewayFrame(frame)) {
      this.options.logger?.info('[gw->bridge] frame filtered before forwarding');
      return;
    }

    if (frameType === 'res') {
      this.options.logger?.info(`[gw->bridge] forwarding res id=${frame.id} ok=${frame.ok}`);
    }

    if (!this.bridgeClient?.isReady()) {
      this.options.logger?.warn(`[gw->bridge] bridge not ready, dropping frame type=${frameType}`);
      return;
    }

    const sent = this.bridgeClient.send(frame);
    if (!sent) {
      this.options.logger?.warn(`[gw->bridge] send failed for type=${frameType}`);
    }
  }

  private buildBridgeConnectFrame(config: PluginConfig, version: string) {
    const params: Record<string, unknown> = {
      minProtocol: config.bridge.protocol ?? 1,
      maxProtocol: config.bridge.protocol ?? 1,
      client: {
        id: `im:${config.bridge.userId}`,
        version,
        platform: process.platform,
        mode: 'backend',
      },
      role: 'operator',
      scopes: ['operator.read', 'operator.write'],
      locale: 'zh-CN',
      userAgent: 'soul-bridge',
    };

    if (config.bridge.token) {
      params.auth = { token: config.bridge.token };
    }

    return {
      type: 'req' as const,
      id: 'connect',
      method: 'connect' as const,
      params,
    };
  }

  private resolveGatewayClientId(configuredClientId: string): string {
    const normalized = configuredClientId.trim();
    if (ALLOWED_GATEWAY_CLIENT_IDS.has(normalized)) {
      return normalized;
    }
    return 'gateway-client';
  }

}
