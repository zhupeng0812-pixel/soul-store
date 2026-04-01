import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";
import { createMetasoWebSearchProvider } from "./src/metaso-search-provider.js";

export default definePluginEntry({
  id: "metaso",
  name: "Metaso Provider",
  description: "Metaso web_search provider for China-focused search stability",
  register(api) {
    api.registerWebSearchProvider(createMetasoWebSearchProvider());
  },
});
