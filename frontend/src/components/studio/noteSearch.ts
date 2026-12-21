import type { Note } from "../../api/types";
import { fold } from "../../lib/fold.ts";

export type SearchableNote = Pick<Note, "title" | "content"> & { kind?: Note["kind"] };

export type IndexedNote<T> = { note: T; text: string };

const TITLE_ONLY_KINDS = new Set<Note["kind"]>(["quiz", "flashcards"]);
const CITATION = /\[\s*\d{1,3}(?:\s*[,;\-–]\s*\d{1,3})*\s*\]/g;
const LINK_TARGET = /\]\([^)]*\)/g;
const MARKUP = /[#*_`>|~[\]]+/g;

export function searchText(s: string): string {
  return fold(s.replace(CITATION, " ").replace(LINK_TARGET, "]").replace(MARKUP, " "))
    .replace(/\s+/g, " ")
    .trim();
}

export function indexNotes<T extends SearchableNote>(notes: T[]): IndexedNote<T>[] {
  return notes.map((note) => {
    const parts = [searchText(note.title)];
    if (!note.kind || !TITLE_ONLY_KINDS.has(note.kind)) parts.push(searchText(note.content ?? ""));
    return { note, text: parts.join("\n") };
  });
}

export function searchNotes<T>(index: IndexedNote<T>[], query: string): T[] {
  const q = searchText(query);
  if (!q) return index.map((i) => i.note);
  return index.filter((i) => i.text.includes(q)).map((i) => i.note);
}

/** Lọc ghi chú đã tải theo tiêu đề hoặc nội dung, không phân biệt hoa thường / dấu tiếng Việt. */
export function filterNotes<T extends SearchableNote>(notes: T[], query: string): T[] {
  return searchNotes(indexNotes(notes), query);
}
