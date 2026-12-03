// Layout check for one page, run in the browser (scripts/layout_check.md says how). Returns a list of problems:
//   hscroll   the page scrolls sideways
//   offright  an element sticks out past the right edge of the window
//   clipped   text cut off inside its own box (overflow hidden/auto with content wider than the box)
//   overlap   two separate pieces of text drawn on top of each other
//   covered   text with another element painted over it (hit test at points along each line; the runner makes the
//             frame as tall as the page so every line is on screen)
//   cramped   a line of text closer than 4 px to a bordered or shadowed box it is not part of (box shadows paint
//             over neighbours without changing their boxes, so a heading with no margin under a card looks cut off)
// An empty list means the page passed at this width. The result is also left in window.__layout, so the check can
// run as a same-origin <script src> under the site's CSP (no eval).
window.__layout = (() => {
  const W = document.documentElement.clientWidth;
  const out = [];
  const name = (el) => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + (typeof el.className === "string" && el.className ? "." + el.className.trim().split(/\s+/).join(".") : "");
  const folded = (el) => { const d = el.closest("details:not([open])"); return d && !el.closest("summary"); };
  const visible = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || folded(el) || el.closest("[hidden], noscript, .sr-only, .skip")) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  // the nearest ancestor that clips or scrolls its content (a scrolling nav, a table wrapper, a <pre>)
  const clipBox = (el) => {
    for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX !== "visible" || cs.overflowY !== "visible") return a.getBoundingClientRect();
    }
    return null;
  };
  const cut = (r, c) => {
    if (!c) return r;
    const left = Math.max(r.left, c.left), right = Math.min(r.right, c.right), top = Math.max(r.top, c.top), bottom = Math.min(r.bottom, c.bottom);
    return right - left > 1 && bottom - top > 1 ? { left, right, top, bottom, width: right - left, height: bottom - top } : null;
  };
  if (document.documentElement.scrollWidth > W + 1) out.push(`hscroll page is ${document.documentElement.scrollWidth}px wide in a ${W}px window`);
  for (const el of document.body.querySelectorAll("*")) {
    if (!visible(el) || el.closest("canvas, .stage3d")) continue;
    const r = el.getBoundingClientRect();
    // inside a scroll box the overflow is reachable by scrolling that box; what matters is the box itself
    const c = clipBox(el);
    if (r.right > W + 1 && !(c && c.right <= W + 1)) out.push(`offright ${name(el)} right edge ${Math.round(r.right)}px`);
    const cs = getComputedStyle(el);
    const hasText = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (hasText && cs.overflowX !== "visible" && el.scrollWidth > el.clientWidth + 1) out.push(`clipped ${name(el)} "${el.textContent.trim().slice(0, 40)}"`);
  }
  // text boxes: one rect per line of text, so wrapped inline text is measured where it really is
  const boxes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!n.textContent.trim() || !n.parentElement || !visible(n.parentElement) || n.parentElement.closest("canvas, .stage3d, script, style")) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    const c = clipBox(n.parentElement);
    for (const raw of range.getClientRects()) { const r = cut(raw, c); if (r) boxes.push({ el: n.parentElement, r, t: n.textContent.trim().slice(0, 30) }); }
  }
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i], b = boxes[j];
      if (a.el === b.el) continue;
      const x = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
      const y = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (x > 2 && y > Math.min(a.r.height, b.r.height) * 0.4) out.push(`overlap "${a.t}" (${name(a.el)}) with "${b.t}" (${name(b.el)})`);
    }
  }
  const related = (a, b) => a === b || a.contains(b) || b.contains(a);
  for (const { el, r, t } of boxes) {
    if (r.bottom > window.innerHeight || r.top < 0) continue;
    for (const fx of [0.1, 0.5, 0.9]) {
      const hit = document.elementFromPoint(r.left + r.width * fx, r.top + r.height * 0.3);
      if (hit && !related(hit, el) && !hit.closest("label") && getComputedStyle(hit).pointerEvents !== "none") { out.push(`covered "${t}" (${name(el)}) under ${name(hit)}`); break; }
    }
  }
  const framed = [...document.body.querySelectorAll("*")].filter((el) => {
    if (!visible(el)) return false;
    const cs = getComputedStyle(el);
    if (el.matches(".tag, .stage") || (cs.display.startsWith("inline") && el.getBoundingClientRect().height < 32)) return false;   // tag pills sit in text by design
    return parseFloat(cs.borderBottomWidth) > 0 || parseFloat(cs.borderTopWidth) > 0 || cs.boxShadow !== "none";
  }).map((el) => {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    // a hard shadow's offset extends the painted area downward (first shadow only; enough for the flat 3px 3px style)
    const m = cs.boxShadow !== "none" ? (cs.boxShadow.match(/(-?[\d.]+)px\s+(-?[\d.]+)px(?:\s+([\d.]+)px)?/) || []) : [];
    // only a hard shadow (no blur) paints a solid edge over a neighbour; a soft glow does not hide text
    const dy = m.length && !(parseFloat(m[3]) > 0) ? Math.max(0, parseFloat(m[2])) : 0;
    return { el, top: r.top, bottom: r.bottom + dy, left: r.left, right: r.right, dy };
  });
  for (const { el, r, t } of boxes) {
    for (const f of framed) {
      if (related(f.el, el) || Math.min(r.right, f.right) - Math.max(r.left, f.left) < 4) continue;
      const below = r.top - f.bottom, above = f.top - r.bottom;
      if ((below > -f.dy - 2 && below < 4) || (above > -2 && above < 4)) { out.push(`cramped "${t}" (${name(el)}) against ${name(f.el)}`); break; }
    }
  }
  return { width: W, problems: [...new Set(out)].slice(0, 30) };
})();
