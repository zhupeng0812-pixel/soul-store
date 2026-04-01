import { Type } from "@sinclair/typebox";
import {
  DEFAULT_SEARCH_COUNT,
  buildSearchCacheKey,
  buildUnsupportedSearchFilterResponse,
  enablePluginInConfig,
  getScopedCredentialValue,
  mergeScopedSearchConfig,
  postTrustedWebToolsJson,
  readCachedSearchPayload,
  readConfiguredSecretString,
  readNumberParam,
  readProviderEnvValue,
  readStringParam,
  resolveProviderWebSearchPluginConfig,
  resolveSearchCacheTtlMs,
  resolveSearchTimeoutSeconds,
  resolveSiteName,
  setProviderWebSearchPluginConfigValue,
  setScopedCredentialValue,
  type SearchConfigRecord,
  type WebSearchProviderPlugin,
  wrapWebContent,
  writeCachedSearchPayload,
} from "openclaw/plugin-sdk/provider-web-search";

const DEFAULT_METASO_BASE_URL = "https://metaso.cn";
const METASO_SEARCH_PATH = "/api/v1/search";
const METASO_MAX_SEARCH_COUNT = 100;
const METASO_DOCS_URL = "https://metaso.cn/search-api/playground";
const METASO_SCOPES = ["webpage", "document", "scholar", "image", "video", "podcast"] as const;

type MetasoConfig = {
  apiKey?: string;
  baseUrl?: string;
};

type MetasoScope = (typeof METASO_SCOPES)[number];

type MetasoResult = {
  title: string;
  url: string;
  description: string;
  content?: string;
  published?: string;
  siteName?: string;
};

const GenericMetasoSearchSchema = Type.Object(
  {
    query: Type.String({ description: "Search query string." }),
    count: Type.Optional(
      Type.Number({
        description: "Number of results to return (1-100).",
        minimum: 1,
        maximum: METASO_MAX_SEARCH_COUNT,
      }),
    ),
    scope: Type.Optional(
      Type.Unsafe<MetasoScope>({
        type: "string",
        enum: [...METASO_SCOPES],
        description: "Metaso search scope.",
      }),
    ),
    page: Type.Optional(
      Type.Number({
        description: "Page number to fetch when you want page-based results.",
        minimum: 1,
        maximum: 10,
      }),
    ),
    includeSummary: Type.Optional(
      Type.Boolean({
        description: "Ask Metaso to improve recall with summary information.",
      }),
    ),
    includeRawContent: Type.Optional(
      Type.Boolean({
        description: "Ask Metaso to include raw content for webpage searches.",
      }),
    ),
    conciseSnippet: Type.Optional(
      Type.Boolean({
        description: "Ask Metaso to return concise matched snippets.",
      }),
    ),
  },
  { additionalProperties: false },
);

function resolveMetasoConfig(searchConfig?: SearchConfigRecord): MetasoConfig {
  const metaso = searchConfig?.metaso;
  return metaso && typeof metaso === "object" && !Array.isArray(metaso)
    ? (metaso as MetasoConfig)
    : {};
}

function resolveMetasoApiKey(config?: MetasoConfig): string | undefined {
  return (
    readConfiguredSecretString(config?.apiKey, "plugins.entries.metaso.config.webSearch.apiKey") ??
    readProviderEnvValue(["METASO_API_KEY"])
  );
}

function resolveMetasoBaseUrl(config?: MetasoConfig): string {
  const configured = typeof config?.baseUrl === "string" ? config.baseUrl.trim() : "";
  return configured || DEFAULT_METASO_BASE_URL;
}

function resolveMetasoSearchUrl(baseUrl: string): string {
  try {
    const url = new URL(baseUrl);
    url.pathname = url.pathname.replace(/\/$/, "") + METASO_SEARCH_PATH;
    return url.toString();
  } catch {
    return `${DEFAULT_METASO_BASE_URL}${METASO_SEARCH_PATH}`;
  }
}

function readBooleanParam(params: Record<string, unknown>, key: string): boolean | undefined {
  const value = params[key];
  if (typeof value === "boolean") {
    return value;
  }
  if (typeof value === "string") {
    const normalized = value.trim().toLowerCase();
    if (normalized === "true") {
      return true;
    }
    if (normalized === "false") {
      return false;
    }
  }
  return undefined;
}

