import type { OpenClawConfig } from "openclaw/plugin-sdk";
import {
  readConfiguredSecretString,
  readProviderEnvValue,
  resolveProviderWebSearchPluginConfig,
  resolveSearchCount,
  resolveSiteName,
  wrapWebContent,
} from "openclaw/plugin-sdk/provider-web-search";

const DEFAULT_METASO_BASE_URL = "https://metaso.cn";
const DEFAULT_METASO_SCOPE = "webpage";
const DEFAULT_METASO_COUNT = 5;
const METASO_SEARCH_PATH = "/api/v1/search";
const METASO_API_KEY_ERROR =
  "web_search (metaso) needs a Metaso API key. Set METASO_API_KEY in the Gateway environment, or configure plugins.entries.metaso.config.webSearch.apiKey.";

type MetasoWebSearchConfig = {
  apiKey?: unknown;
  baseUrl?: string;
  scope?: string;
  defaultSize?: number;
};

type MetasoSearchParams = {
  cfg?: OpenClawConfig;
  query: string;
  count?: number;
  scope?: string;
  page?: number;
  fetchImpl?: typeof fetch;
};

type MetasoSearchResponse = {
  credits?: number;
  total?: number;
  webpages?: MetasoWebpageResult[];
  errCode?: number;
  errMsg?: string;
};

type MetasoWebpageResult = {
  title?: string;
  link?: string;
  snippet?: string;
  position?: number;
  date?: string;
  score?: string;
};

function resolveMetasoWebSearchConfig(cfg?: OpenClawConfig): MetasoWebSearchConfig {
  const scoped = resolveProviderWebSearchPluginConfig(cfg, "metaso");
  if (!scoped || typeof scoped !== "object" || Array.isArray(scoped)) {
    return {};
  }

  const record = scoped as Record<string, unknown>;
  return {
    apiKey: record.apiKey,
    baseUrl: typeof record.baseUrl === "string" ? record.baseUrl : undefined,
    scope: typeof record.scope === "string" ? record.scope : undefined,
    defaultSize: typeof record.defaultSize === "number" ? record.defaultSize : undefined,
  };
}

function resolveMetasoApiKey(config: MetasoWebSearchConfig): string | undefined {
  return (
    readConfiguredSecretString(
      config.apiKey,
      "plugins.entries.metaso.config.webSearch.apiKey",
    ) ?? readProviderEnvValue(["METASO_API_KEY"])
  );
}

function resolveMetasoEndpoint(baseUrl?: string): string {
  const normalized = (baseUrl?.trim() || DEFAULT_METASO_BASE_URL).replace(/\/+$/, "");

  if (normalized.endsWith(METASO_SEARCH_PATH)) {
    return normalized;
  }

  if (normalized.endsWith("/api/v1")) {
    return `${normalized}/search`;
  }

  return `${normalized}${METASO_SEARCH_PATH}`;
}

function resolveMetasoSource(url: string): string | undefined {
  try {
    return new URL(url).hostname;
  } catch {
    return resolveSiteName(url) || undefined;
  }
}

function normalizeMetasoCount(count?: number, defaultSize?: number): number {
  return resolveSearchCount(count ?? defaultSize, DEFAULT_METASO_COUNT);
}

export async function runMetasoSearch(params: MetasoSearchParams): Promise<Record<string, unknown>> {
  const config = resolveMetasoWebSearchConfig(params.cfg);
  const apiKey = resolveMetasoApiKey(config);

  if (!apiKey) {
    throw new Error(METASO_API_KEY_ERROR);
  }

  const url = resolveMetasoEndpoint(config.baseUrl);
  const scope = params.scope?.trim() || config.scope?.trim() || DEFAULT_METASO_SCOPE;
  const size = normalizeMetasoCount(params.count, config.defaultSize);
  const requestBody = {
    q: params.query,
    scope,
    size,
  };

  const startedAt = Date.now();
  const fetchImpl = params.fetchImpl ?? fetch;
  const response = await fetchImpl(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(requestBody),
  });

  if (!response.ok) {
    const detail = await response.text().catch(() => "");
    throw new Error(`Metaso Search API error (${response.status}): ${detail || response.statusText}`);
  }

  const payload = (await response.json()) as MetasoSearchResponse;
  if (typeof payload.errCode === "number" && payload.errCode !== 0) {
    throw new Error(`Metaso Search API error (${payload.errCode}): ${payload.errMsg || "unknown error"}`);
  }

  const webpages = Array.isArray(payload.webpages) ? payload.webpages : [];
  const results = webpages.slice(0, size).map((entry, index) => {
    const url = typeof entry.link === "string" ? entry.link : "";
    const source = url ? resolveMetasoSource(url) : undefined;

    return {
      title: entry.title ? wrapWebContent(entry.title, "web_search") : "",
      url,
      snippet: entry.snippet ? wrapWebContent(entry.snippet, "web_search") : "",
      source,
      siteName: source,
      rank: typeof entry.position === "number" ? entry.position : index + 1,
      published: typeof entry.date === "string" ? entry.date : undefined,
      score: typeof entry.score === "string" ? entry.score : undefined,
    };
  });

  return {
    query: params.query,
    provider: "metaso",
    count: results.length,
    total: typeof payload.total === "number" ? payload.total : results.length,
    credits: typeof payload.credits === "number" ? payload.credits : undefined,
    tookMs: Date.now() - startedAt,
    externalContent: {
      untrusted: true,
      source: "web_search",
      provider: "metaso",
      wrapped: true,
    },
    results,
  };
}
