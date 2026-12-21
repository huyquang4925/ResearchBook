import type { Note } from "../../api/types";
import { fold } from "../../lib/fold.ts";

export type SearchableNote = Pick<Note, "title" | "content">;

/** Lọc ghi chú đã tải theo tiêu đề hoặc nội dung, không phân biệt hoa thường / dấu tiếng Việt. */
export function filterNotes<T extends SearchableNote>(notes: T[], query: string): T[] {
  const q = fold(query.trim());
  if (!q) return notes;
  return notes.filter((n) => fold(n.title).includes(q) || fold(n.content ?? "").includes(q));
}
