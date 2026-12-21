import assert from "node:assert/strict";
import test from "node:test";
import { filterNotes } from "../src/components/studio/noteSearch.ts";

const notes = [
  { id: "n1", title: "Động lực học tập", content: "Ghi chú về phương pháp đọc sâu." },
  { id: "n2", title: "Kế hoạch tuần", content: "Ghi chú ôn tập chương 3 và làm thẻ ghi nhớ." },
  { id: "n3", title: "Hội thảo sinh học", content: "Cá voi xanh và rạn san hô." },
];

test("matches note titles without case or Vietnamese accents, including Đ", () => {
  assert.deepEqual(filterNotes(notes, "dong luc").map((n) => n.id), ["n1"]);
  assert.deepEqual(filterNotes(notes, "ĐỘNG LỰC").map((n) => n.id), ["n1"]);
  assert.deepEqual(filterNotes(notes, "ke hoach").map((n) => n.id), ["n2"]);
  assert.deepEqual(filterNotes(notes, "hoi thao").map((n) => n.id), ["n3"]);
});

test("matches already-loaded content and preserves original order", () => {
  assert.deepEqual(filterNotes(notes, "ghi chu").map((n) => n.id), ["n1", "n2"]);
  assert.deepEqual(filterNotes(notes, "  chuong 3  ").map((n) => n.id), ["n2"]);
  assert.deepEqual(filterNotes(notes, "voi xanh").map((n) => n.id), ["n3"]);
});

test("does not match ids or unrelated fields", () => {
  assert.deepEqual(filterNotes(notes, "n1"), []);
});

test("empty or whitespace-only query restores every note in its original order", () => {
  for (const query of ["", "   ", "\t\n  "]) {
    const shown = filterNotes(notes, query);
    assert.deepEqual(shown, notes);
    assert.deepEqual(shown.map((n) => n.id), ["n1", "n2", "n3"]);
  }
  assert.deepEqual(notes.map((n) => n.id), ["n1", "n2", "n3"]);
});

test("a query with no matching title or content returns an empty list", () => {
  assert.deepEqual(filterNotes(notes, "khong co ket qua"), []);
});
