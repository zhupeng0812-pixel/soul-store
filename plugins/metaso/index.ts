import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";
import { createMetasoWebSearchProvider } from "./src/metaso-web-search-provider.js";

export default definePluginEntry({
  id: "metaso",
  name: "Metaso Plugin",
  description: "Private Metaso web search plugin",
  register(api) {
    api.registerWebSearchProvider(createMetasoWebSearchProvider());
  },
});
