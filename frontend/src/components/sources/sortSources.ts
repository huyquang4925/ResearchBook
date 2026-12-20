import type { Source } from "../../api/types";

export type SortKey = "added" | "newest" | "name" | "type";

export function sortSources(list: Source[], key: SortKey, locale: string): Source[] {
  const out = [...list];
  if (key === "newest") return out.reverse();
  if (key !== "name" && key !== "type") return out;
  const collator = new Intl.Collator(locale, { numeric: true });
  return out.sort((a, b) => {
    if (key === "type" && a.type !== b.type) return a.type.localeCompare(b.type);
    return collator.compare(a.title, b.title);
  });
}
