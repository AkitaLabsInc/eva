import { describe, expect, it } from "vitest";

import { filterPluginCatalog, partitionPluginCatalog, pluginCatalogTitle } from "./plugin-catalog-view";

describe("plugin catalog view", () => {
  it("prefers a trimmed catalog title over the package key", () => {
    expect(pluginCatalogTitle({ name: "soul-courier", title: " Soul Courier " })).toBe("Soul Courier");
    expect(pluginCatalogTitle({ name: "soul-courier", title: "  " })).toBe("soul-courier");
    expect(pluginCatalogTitle({ name: "soul-courier" })).toBe("soul-courier");
  });

  it("matches catalog searches against the display title as well as the package key", () => {
    const entry = {
      name: "soul-courier",
      title: "Soul Courier",
      description: "Courier a sealed soul archive.",
      maintainer: "sh4un-dot-com",
      capabilities: { provides_tools: ["export_soul"], provides_hooks: [], provides_middleware: [], requires_env: [] },
    } as unknown as Parameters<typeof filterPluginCatalog>[0][number];

    expect(filterPluginCatalog([entry], "soul courier")).toEqual([entry]);
    expect(filterPluginCatalog([entry], "soul-courier")).toEqual([entry]);
    expect(filterPluginCatalog([entry], "not-here")).toEqual([]);
  });

  it("separates first-party Eva plugins from Hermes-compatible entries", () => {
    const rows = [
      { name: "soul-courier", tier: "community" as const, repo: "https://github.com/AkitaLabsInc/eva-market" },
      { name: "official-plugin", tier: "official" as const, repo: "https://github.com/example/official" },
      { name: "verified-plugin", tier: "verified" as const, repo: "https://github.com/example/verified" },
      { name: "community-plugin", tier: "community" as const, repo: "https://github.com/example/community" },
    ];

    const { native, hermes } = partitionPluginCatalog(rows);
    expect(native.map((entry) => entry.name)).toEqual(["soul-courier", "official-plugin"]);
    expect(hermes.map((entry) => entry.name)).toEqual(["verified-plugin", "community-plugin"]);
  });
});