function resolveMetasoScope(value: unknown): MetasoScope {
  if (typeof value !== "string") {
    return "webpage";
  }
  const normalized = value.trim().toLowerCase();
  return METASO_SCOPES.includes(normalized as MetasoScope)
    ? (normalized as MetasoScope)
    : "webpage";
}

function resolveMetasoSearchCount(value: unknown, fallback = DEFAULT_SEARCH_COUNT): number {
  const parsed = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(parsed)) {
    return fallback;
  }
  return Math.max(1, Math.min(METASO_MAX_SEARCH_COUNT, Math.floor(parsed)));
}

function pickString(record: Record<string, unknown>, keys: string[]): string | undefined {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === "string") {
      const trimmed = value.trim();
      if (trimmed) {
        return trimmed;
      }
    }
  }
  return undefined;
}

function normalizeMetasoResult(entry: unknown): MetasoResult | null {
  if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
    return null;
  }

  const record = entry as Record<string, unknown>;
  const url = pickString(record, ["url", "link", "sourceUrl", "pageUrl", "webUrl"]);
  if (!url) {
    return null;
  }

  const title = pickString(record, ["title", "name", "headline"]) ?? url;
  const description =
    pickString(record, ["snippet", "description", "summary", "abstract", "content"]) ?? "";
  const content = pickString(record, ["rawContent", "raw_content", "content", "fullText"]);
  const published = pickString(record, [
    "publishTime",
    "publishedDate",
    "published",
    "date",
    "time",
    "published_at",
  ]);

  return {
    title,
    url,
    description,
    ...(content ? { content } : {}),
    ...(published ? { published } : {}),
    ...(resolveSiteName(url) ? { siteName: resolveSiteName(url) } : {}),
  };
}

function findMetasoResultsArray(payload: unknown): unknown[] {
  if (Array.isArray(payload)) {
    return payload;
  }
  if (!payload || typeof payload !== "object") {
    return [];
  }

  const record = payload as Record<string, unknown>;
  const directKeys = [
    "results",
    "items",
    "data",
    "searchResults",
    "search_results",
    "webpages",
    "webPages",
  ];
  for (const key of directKeys) {
    if (Array.isArray(record[key])) {
      return record[key] as unknown[];
    }
  }

  const nestedKeys = ["data", "result", "response"];
  for (const key of nestedKeys) {
    const nested = record[key];
    if (nested && typeof nested === "object" && !Array.isArray(nested)) {
      const nestedRecord = nested as Record<string, unknown>;
      for (const nestedKey of directKeys) {
        if (Array.isArray(nestedRecord[nestedKey])) {
          return nestedRecord[nestedKey] as unknown[];
        }
      }
    }
  }

  return [];
}

function extractMetasoResults(payload: unknown): MetasoResult[] {
  return findMetasoResultsArray(payload)
    .map(normalizeMetasoResult)
    .filter(Boolean) as MetasoResult[];
}

function resolveMetasoAnswer(payload: unknown): string | undefined {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    return undefined;
  }
  const record = payload as Record<string, unknown>;
  return pickString(record, ["summary", "answer", "content"]);
}

