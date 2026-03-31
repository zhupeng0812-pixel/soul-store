import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

const { runMetasoSearch } = vi.hoisted(() => ({
  runMetasoSearch: vi.fn(async (params: Record<string, unknown>) => params),
}));

vi.mock("../src/metaso-client.js", () => ({
  runMetasoSearch,
}));

describe("metaso web search provider", () => {
  let createMetasoWebSearchProvider: typeof import("../src/metaso-search-provider.js").createMetasoWebSearchProvider;
  let plugin: typeof import("../index.js").default;

  beforeAll(async () => {
    ({ createMetasoWebSearchProvider } = await import("../src/metaso-search-provider.js"));
    ({ default: plugin } = await import("../index.js"));
  });

  beforeEach(() => {
    runMetasoSearch.mockReset();
    runMetasoSearch.mockImplementation(async (params: Record<string, unknown>) => params);
  });

  it("registers the provider via the plugin entry", () => {
    const webSearchProviders: unknown[] = [];

    plugin.register({
      registerWebSearchProvider(provider: unknown) {
        webSearchProviders.push(provider);
      },
    } as never);

    expect(plugin.id).toBe("metaso");
    expect(webSearchProviders).toHaveLength(1);
    expect((webSearchProviders[0] as { id?: string }).id).toBe("metaso");
  });

  it("exposes Metaso-specific metadata and enables the plugin in config", () => {
    const provider = createMetasoWebSearchProvider();
    if (!provider.applySelectionConfig) {
      throw new Error("Expected applySelectionConfig to be defined");
    }

    const applied = provider.applySelectionConfig({});

    expect(provider.id).toBe("metaso");
    expect(provider.label).toBe("Metaso Search");
    expect(provider.credentialLabel).toBe("Metaso API key");
    expect(provider.envVars).toEqual(["METASO_API_KEY"]);
    expect(provider.credentialPath).toBe("plugins.entries.metaso.config.webSearch.apiKey");
    expect(provider.docsUrl).toBe("https://metaso.cn/search-api/playground");
    expect(applied.plugins?.entries?.metaso?.enabled).toBe(true);
  });

  it("maps generic tool arguments into Metaso search params", async () => {
    const provider = createMetasoWebSearchProvider();
    const tool = provider.createTool({
      config: { test: true },
    } as never);

    if (!tool) {
      throw new Error("Expected tool definition");
    }

    const result = await tool.execute({
      query: "OpenClaw",
      count: 2,
      scope: "webpage",
      page: 3,
    });

    expect(runMetasoSearch).toHaveBeenCalledWith({
      cfg: { test: true },
      query: "OpenClaw",
      count: 2,
      scope: "webpage",
      page: 3,
    });
    expect(result).toEqual({
      cfg: { test: true },
      query: "OpenClaw",
      count: 2,
      scope: "webpage",
      page: 3,
    });
  });
});
