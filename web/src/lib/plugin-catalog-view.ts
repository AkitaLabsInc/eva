import { isEvaNativePlugin } from "@hermes/shared";

import type { CatalogEntry } from "./api-plugins";

export function pluginCatalogTitle(entry: Pick<CatalogEntry, "name" | "title">): string {
  return entry.title?.trim() || entry.name;
}

export function filterPluginCatalog(entries: CatalogEntry[], search: string): CatalogEntry[] {
  const q = search.trim().toLowerCase();
  if (!q) return entries;
  return entries.filter((entry) =>
    [
      entry.title ?? "",
      entry.name,
      entry.description,
      entry.maintainer,
      ...entry.capabilities.provides_tools,
    ].some((haystack) => haystack.toLowerCase().includes(q)),
  );
}

export function partitionPluginCatalog<T extends Pick<CatalogEntry, "tier" | "repo">>(
  entries: readonly T[],
): { native: T[]; hermes: T[] } {
  const native: T[] = [];
  const hermes: T[] = [];
  for (const entry of entries) {
    (isEvaNativePlugin(entry) ? native : hermes).push(entry);
  }
  return { native, hermes };
}
