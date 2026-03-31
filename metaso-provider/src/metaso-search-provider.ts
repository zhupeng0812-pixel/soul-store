import { Type } from "@sinclair/typebox";
import {
  enablePluginInConfig,
  getScopedCredentialValue,
  readNumberParam,
  readStringParam,
  resolveProviderWebSearchPluginConfig,
  setProviderWebSearchPluginConfigValue,
  setScopedCredentialValue,
  type WebSearchProviderPlugin,
} from "openclaw/plugin-sdk/provider-web-search";
import { runMetasoSearch } from "./metaso-client.js";

const MetasoSearchSchema = Type.Object(
  {
    query: Type.String({ description: "Search query string." }),
    count: Type.Optional(
      Type.Number({
        description: "Number of results to return.",
        minimum: 1,
        maximum: 10,
      }),
    ),
    scope: Type.Optional(
      Type.String({
        description: "Optional Metaso scope such as webpage, document, scholar, image, or video.",
      }),
    ),
    page: Type.Optional(
      Type.Number({
        description: "Optional result page number.",
        minimum: 1,
      }),
    ),
  },
  { additionalProperties: false },
);

export function createMetasoWebSearchProvider(): WebSearchProviderPlugin {
  return {
    id: "metaso",
    label: "Metaso Search",
    hint: "China-stable search results backed by the official Metaso Search API",
    credentialLabel: "Metaso API key",
    envVars: ["METASO_API_KEY"],
    placeholder: "mk-...",
    signupUrl: "https://metaso.cn/search-api/api-keys",
    docsUrl: "https://metaso.cn/search-api/playground",
    autoDetectOrder: 15,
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
    createTool: (ctx) => ({
      description:
        "Search the web using Metaso official Search API. Returns titles, URLs, snippets, and source metadata optimized for Chinese search coverage.",
      parameters: MetasoSearchSchema,
      execute: async (args) =>
        await runMetasoSearch({
          cfg: ctx.config,
          query: readStringParam(args, "query", { required: true }),
          count: readNumberParam(args, "count", { integer: true }),
          scope: readStringParam(args, "scope"),
          page: readNumberParam(args, "page", { integer: true }),
        }),
    }),
  };
}
