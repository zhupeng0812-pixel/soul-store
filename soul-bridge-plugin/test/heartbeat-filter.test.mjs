import test from 'node:test';
import assert from 'node:assert/strict';

import plugin from '../dist/index.js';
import { BridgeService } from '../dist/bridge-service.js';

function createLogger() {
  return {
    info() {},
    warn() {},
    error() {},
    debug() {},
  };
}

function createPluginConfig() {
  return {
    bridge: {
      url: 'ws://bridge.example/ws',
      token: 'bridge-token',
      userId: 'user-1',
    },
    gateway: {
      url: 'ws://gateway.example/ws',
      token: 'gateway-token',
      clientId: 'gateway-client',
    },
  };
}

test('plugin registers heartbeat-tracking hooks alongside llm_output', () => {
  const registeredHooks = [];

  plugin.register({
    logger: createLogger(),
    pluginConfig: createPluginConfig(),
    registerService() {},
    on(name, handler) {
      registeredHooks.push({ name, handler });
    },
  });

  assert.deepEqual(
    registeredHooks.map((item) => item.name),
    ['llm_input', 'llm_output', 'agent_end'],
  );
});

test('BridgeService drops gateway frames rejected by the forwarding filter', () => {
  const forwarded = [];
  const service = new BridgeService({
    config: {
      bridge: {
        url: 'ws://bridge.example/ws',
        token: 'bridge-token',
        userId: 'user-1',
      },
      gateway: {
        url: 'ws://gateway.example/ws',
        token: 'gateway-token',
        clientId: 'gateway-client',
      },
      retry: {
        baseMs: 1000,
        maxMs: 5000,
        maxAttempts: 1,
      },
    },
    logger: createLogger(),
    shouldForwardGatewayFrame(frame) {
      return frame?.payload?.runId !== 'heartbeat-run-1';
    },
  });

  service.stopped = false;
  service.bridgeClient = {
    isReady: () => true,
    send: (frame) => {
      forwarded.push(frame);
      return true;
    },
  };

  service.handleGatewayMessage({
    type: 'event',
    event: 'chat',
    payload: {
      runId: 'heartbeat-run-1',
      state: 'final',
      message: { role: 'assistant', content: [{ type: 'text', text: 'HEARTBEAT_OK' }] },
    },
  });

  assert.equal(forwarded.length, 0);
});
