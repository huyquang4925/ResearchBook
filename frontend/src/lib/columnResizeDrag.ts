export function startColumnResizeDrag(
  target: HTMLElement,
  pointerId: number,
  onMove: (event: PointerEvent) => void,
  onEnd: () => void,
): () => void {
  const doc = target.ownerDocument;
  const win = doc.defaultView ?? window;
  const previousCursor = doc.body.style.cursor;
  let active = true;

  const move = (event: PointerEvent) => {
    if (event.pointerId === pointerId) onMove(event);
  };
  const endPointer = (event: PointerEvent) => {
    if (event.pointerId === pointerId) finish();
  };
  const finish = () => {
    if (!active) return;
    active = false;
    win.removeEventListener("pointermove", move);
    win.removeEventListener("pointerup", endPointer);
    win.removeEventListener("pointercancel", endPointer);
    win.removeEventListener("blur", finish);
    target.removeEventListener("lostpointercapture", endPointer);
    if (target.hasPointerCapture(pointerId)) target.releasePointerCapture(pointerId);
    doc.body.style.cursor = previousCursor;
    onEnd();
  };

  target.setPointerCapture(pointerId);
  doc.body.style.cursor = "col-resize";
  win.addEventListener("pointermove", move);
  win.addEventListener("pointerup", endPointer);
  win.addEventListener("pointercancel", endPointer);
  win.addEventListener("blur", finish);
  target.addEventListener("lostpointercapture", endPointer);
  return finish;
}
