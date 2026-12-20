// node --experimental-strip-types --test tests/sortSources.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import { sortSources } from "../src/components/sources/sortSources.ts";

for (const [locale, titles] of [
  ["vi-VN", ["Az", "Âa"]],
  ["en-GB", ["Âa", "Az"]],
  ["fr-FR", ["École", "Être", "Ezra"]],
  ["es-ES", ["Nz", "Ña"]],
  ["zh-CN", ["二", "三", "一"]],
]) {
  test(`name and same-type titles follow ${locale}`, () => {
    const list = titles.map((title) => ({ type: "pdf", title })).reverse();
    for (const key of ["name", "type"]) {
      assert.deepEqual(sortSources(list, key, locale).map((s) => s.title), titles);
    }
  });
}

test("type groups come first, numbers sort naturally and the original order is preserved", () => {
  const a = { type: "pdf", title: "Part 10" };
  const b = { type: "pdf", title: "Part 2" };
  const c = { type: "text", title: "Appendix" };
  const list = [c, a, b];
  assert.deepEqual(sortSources(list, "name", "en-GB"), [c, b, a]);
  assert.deepEqual(sortSources(list, "type", "en-GB"), [b, a, c]);
  assert.deepEqual(sortSources(list, "newest", "en-GB"), [b, a, c]);
  assert.deepEqual(sortSources(list, "added", "en-GB"), [c, a, b]);
  assert.deepEqual(list, [c, a, b]);
});
