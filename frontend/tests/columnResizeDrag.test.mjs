import assert from "node:assert/strict";
import test from "node:test";
import { startColumnResizeDrag } from "../src/lib/columnResizeDrag.ts";

function pointer(type, pointerId = 1, clientX = 120) {
  return Object.assign(new Event(type), { pointerId, clientX });
}

function setup() {
  const win = new EventTarget();
  const target = new EventTarget();
  const cursor = { cursor: "auto" };
  const moves = [];
  let ends = 0;
  let captured = null;
  target.ownerDocument = { defaultView: win, body: { style: cursor } };
  target.setPointerCapture = (id) => { captured = id; };
  target.hasPointerCapture = (id) => captured === id;
  target.releasePointerCapture = (id) => {
    captured = null;
    target.dispatchEvent(pointer("lostpointercapture", id));
  };
  const cleanup = startColumnResizeDrag(
    target, 1, (event) => moves.push(event.clientX), () => { ends++; },
  );
  return { win, target, cursor, moves, cleanup, ends: () => ends };
}

for (const trigger of ["pointerup", "pointercancel", "lostpointercapture", "blur", "unmount"]) {
  test(`resize ends and removes its listeners on ${trigger}`, () => {
    const { win, target, cursor, moves, cleanup, ends } = setup();
    assert.equal(cursor.cursor, "col-resize");
    assert.equal(target.hasPointerCapture(1), true);
    win.dispatchEvent(pointer("pointermove", 1, 150));
    win.dispatchEvent(pointer("pointermove", 2, 200));
    win.dispatchEvent(pointer("pointerup", 2));
    assert.deepEqual(moves, [150]);
    assert.equal(ends(), 0);

    if (trigger === "unmount") cleanup();
    else if (trigger === "lostpointercapture") target.releasePointerCapture(1);
    else if (trigger === "blur") win.dispatchEvent(new Event("blur"));
    else win.dispatchEvent(pointer(trigger));

    assert.equal(cursor.cursor, "auto");
    assert.equal(target.hasPointerCapture(1), false);
    assert.equal(ends(), 1);
    win.dispatchEvent(pointer("pointermove", 1, 250));
    win.dispatchEvent(pointer("pointerup"));
    cleanup();
    assert.deepEqual(moves, [150]);
    assert.equal(ends(), 1);
  });
}
