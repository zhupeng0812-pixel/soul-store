/**
 * OpenClaw Plugin Entry Point
 */
import { BridgeService, PluginConfig } from './bridge-service.js';
import { Logger } from './ws-client.js';

export interface PluginContext {
  logger: Logger;
  pluginConfig: Record<string, unknown>;
  runtime: {
    config?: {
      loadConfig?: () => Record<string, unknown>;
    };
  };
}

export interface PluginAPI {
  registerService: (service: { id: string; start: (ctx: { config: unknown }) => void; stop: () => void }) => void;
  registerTool: (tool: unknown) => void;
  logger: Logger;
}

// Default retry configuration
const DEFAULT_RETRY: PluginConfig['retry'] = {
  baseMs: 1000,
  maxMs: 30000,
  maxAttempts: 0, // 0 = unlimited
};

/**
 * Resolve configuration from plugin config and environment
 */
function resolveConfig(pluginConfig: Record<string, unknown>): PluginConfig {
  const bridge = pluginConfig.bridge as Record<string, unknown> | undefined;
  const gateway = pluginConfig.gateway as Record<string, unknown> | undefined;

  if (!bridge?.url) {
    throw new Error('bridge.url is required');
  }
  if (!bridge.userId) {
    throw new Error('bridge.userId is required');
  }
  if (!bridge.token) {
    throw new Error('bridge.token is required');
  }
  if (!gateway?.url) {
    throw new Error('gateway.url is required');
  }
  if (!gateway.token) {
    throw new Error('gateway.token is required');
  }
  if (!gateway.clientId) {
    throw new Error('gateway.clientId is required');
  }

  const retry = pluginConfig.retry as Partial<PluginConfig['retry']> | undefined;

  return {
    bridge: {
      url: bridge.url as string,
      token: bridge.token as string,
      userId: bridge.userId as string,
      protocol: (bridge.protocol as number) ?? 1,
    },
    gateway: {
      url: gateway.url as string,
      token: gateway.token as string,
      clientId: gateway.clientId as string,
      clientMode: (gateway.clientMode as string) ?? 'backend',
      protocol: (gateway.protocol as number) ?? 1,
    },
    retry: {
      baseMs: retry?.baseMs ?? DEFAULT_RETRY.baseMs,
      maxMs: retry?.maxMs ?? DEFAULT_RETRY.maxMs,
      maxAttempts: retry?.maxAttempts ?? DEFAULT_RETRY.maxAttempts,
    },
  };
}

/**
 * Plugin factory function
 */
function createPlugin() {
  let service: BridgeService | null = null;

  return {
    id: 'bridge-plugin',
    name: 'bridge-plugin',
    description: 'A simplified bridge plugin that connects remote bridge service with local OpenClaw Gateway',

    register(api: PluginAPI, context: PluginContext) {
      const { logger, pluginConfig } = context;

      // Resolve configuration
      let config: PluginConfig;
      try {
        config = resolveConfig(pluginConfig);
      } catch (err) {
        logger.error(`[bridge-plugin] config error: ${String(err)}`);
        throw err;
      }

      // Create bridge service
      service = new BridgeService({
        config,
        logger,
        version: '1.0.0',
      });

      // Register as OpenClaw service
      api.registerService({
        id: 'bridge-plugin',
        start: () => {
          logger.info('[bridge-plugin] starting...');
          service?.start();
        },
        stop: () => {
          logger.info('[bridge-plugin] stopping...');
          service?.stop();
        },
      });

      logger.info('[bridge-plugin] registered');
    },
  };
}

// Export plugin as default
export default createPlugin();