function createMetasoToolDefinition(searchConfig?: SearchConfigRecord) {
  return {
    description:
      "Search the web using Metaso. Returns structured results with snippets from Metaso Search API.",
    parameters: GenericMetasoSearchSchema,
    execute: async (args: Record<string, unknown>) => {
      const unsupported = buildUnsupportedSearchFilterResponse(args, "metaso", METASO_DOCS_URL);
      if (unsupported) {
        return unsupported;
      }

      const metasoConfig = resolveMetasoConfig(searchConfig);
      const apiKey = resolveMetasoApiKey(metasoConfig);
      if (!apiKey) {
        throw new Error(
          "web_search (metaso) needs a Metaso API key. Set METASO_API_KEY in the Gateway environment, or configure plugins.entries.metaso.config.webSearch.apiKey.",
        );
      }

      const query = readStringParam(args, "query", { required: true }) ?? "";
      const count = resolveMetasoSearchCount(readNumberParam(args, "count", { integer: true }));
      const page = readNumberParam(args, "page", { integer: true });
      const scope = resolveMetasoScope(args.scope);
      const includeSummary = readBooleanParam(args, "includeSummary");
      const includeRawContent = readBooleanParam(args, "includeRawContent");
      const conciseSnippet = readBooleanParam(args, "conciseSnippet");
      const timeoutSeconds = resolveSearchTimeoutSeconds(searchConfig);
      const cacheTtlMs = resolveSearchCacheTtlMs(searchConfig);
      const baseUrl = resolveMetasoBaseUrl(metasoConfig);
      const url = resolveMetasoSearchUrl(baseUrl);

      const cacheKey = buildSearchCacheKey([
        "metaso",
        url,
        query,
        page,
        count,
        scope,
        includeSummary,
        scope === "webpage" ? includeRawContent : undefined,
        conciseSnippet,
      ]);
      const cached = readCachedSearchPayload(cacheKey);
      if (cached) {
        return cached;
      }

      const requestBody: Record<string, unknown> = {
        q: query,
        scope,
        ...(typeof page === "number" && page > 0 ? { page } : { size: count }),
        ...(includeSummary !== undefined ? { includeSummary } : {}),
        ...(scope === "webpage" && includeRawContent !== undefined ? { includeRawContent } : {}),
        ...(conciseSnippet !== undefined ? { conciseSnippet } : {}),
      };

      const start = Date.now();
      const payload = await postTrustedWebToolsJson(
        {
          url,
          timeoutSeconds,
          apiKey,
          body: requestBody,
          errorLabel: "Metaso Search",
        },
        async (response) => (await response.json()) as Record<string, unknown>,
      );

      const results = extractMetasoResults(payload).map((entry) => ({
        title: wrapWebContent(entry.title, "web_search"),
        url: entry.url,
        description: wrapWebContent(entry.description, "web_search"),
        ...(entry.content ? { content: wrapWebContent(entry.content, "web_search") } : {}),
        ...(entry.published ? { published: entry.published } : {}),
        ...(entry.siteName ? { siteName: entry.siteName } : {}),
      }));

      const answer = resolveMetasoAnswer(payload);
      const result: Record<string, unknown> = {
        query,
        provider: "metaso",
        count: results.length,
        tookMs: Date.now() - start,
        externalContent: {
          untrusted: true,
          source: "web_search",
          provider: "metaso",
          wrapped: true,
        },
        results,
      };
      if (answer) {
        result.answer = wrapWebContent(answer, "web_search");
      }

      writeCachedSearchPayload(cacheKey, result, cacheTtlMs);
      return result;
    },
  };
}

export function createMetasoWebSearchProvider(): WebSearchProviderPlugin {
  return {
    id: "metaso",
    label: "Metaso Search",
    hint: "Realtime search results from Metaso Search API",
    onboardingScopes: ["text-inference"],
    credentialLabel: "Metaso API key",
    envVars: ["METASO_API_KEY"],
    placeholder: "your-metaso-api-key",
    signupUrl: "https://metaso.cn/search-api/api-keys",
    docsUrl: "https://metaso.cn/search-api/playground",
    autoDetectOrder: 55,
    credentialPath: "plugins.entries.metaso.config.webSearch.apiKey",
    inactiveSecretPaths: ["plugins.entries.metaso.config.webSearch.apiKey"],
    getCredentialValue: (searchConfig) => getScopedCredentialValue(searchConfig, "metaso"),
    setCredentialValue: (searchConfigTarget, value) =>
      setScopedCredentialValue(searchConfigTarget, "metaso", value),
    getConfiguredCredentialValue: (config) =>
      resolveProviderWebSearchPluginConfig(config, "metaso")?.apiKey,
    setConfiguredCredentialValue: (configTarget, value) => {
      setProviderWebSearchPluginConfigValue(configTarget, "metaso", "apiKey", value);
    },
    applySelectionConfig: (config) => enablePluginInConfig(config, "metaso").config,
    createTool: (ctx) =>
      createMetasoToolDefinition(
        mergeScopedSearchConfig(
          ctx.searchConfig as SearchConfigRecord | undefined,
          "metaso",
          resolveProviderWebSearchPluginConfig(ctx.config, "metaso"),
        ) as SearchConfigRecord | undefined,
      ),
  };
}

export const __testing = {
  extractMetasoResults,
  resolveMetasoApiKey,
  resolveMetasoSearchCount,
  resolveMetasoSearchUrl,
  resolveMetasoAnswer,
} as const;
