// Theme and reading-font menu. The choice is kept in this browser only (localStorage "studio-prefs"); the inline boot
// script in <head> applies it before the first paint. With nothing saved the page keeps the default written on <html>
// (Neon Usagi); Studio pink is saved as "studio". Glyph and Korean themes draw the Glyph Grid Studio glyph field
// behind the page; its script loads the first time one of those themes is shown. No network calls beyond this site.
(() => {
  const root = document.documentElement;
  const btn = document.getElementById('theme-btn'), menu = document.getElementById('theme-menu');
  if (!btn || !menu) return;
  const KEY = 'studio-prefs';
  const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch { return {}; } };
  const save = p => { try { localStorage.setItem(KEY, JSON.stringify(p)); } catch { /* private mode: the choice lasts for this page */ } };
  const FIELD = /^(cream|basalt|kr-)/;
  let fieldLoaded = false;
  const field = () => {
    if (!FIELD.test(root.dataset.theme || '')) return;
    if (!document.getElementById('glyphField')) {
      const c = document.createElement('canvas'); c.id = 'glyphField'; c.setAttribute('aria-hidden', 'true');
      document.body.prepend(c);
    }
    if (fieldLoaded) return;
    fieldLoaded = true;
    const s = document.createElement('script'); s.src = btn.dataset.field; s.defer = true; document.body.append(s);
  };
  const fonts = () => {   // the optional font faces, once: on the first non-default choice or when the menu opens
    if (document.getElementById('theme-fonts') || [...document.styleSheets].some(x => (x.href || '').includes('theme-fonts.css'))) return;
    const l = document.createElement('link'); l.id = 'theme-fonts'; l.rel = 'stylesheet'; l.href = btn.dataset.fonts; document.head.append(l);
  };
  const mark = () => {
    menu.querySelectorAll('[data-theme]').forEach(b => b.setAttribute('aria-checked', String((root.dataset.theme || '') === b.dataset.theme)));
    menu.querySelectorAll('[data-font]').forEach(b => b.setAttribute('aria-checked', String((root.dataset.font || '') === b.dataset.font)));
    const cur = menu.querySelector('[data-theme][aria-checked="true"]');
    btn.setAttribute('aria-label', `Theme and font: ${cur ? cur.dataset.name : 'Neon Usagi'}`);
  };
  const set = (k, v) => {
    if (v) root.dataset[k] = v; else delete root.dataset[k];
    const p = read(); if (v) p[k] = v; else delete p[k]; save(p);
    mark(); field(); if (k === 'font' ? v : /^(cream|basalt)$/.test(v)) fonts();   // Lexend and the studio faces are already on the page
  };
  const open = yes => {
    menu.hidden = !yes; btn.setAttribute('aria-expanded', String(yes));
    if (yes) fonts();   // the font list previews each face
    if (yes) (menu.querySelector('[aria-checked="true"]') || menu.querySelector('button')).focus();
  };
  btn.addEventListener('click', () => open(menu.hidden));
  menu.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if ('theme' in b.dataset) set('theme', b.dataset.theme); else set('font', b.dataset.font);
  });
  menu.addEventListener('keydown', e => {
    const items = [...menu.querySelectorAll('button')], i = items.indexOf(document.activeElement);
    if (e.key === 'Escape') { open(false); btn.focus(); }
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); items[(i + (e.key === 'ArrowDown' ? 1 : items.length - 1)) % items.length].focus(); }
  });
  document.addEventListener('click', e => { if (!menu.hidden && !menu.contains(e.target) && !btn.contains(e.target)) open(false); });
  mark(); field();
})();
