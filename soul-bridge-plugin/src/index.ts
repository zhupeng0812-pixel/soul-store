/**
 * soul-bridge — OpenClaw plugin entry point.
 *
 * Dual-WS client that relays frames between SoulStore Core and the local
 * OpenClaw Gateway.  Configuration is provided via openclaw.json under
 * plugins.entries["soul-bridge"].config.
 *
 * OpenClaw plugin API: register(api) receives a single object with
 * api.logger, api.pluginConfig, api.registerService(), etc.
 */
import { BridgeService, PluginConfig } from './bridge-service.js';
import { normalizeTokenUsage } from './token-usage.js';
import { Logger } from './ws-client.js';

export interface PluginAPI {
  registerService: (service: {
    id: string;
    start: () => void;
    stop: () => void;
  }) => void;
  registerTool?: (tool: unknown) => void;
  /** Register a hook handler (modern API). */
  on?: (hookName: string, handler: (...args: unknown[]) => void | Promise<void>, opts?: Record<string, unknown>) => void;
  /** Register a hook handler (legacy API). */
  registerHook?: (events: string | string[], handler: (...args: unknown[]) => void | Promise<void>, opts?: Record<string, unknown>) => void;
  logger: Logger;
  pluginConfig?: Record<string, unknown>;
}

const DEFAULT_RETRY: PluginConfig['retry'] = {
  baseMs: 1000,
  maxMs: 30000,
  maxAttempts: 0,
};

const HEARTBEAT_MESSAGE_PROVIDERS = new Set(['heartbeat', 'exec-event', 'cron-event']);
const HEARTBEAT_RUN_CLEANUP_DELAY_MS = 5000;

function resolveConfig(pluginConfig: Record<string, unknown>): PluginConfig {
  const bridge = pluginConfig.bridge as Record<string, unknown> | undefined;
  const gateway = pluginConfig.gateway as Record<string, unknown> | undefined;

  if (!bridge?.url) throw new Error('bridge.url is required');
  if (!bridge.token) throw new Error('bridge.token is required');
  if (!bridge.userId) throw new Error('bridge.userId is required');
  if (!gateway?.url) throw new Error('gateway.url is required');
  if (!gateway.token) throw new Error('gateway.token is required');
  if (!gateway.clientId) throw new Error('gateway.clientId is required');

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

function createPlugin() {
  let service: BridgeService | null = null;
  let hookSeq = 0;

  return {
    id: 'soul-bridge',
    name: 'soul-bridge',
    description: 'SoulStore bridge: dual-WS relay between Core and local OpenClaw Gateway',

    register(api: PluginAPI) {
      const logger = api.logger;
      const pluginConfig = api.pluginConfig ?? {};

      let config: PluginConfig;
      try {
        config = resolveConfig(pluginConfig);
      } catch (err) {
        logger.error(`[soul-bridge] config error: ${String(err)}`);
        throw err;
      }

      const heartbeatRunIds = new Set<string>();

      function readRunId(source: unknown): string | null {
        if (!source || typeof source !== 'object') return null;
        const runId = (source as Record<string, unknown>).runId;
        if (typeof runId !== 'string') return null;
        const normalized = runId.trim();
        return normalized || null;
      }

      function isHeartbeatProvider(provider: unknown): boolean {
        if (typeof provider !== 'string') return false;
        return HEARTBEAT_MESSAGE_PROVIDERS.has(provider.trim());
      }

      function rememberHeartbeatRun(event: unknown, ctx: unknown): string | null {
        if (!ctx || typeof ctx !== 'object') return null;
        const provider = (ctx as Record<string, unknown>).messageProvider;
        if (!isHeartbeatProvider(provider)) {
          return null;
        }
        const runId = readRunId(event);
        if (!runId) {
          return null;
        }
        heartbeatRunIds.add(runId);
        logger.info(
          `[soul-bridge] heartbeat run detected: runId=${runId}, provider=${String(provider)}`,
        );
        return runId;
      }

      function scheduleHeartbeatRunCleanup(runId: string | null): void {
        if (!runId || !heartbeatRunIds.has(runId)) {
          return;
        }
        setTimeout(() => {
          heartbeatRunIds.delete(runId);
        }, HEARTBEAT_RUN_CLEANUP_DELAY_MS);
      }

      service = new BridgeService({
        config,
        logger,
        version: '1.0.0',
        shouldForwardGatewayFrame(frame) {
          const payload = frame.payload;
          if (!payload || typeof payload !== 'object') {
            return true;
          }
          const runId = readRunId(payload);
          if (!runId || !heartbeatRunIds.has(runId)) {
            return true;
          }
          logger.info(`[soul-bridge] skipping gateway frame for heartbeat runId=${runId}`);
          return false;
        },
      });

      api.registerService({
        id: 'soul-bridge',
        start: () => {
          logger.info('[soul-bridge] starting...');
          service?.start();
        },
        stop: () => {
          logger.info('[soul-bridge] stopping...');
          service?.stop();
        },
      });

      // SEC-008: Register llm_output hook to capture token usage and report to Core
      const registerHook = api.on ?? api.registerHook;
      if (typeof registerHook === 'function') {
        registerHook('llm_input', (event: unknown, ctx: unknown) => {
          try {
            rememberHeartbeatRun(event, ctx);
          } catch (err) {
            logger.warn(`[soul-bridge] llm_input hook error: ${err}`);
          }
        }, { name: 'soul-bridge-heartbeat-llm-input' });

        registerHook('llm_output', (event: unknown, ctx: unknown) => {
          try {
            const e = event as Record<string, unknown>;
            const c = ctx as Record<string, unknown>;
            scheduleHeartbeatRunCleanup(rememberHeartbeatRun(event, ctx) ?? readRunId(event));
            const usage = e.usage as Record<string, unknown> | undefined;
            if (!usage) return;
            const normalizedUsage = normalizeTokenUsage(usage);

            if (
              normalizedUsage.inputTokens === 0 &&
              normalizedUsage.outputTokens === 0 &&
              Object.keys(usage).length > 0
            ) {
              logger.warn(
                `[soul-bridge] llm_output usage parsed as zero; keys=${Object.keys(usage).join(',')}`,
              );
            }

            const frame = {
              type: 'event',
              event: 'token.usage',
              payload: {
                runId: e.runId ?? null,
                seq: ++hookSeq,
                sessionKey: c.sessionKey ?? 'default',
                provider: e.provider ?? null,
                model: e.model ?? null,
                usage: normalizedUsage,
              },
            };

            const sent = service?.sendToBridge(frame);
            logger.info(
              `[soul-bridge] token.usage reported: model=${frame.payload.model} ` +
              `in=${frame.payload.usage.inputTokens} out=${frame.payload.usage.outputTokens} sent=${sent}`,
            );
          } catch (err) {
            logger.warn(`[soul-bridge] llm_output hook error: ${err}`);
          }
        }, { name: 'soul-bridge-token-usage' });

        registerHook('agent_end', (event: unknown, ctx: unknown) => {
          try {
            scheduleHeartbeatRunCleanup(rememberHeartbeatRun(event, ctx) ?? readRunId(event));
          } catch (err) {
            logger.warn(`[soul-bridge] agent_end hook error: ${err}`);
          }
        }, { name: 'soul-bridge-heartbeat-agent-end' });
        logger.info('[soul-bridge] llm_output hook registered');
      } else {
        logger.warn('[soul-bridge] no hook API available — token usage reporting disabled');
      }

      logger.info('[soul-bridge] registered');
    },
  };
}

export default createPlugin();
