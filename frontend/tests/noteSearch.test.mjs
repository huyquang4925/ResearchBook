import assert from "node:assert/strict";
import test from "node:test";
import { filterNotes, indexNotes, searchNotes } from "../src/components/studio/noteSearch.ts";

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

test("phrases match across line breaks and repeated spaces", () => {
  const wrapped = [{ id: "w", title: "Ôn thi", content: "Phương pháp\nđọc   sâu để nhớ lâu." }];
  assert.deepEqual(filterNotes(wrapped, "phuong phap doc").map((n) => n.id), ["w"]);
  assert.deepEqual(filterNotes(wrapped, "doc  sau").map((n) => n.id), ["w"]);
});

test("a phrase does not match across the title and the content", () => {
  const split = [{ id: "s", title: "Kế hoạch", content: "tuần sau" }];
  assert.deepEqual(filterNotes(split, "ke hoach tuan"), []);
});

test("citation markers, link targets and markdown symbols are not searchable", () => {
  const marked = [
    { id: "c", title: "Tóm tắt", content: "## Ý chính\n**Cá voi** sống ở biển [1, 2]. Xem [bài viết](https://example.com/ca-heo)." },
  ];
  assert.deepEqual(filterNotes(marked, "1"), []);
  assert.deepEqual(filterNotes(marked, "##"), marked);
  assert.deepEqual(filterNotes(marked, "ca heo"), []);
  assert.deepEqual(filterNotes(marked, "ca voi song").map((n) => n.id), ["c"]);
  assert.deepEqual(filterNotes(marked, "bai viet").map((n) => n.id), ["c"]);
});

test("quiz and flashcard notes are searched by title only", () => {
  const study = [
    { id: "q", kind: "quiz", title: "Kiểm tra chương 1", content: "Câu 1. Thủ đô?\nA. Huế\nĐáp án: A" },
    { id: "f", kind: "flashcards", title: "Thẻ từ vựng", content: "Mặt trước: apple\nMặt sau: quả táo" },
    { id: "m", kind: "summary", title: "Tóm tắt", content: "Đáp án của bài tập nằm ở chương 2." },
  ];
  assert.deepEqual(filterNotes(study, "dap an").map((n) => n.id), ["m"]);
  assert.deepEqual(filterNotes(study, "qua tao"), []);
  assert.deepEqual(filterNotes(study, "kiem tra").map((n) => n.id), ["q"]);
});

test("a prebuilt index gives the same results as filterNotes", () => {
  const index = indexNotes(notes);
  for (const query of ["ghi chu", "dong luc", "", "khong co"]) {
    assert.deepEqual(searchNotes(index, query), filterNotes(notes, query));
  }
});
