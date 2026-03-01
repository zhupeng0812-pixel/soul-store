/**
 * Bridge Service - Core logic for bridging remote and local gateways
 */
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
}

export class BridgeService {
  private bridgeClient: WsClient | null = null;
  private gatewayClient: WsClient | null = null;
  private stopped = true;

  constructor(private options: BridgeServiceOptions) {}

  start(): void {
    this.stop();
    this.stopped = false;

    const { config, logger, version = '1.0.0' } = this.options;

    // Create bridge client (connects to remote bridge service)
    this.bridgeClient = new WsClient({
      name: 'bridge',
      url: config.bridge.url,
      token: config.bridge.token,
      headers: {
        'X-Bridge-Version': version,
      },
      retry: config.retry,
      buildConnect: () => this.buildBridgeConnectFrame(config, version),
      onMessage: (data) => this.handleBridgeMessage(data),
      onReady: () => {
        logger?.info(`bridge connected: user_id=${config.bridge.userId}`);
      },
      onClose: () => {
        logger?.warn('bridge disconnected');
      },
      logger,
    });

    // Create gateway client (connects to local OpenClaw Gateway)
    this.gatewayClient = new WsClient({
      name: 'gateway',
      url: config.gateway.url,
      token: config.gateway.token,
      headers: {
        'X-Bridge-Version': version,
      },
      retry: config.retry,
      buildConnect: () => this.buildGatewayConnectFrame(config, version),
      onMessage: (data) => this.handleGatewayMessage(data),
      onReady: () => {
        logger?.info(`gateway connected: ${config.gateway.url}`);
      },
      onClose: () => {
        logger?.warn('gateway disconnected');
      },
      logger,
    });

    // Start both clients
    this.bridgeClient.start();
    this.gatewayClient.start();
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

  private handleBridgeMessage(data: unknown): void {
    if (this.stopped) return;

    const frame = data as Record<string, unknown>;
    
    // Only forward 'req' frames to gateway
    if (frame.type !== 'req') {
      this.options.logger?.debug?.(`ignoring non-req frame from bridge: ${frame.type}`);
      return;
    }

    const requestId = frame.id as string;
    const context = this.formatContext(requestId);

    // Check if gateway is ready
    if (!this.gatewayClient?.isReady()) {
      this.options.logger?.warn(`gateway offline for ${context}`);
      const errorResponse = {
        type: 'res',
        id: requestId,
        ok: false,
        error: {
          code: 'GATEWAY_OFFLINE',
          message: 'local gateway is offline',
        },
      };
      this.bridgeClient?.send(errorResponse);
      return;
    }

    // Forward to gateway
    this.options.logger?.debug?.(`forwarding to gateway: ${context}`);
    this.gatewayClient.send(frame);
  }

  private handleGatewayMessage(data: unknown): void {
    if (this.stopped) return;

    const frame = data as Record<string, unknown>;

    // Forward all frames to bridge (except agent events if needed)
    if (frame.type === 'event' && frame.event === 'agent') {
      // Optionally filter agent events
    }

    if (!this.bridgeClient?.isReady()) {
      this.options.logger?.debug?.('bridge not ready, dropping gateway frame');
      return;
    }

    this.bridgeClient.send(frame);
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
      userAgent: 'bridge-plugin',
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

  private buildGatewayConnectFrame(config: PluginConfig, version: string) {
    const role = 'operator';
    const scopes = ['operator.admin'];

    const params: Record<string, unknown> = {
      minProtocol: config.gateway.protocol ?? 1,
      maxProtocol: config.gateway.protocol ?? 1,
      client: {
        id: config.gateway.clientId,
        version,
        platform: process.platform,
        mode: config.gateway.clientMode ?? 'backend',
        displayName: 'bridge-connector',
      },
      role,
      scopes,
      caps: ['tool-events'],
    };

    if (config.gateway.token) {
      params.auth = { token: config.gateway.token };
    }

    // Add device identity (simplified)
    params.device = {
      id: config.gateway.clientId,
      role,
      scopes,
    };

    return {
      type: 'req' as const,
      id: 'connect',
      method: 'connect' as const,
      params,
    };
  }

  private formatContext(requestId?: string): string {
    const parts: string[] = [];
    if (this.options.config.bridge.userId) {
      parts.push(`user_id=${this.options.config.bridge.userId}`);
    }
    if (requestId) {
      parts.push(`request_id=${requestId}`);
    }
    return parts.length > 0 ? parts.join(' ') : 'context=none';
  }
}
