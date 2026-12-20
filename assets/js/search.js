/* Site search, shared by every page (homepage, product.html and the generated pages).
   Every `form.search` box opens one dialog: recent searches, popular searches and product lines while empty; while typing,
   "Did you mean" (accent-corrected words, completions, product lines, pages) and suggested products. Enter opens the full
   results on the products page (/san-pham?q=…), where site.js filters the list with HASearch.query().
   Index: assets/search/<lang>.json (tools/build.py), fetched once per language. Matching ignores case and accents, accepts
   Vietnamese / English / page-language names, units with or without a space (18L = 18 l = 18 lít), word prefixes, one or two
   typos, words typed without spaces and a few synonyms (thùng = xô = bucket = pail…). */
(function () {
  'use strict';
  var D = document, R = D.documentElement, W = window;
  if (W.HASearch) return;
  var me = D.currentScript, src = (me && me.src) || '';
  var VER = (/[?&]v=(\w+)/.exec(src) || [])[1] || '';
  var BASE = src ? src.replace(/assets\/js\/search\.js.*$/, '') : '/';
  var KEY = 'ha-search-recent', cache = {};
  var PH = { vi: 'Bạn cần tìm gì?', en: 'What are you looking for?', de: 'Wonach suchen Sie?', pt: 'O que você procura?', es: '¿Qué estás buscando?',
    fr: 'Que recherchez-vous ?', it: 'Cosa stai cercando?', ru: 'Что вы ищете?', ko: '무엇을 찾고 계신가요?', ja: '何をお探しですか？', ar: 'عمّ تبحث؟',
    th: 'คุณกำลังมองหาอะไร?', tr: 'Ne arıyorsunuz?', nl: 'Waar bent u naar op zoek?', id: 'Apa yang Anda cari?', he: 'מה אתם מחפשים?', hi: 'आप क्या खोज रहे हैं?' };

  function lang() { var l = (R.getAttribute('lang') || 'vi').slice(0, 2); return PH[l] ? l : 'en'; }
  function load(l) {
    l = l || lang();
    if (!cache[l]) {
      cache[l] = fetch(BASE + 'assets/search/' + l + '.json' + (VER ? '?v=' + VER : '')).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).then(function (ix) { prepIndex(ix); return ix; });
      cache[l].catch(function () { delete cache[l]; });
    }
    return cache[l];
  }

  /* ---------------- matching ---------------- */
  var NONWORD = /[^\p{L}\p{N}\p{M}]+/gu;
  var UNIT = /(\d) (l|lit|lits|litre|litres|liter|liters|ml|kg|g|mm|cm|m|ft|in|inch|oz|gal|t|ton|tons|tan)(?= |$)/g;
  var ASIAN = /[\u0E00-\u0E7F\u1100-\u11FF\u3040-\u30FF\u3400-\u9FFF\uAC00-\uD7AF]/;
  function fold(s) { return String(s || '').toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function squash(s) {
    var t = fold(s).replace(NONWORD, ' ').replace(/\s+/g, ' ').trim();
    t = t.replace(UNIT, '$1$2').replace(/(\d)(lit|lits|litre|litres|liter|liters)(?= |$)/g, '$1l');
    return ' ' + t + ' ';
  }
  function lowerKeep(s) { return String(s || '').toLowerCase().normalize('NFC').replace(NONWORD, ' ').replace(/\s+/g, ' ').trim(); }
  function tokens(q) {
    var seen = {};
    return squash(q).trim().split(' ').filter(function (t) { return t && !seen[t] && (seen[t] = 1); });
  }
  var SYN = [['xo', 'bucket', 'pail', 'drum'], ['khay', 'tray', 'bin', 'crate', 'ro', 'sot', 'basket'],
    ['hat', 'resin', 'pellet', 'pellets', 'granule'], ['ong', 'hose', 'voi'], ['nap', 'lid', 'cap', 'cover'], ['son', 'paint'],
    ['dau', 'oil', 'nhot'], ['mo', 'grease'], ['nhua', 'plastic'], ['khuon', 'mold', 'mould'], ['gach', 'brick'],
    ['vuon', 'garden'], ['oto', 'car', 'auto', 'automotive'], ['trang', 'white'], ['den', 'black'], ['do', 'red'],
    ['vang', 'yellow'], ['xam', 'gray', 'grey'], ['xanh', 'blue', 'green']];
  var SYNMAP = {};
  SYN.forEach(function (g) { g.forEach(function (w) { SYNMAP[w] = (SYNMAP[w] || []).concat(g.filter(function (x) { return x !== w; })); }); });
  SYNMAP.thung = ['bucket', 'xo', 'crate', 'bin'];   // "thùng" is both a bucket and a crate; the reverse stays narrow

  function lev(a, b, max) {             // Damerau (optimal string alignment) distance, stops early above max
    if (Math.abs(a.length - b.length) > max) return max + 1;
    var prev2 = null, prev = [], cur, i, j;
    for (j = 0; j <= b.length; j++) prev[j] = j;
    for (i = 1; i <= a.length; i++) {
      cur = [i]; var low = i;
      for (j = 1; j <= b.length; j++) {
        var c = a[i - 1] === b[j - 1] ? 0 : 1;
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + c);
        if (prev2 && i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) cur[j] = Math.min(cur[j], prev2[j - 2] + 1);
        if (cur[j] < low) low = cur[j];
      }
      if (low > max) return max + 1;
      prev2 = prev; prev = cur;
    }
    return prev[b.length];
  }
  function quality(f, t, asian, done) {   // done: a word the user has finished typing (not the last one)
    if (f.indexOf(' ' + t + ' ') > -1) return 1;
    if (f.indexOf(' ' + t) > -1) return done ? (t.length >= 4 ? 0.6 : 0) : 0.85;
    if (asian && f.indexOf(t) > -1) return 0.8;
    if (t.length >= 4 && f.indexOf(t) > -1) return 0.5;
    return 0;
  }
  function loose(f, t) {                 // typo or words run together; only when nothing else matched
    if (t.length >= 5 && f.replace(/ /g, '').indexOf(t) > -1) return 0.5;
    if (t.length < 4 || /\d/.test(t)) return 0;
    var k = t.length >= 8 ? 2 : 1, ws = f.trim().split(' '), srt = t.split('').sort().join('');
    for (var i = 0; i < ws.length; i++) {
      var w = ws[i];
      if (t.length === 4) {                // short words: only two swapped letters (khya → khay)
        if (w.length === 4 && w !== t && w.split('').sort().join('') === srt && lev(t, w, 1) <= 1) return 0.4;
      } else if (w.length >= t.length - k && (lev(t, w.slice(0, t.length), k) <= k || lev(t, w, k) <= k)) return 0.4;
    }
    return 0;
  }
  var WEIGHT = { n: 10, m: 8, c: 5, k: 3 };
  function tokScore(f, t, asian, done) {
    var alts = [t].concat(SYNMAP[t] || []), best = 0, a, key, v;
    for (a = 0; a < alts.length; a++) {
      for (key in WEIGHT) {
        if (!f[key]) continue;
        v = quality(f[key], alts[a], asian, done) * WEIGHT[key] * (a ? 0.75 : 1);
        if (v > best) best = v;
      }
    }
    if (!best) for (key in WEIGHT) { if (f[key]) { v = loose(f[key], t) * WEIGHT[key]; if (v > best) best = v; } }
    return best;
  }
  function prepIndex(ix) {
    function prep(e) {
      e._ = { n: squash(e.n), m: e.m ? squash(e.m) : '', c: e.c && typeof e.c === 'string' ? squash(e.c) : '', k: squash(e.k),
        a: ' ' + lowerKeep(e.n + ' ' + (typeof e.c === 'string' ? e.c : '') + ' ' + e.k) + ' ' };
    }
    ix.items.forEach(prep); ix.groups.forEach(prep); ix.pages.forEach(prep);
  }
  function rank(list, toks, phrase, asian, need, accented, final) {
    var out = [];
    for (var i = 0; i < list.length; i++) {
      var e = list[i], f = e._, s = 0, hit = 0;
      for (var j = 0; j < toks.length; j++) {
        var v = tokScore(f, toks[j], asian, final || j < toks.length - 1);
        // close matches (not every word found): only words of 3+ letters that hit a name or a category count
        if (v && (need === toks.length || (v >= 5 && (toks[j].length >= 3 || /\d/.test(toks[j]))))) hit++;
        s += v;
      }
      if (hit < need) continue;
      if (f.n.indexOf(phrase) === 0) s += 8; else if (f.n.indexOf(phrase) > -1) s += 5;
      if (f.m && f.m === phrase + ' ') s += 10;
      for (var a = 0; accented && a < accented.length; a++) if (f.a.indexOf(' ' + accented[a]) < 0) s *= 0.55;   // "sàn" typed: "sản" ranks lower
      out.push({ e: e, s: s });
    }
    out.sort(function (a, b) { return b.s - a.s || a.e.n.length - b.e.n.length; });
    var top = out.length ? out[0].s : 0;
    return out.filter(function (x) { return x.s >= top * 0.18; });
  }
  function search(ix, q, final) {
    var toks = tokens(q), phrase = squash(q).trimEnd(), asian = ASIAN.test(q);
    if (!toks.length) return { items: [], groups: [], pages: [], toks: toks, near: false };
    var accented = lowerKeep(q).split(' ').filter(function (w) { return w && /[\u00c0-\u024f\u1e00-\u1eff]/.test(w) && fold(w) !== w; });
    var items = rank(ix.items, toks, phrase, asian, toks.length, accented, final), near = false;
    if (!items.length && final) items = rank(ix.items, toks, phrase, asian, toks.length, accented);   // last word may still be part of one
    if (!items.length && toks.length > 1) { items = rank(ix.items, toks, phrase, asian, Math.ceil(toks.length / 2), accented); near = items.length > 0; }
    var some = toks.length > 2 ? toks.length - 1 : toks.length;   // lines and pages: all words but one (a size or a model rarely names a line)
    return { items: items, groups: rank(ix.groups, toks, phrase, asian, some), pages: rank(ix.pages, toks, phrase, asian, some),
      toks: toks, near: near };
  }

  /* ---------------- helpers ---------------- */
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function mark(text, toks) {            // bold the parts of `text` the tokens matched (accent-insensitive)
    var f = '', map = [], i = 0;
    Array.from(String(text)).forEach(function (ch) {
      var c = fold(ch);
      for (var k = 0; k < c.length; k++) { f += c[k]; map.push(i); }
      i += ch.length;
    });
    var marks = [];
    toks.forEach(function (t) {
      var raw = t.replace(/(\d)l$/, '$1'), from = 0, at;
      while (raw && (at = f.indexOf(raw, from)) > -1) {
        if (at === 0 || /[^\p{L}\p{N}]/u.test(f[at - 1]) || raw.length >= 3 || ASIAN.test(raw)) {
          marks.push([map[at], at + raw.length < map.length ? map[at + raw.length] : text.length]);
        }
        from = at + raw.length;
      }
    });
    if (!marks.length) return esc(text);
    marks.sort(function (a, b) { return a[0] - b[0]; });
    var out = '', pos = 0;
    marks.forEach(function (m) {
      if (m[1] <= pos) return;
      var a = Math.max(m[0], pos);
      out += esc(text.slice(pos, a)) + '<mark>' + esc(text.slice(a, m[1])) + '</mark>';
      pos = m[1];
    });
    return out + esc(text.slice(pos));
  }
  function recent() { try { return JSON.parse(localStorage.getItem(KEY) || '[]').filter(function (x) { return typeof x === 'string'; }); } catch (e) { return []; } }
  function saveRecent(list) { try { localStorage.setItem(KEY, JSON.stringify(list.slice(0, 8))); } catch (e) { /* private mode */ } }
  function remember(q) {
    q = q.trim().replace(/\s+/g, ' ');
    if (!q || q.length > 80) return;
    var f = squash(q);
    saveRecent([q].concat(recent().filter(function (x) { return squash(x) !== f; })));
  }
  function svg(d) { return '<svg viewBox="0 0 24 24" aria-hidden="true">' + d + '</svg>'; }
  var IC = {
    search: svg('<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>'),
    clock: svg('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>'),
    x: svg('<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>'),
    back: svg('<path d="M15 5.5 8.5 12l6.5 6.5"/>'),
    trend: svg('<path d="m3.5 16.5 6-6 4 4 7-7"/><path d="M15 7.5h5.5V13"/>'),
    grid: svg('<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>'),
    page: svg('<path d="M7 3.5h7l4.5 4.5v12.5H7z"/><path d="M14 3.5V8h4.5M9.5 12.5h6M9.5 16h6"/>'),
    arrow: svg('<path d="M5 12h14M13 6l6 6-6 6"/>'),
    chat: svg('<path d="M4.5 18.5V6.5a2 2 0 0 1 2-2h11a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-9z"/>')
  };

  /* ---------------- dialog ---------------- */
  var box, panel, input, body, clearBtn, opener, ix = null, state = '', timer = 0, active = -1, last = null;

  function T(k, v) {
    var s = (ix && ix.t[k]) || '';
    if (v) Object.keys(v).forEach(function (n) { s = s.split('{' + n + '}').join(v[n]); });
    return s;
  }
  function resultsUrl(q) { return ((ix && ix.hub) || '/san-pham') + '?q=' + encodeURIComponent(q.trim()) + '#list'; }

  function build() {
    box = D.createElement('div');
    box.className = 'hs';
    box.hidden = true;
    box.innerHTML =
      '<div class="hs-bg" data-hs-close></div>' +
      '<div class="hs-panel" role="dialog" aria-modal="true">' +
      '  <div class="hs-bar">' +
      '    <button class="hs-back" type="button" data-hs-close>' + IC.back + '</button>' +
      '    <div class="hs-field">' + IC.search +
      '      <input class="hs-in" type="search" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"' +
      '        role="combobox" aria-expanded="true" aria-controls="hs-body" aria-autocomplete="list">' +
      '      <button class="hs-clear" type="button" hidden>' + IC.x + '</button>' +
      '    </div>' +
      '    <button class="hs-x" type="button" data-hs-close>' + IC.x + '</button>' +
      '  </div>' +
      '  <div class="hs-body" id="hs-body" role="listbox"></div>' +
      '</div>';
    D.body.appendChild(box);
    panel = box.querySelector('.hs-panel');
    input = box.querySelector('.hs-in');
    body = box.querySelector('.hs-body');
    clearBtn = box.querySelector('.hs-clear');

    input.addEventListener('input', function () {
      clearBtn.hidden = !input.value;
      clearTimeout(timer);
      timer = setTimeout(paint, 60);
    });
    input.addEventListener('keydown', onKey);
    clearBtn.addEventListener('click', function () { input.value = ''; clearBtn.hidden = true; paint(); input.focus(); });
    box.addEventListener('click', onClick);
    D.addEventListener('keydown', function (ev) {
      if (box.hidden) return;
      if (ev.key === 'Escape') { ev.preventDefault(); close(); }
      else if (ev.key === 'Tab') trap(ev);
    });
    body.addEventListener('mousemove', function (ev) {
      var o = ev.target.closest('.hs-opt');
      if (o) { var all = opts(), i = all.indexOf(o); if (i !== active) highlight(i, true); }
    });
  }
  function labels() {
    var t = ix ? ix.t : null, ph = PH[lang()];
    input.placeholder = ph;
    input.setAttribute('aria-label', t ? t.search : ph);
    panel.setAttribute('aria-label', t ? t.search : ph);
    box.querySelector('.hs-back').setAttribute('aria-label', t ? t.close : 'Close');
    box.querySelector('.hs-x').setAttribute('aria-label', t ? t.close : 'Close');
    clearBtn.setAttribute('aria-label', t ? t.clearq : 'Clear');
  }

  function open(from, seed) {
    if (!box) build();
    opener = from || D.activeElement;
    var wasOpen = !box.hidden;
    box.hidden = false;
    R.classList.add('hs-open');
    if (seed != null) { input.value = seed; clearBtn.hidden = !seed; }
    labels();
    input.focus({ preventScroll: true });        // same gesture as the tap: the phone keyboard stays up
    if (!wasOpen) {
      var shown = function () {
        if (box.hidden || box.classList.contains('is-in')) return;
        box.classList.add('is-in');
        if (!panel.contains(D.activeElement)) input.focus({ preventScroll: true });
      };
      requestAnimationFrame(shown);
      setTimeout(shown, 60);              // frames can be paused (background tab)
      if (!ix || ix.lang !== lang()) body.innerHTML = '<div class="hs-load" aria-hidden="true"><i></i><i></i><i></i></div>';
      paint();
    }
  }
  function close() {
    if (!box || box.hidden) return;
    box.classList.remove('is-in');
    R.classList.remove('hs-open');
    box.hidden = true;
    if (opener && opener.focus && opener !== input) {
      if (opener.matches && opener.matches('.search input')) opener.blur(); else opener.focus({ preventScroll: true });
    }
  }
  function trap(ev) {
    var f = [].slice.call(panel.querySelectorAll('button:not([hidden]), a[href], input')).filter(function (el) { return el.offsetParent !== null; });
    if (!f.length) return;
    var a = f[0], z = f[f.length - 1];
    if (ev.shiftKey && D.activeElement === a) { ev.preventDefault(); z.focus(); }
    else if (!ev.shiftKey && D.activeElement === z) { ev.preventDefault(); a.focus(); }
  }

  function paint() {
    var l = lang();
    load(l).then(function (data) {
      if (box.hidden && state) return;
      var first = !ix || ix.lang !== data.lang;
      ix = data;
      if (first) labels();
      var q = input.value.trim();
      state = q;
      body.innerHTML = q ? results(q) : home();
      body.scrollTop = 0;
      active = -1;
      input.removeAttribute('aria-activedescendant');
      opts().forEach(function (o, i) { o.id = 'hs-o' + i; o.setAttribute('role', 'option'); o.setAttribute('aria-selected', 'false'); });
    }, function () {
      body.innerHTML = '<p class="hs-msg">' + esc(PH[l]) + '</p>';
    });
  }
  function section(title, extra, inner, cls) {
    return '<section class="hs-sec' + (cls ? ' ' + cls : '') + '"><div class="hs-h"><h2>' + title + '</h2>' + (extra || '') + '</div>' + inner + '</section>';
  }
  function thumb(src) {
    return '<span class="hs-ph">' + (src ? '<img src="' + esc(src) + '" alt="" loading="lazy" decoding="async" width="64" height="64">' : IC.grid) + '</span>';
  }
  function lineTiles() {
    return '<ul class="hs-lines">' + ix.groups.filter(function (g) { return g.top; }).map(function (g) {
      return '<li><a class="hs-opt hs-line" href="' + esc(g.u) + '">' + thumb(g.i) +
        '<span class="hs-line-t"><b>' + esc(g.n) + '</b><small>' + esc(T('items', { n: g.c })) + '</small></span></a></li>';
    }).join('') + '</ul>';
  }
  function chips(list) {
    return '<div class="hs-chips">' + list.map(function (p) {
      return '<button type="button" class="hs-opt hs-chip" data-q="' + esc(p) + '">' + IC.trend + '<span>' + esc(p) + '</span></button>';
    }).join('') + '</div>';
  }
  function home() {
    var rec = recent(), h = '';
    if (rec.length) {
      h += section(esc(T('recent')), '<button type="button" class="hs-link" data-act="clear">' + esc(T('clear_all')) + '</button>',
        '<ul class="hs-recent">' + rec.map(function (r) {
          return '<li><button type="button" class="hs-opt hs-rec" data-q="' + esc(r) + '">' + IC.clock + '<span>' + esc(r) + '</span></button>' +
            '<button type="button" class="hs-rm" data-rm="' + esc(r) + '" aria-label="' + esc(T('remove') + ': ' + r) + '">' + IC.x + '</button></li>';
        }).join('') + '</ul>');
    }
    h += section(esc(T('popular')), '', chips(ix.pop));
    h += section(esc(T('lines')), '', lineTiles());
    return h;
  }
  function suggestions(q, r) {
    var out = [], seen = {}, toks = r.toks, fq = squash(q);
    seen[fq] = 1;
    if (!ASIAN.test(q) && toks.length) {
      var score = {}, fix = null, dict = {};
      r.items.slice(0, 30).concat(r.groups.slice(0, 5)).forEach(function (h) {
        h.e.n.split(/\s+/).forEach(function (w) {
          w = w.replace(/^[(“"']+|[,;:()”"'.]+$/g, '');
          var k = squash(w).trim();
          if (k && k.indexOf(' ') < 0 && !dict[k]) dict[k] = w.toLocaleLowerCase();
        });
      });
      var typed = q.trim().split(/\s+/), fixed = typed.map(function (w) { return dict[squash(w).trim()] || w; }).join(' ');
      if (fixed !== q.trim() && fold(fixed) === fold(q.trim())) fix = fixed;    // typed without accents → "điện thoại" 
      r.items.slice(0, 30).forEach(function (h, rankNo) {
        var words = h.e.n.split(/\s+/), fw = words.map(function (w) { return squash(w).trim(); });
        for (var i = 0; i < fw.length; i++) {
          var ok = true;
          for (var j = 0; j < toks.length && ok; j++) {
            var w = fw[i + j];
            ok = !!w && (j < toks.length - 1 ? (w === toks[j] || w.indexOf(toks[j]) === 0) : w.indexOf(toks[j]) === 0);
          }
          if (!ok) continue;
          var tidy = function (n) { return words.slice(i, i + n).join(' ').replace(/[,;:()]+$/, '').toLocaleLowerCase(); };
          if (i + toks.length < words.length) {
            var p = tidy(toks.length + 1);
            score[p] = (score[p] || 0) + 30 - rankNo;
          }
        }
      });
      if (fix) { out.push({ k: 'q', n: fix }); seen[squash(fix)] = 1; }
      Object.keys(score).sort(function (a, b) { return score[b] - score[a]; }).forEach(function (p) {
        if (out.length < 3 && !seen[squash(p)]) { seen[squash(p)] = 1; out.push({ k: 'q', n: p }); }
      });
    }
    r.groups.slice(0, 3).forEach(function (g) { out.push({ k: 'g', n: g.e.n, u: g.e.u, c: g.e.c }); });
    r.pages.slice(0, 2).forEach(function (p) { out.push({ k: 'p', n: p.e.n, u: p.e.u }); });
    return out.slice(0, 7);
  }
  function results(q) {
    var r = search(ix, q), sug = suggestions(q, r), h = '', total = /\s$/.test(input.value) ? r.items.length : search(ix, q, true).items.length;
    if (sug.length) {
      h += section(esc(T('sugg')), '', '<ul class="hs-sugg">' + sug.map(function (s) {
        if (s.k === 'q') return '<li><button type="button" class="hs-opt hs-s" data-q="' + esc(s.n) + '">' + IC.search + '<span>' + mark(s.n, r.toks) + '</span></button></li>';
        return '<li><a class="hs-opt hs-s hs-s--' + s.k + '" href="' + esc(s.u) + '">' + (s.k === 'g' ? IC.grid : IC.page) +
          '<span>' + mark(s.n, r.toks) + '</span>' + (s.c ? '<small>' + esc(T('items', { n: s.c })) + '</small>' : '') + '</a></li>';
      }).join('') + '</ul>');
    }
    if (r.items.length) {
      h += section(esc(T('prods')) + (r.near ? ' <small class="hs-near">' + esc(T('near')) + '</small>' : ''), '',
        '<ul class="hs-prods">' + r.items.slice(0, 6).map(function (x) {
          var e = x.e, meta = [e.c, e.m && e.n.indexOf(e.m) < 0 ? e.m : ''].filter(Boolean).join(' · ');
          return '<li><a class="hs-opt hs-prod" href="' + esc(e.u) + '" data-save>' + thumb(e.i) +
            '<span class="hs-pt"><b>' + mark(e.n, r.toks) + '</b>' + (meta ? '<span class="hs-pm">' + esc(meta) + '</span>' : '') +
            '<span class="hs-pp">' + esc(T('price')) + '</span></span></a></li>';
        }).join('') + '</ul>' +
        '<a class="hs-opt hs-all" href="' + esc(resultsUrl(q)) + '" data-save><span>' + esc(T('all', { n: total })) + '</span>' + IC.arrow + '</a>');
    } else {
      h += '<div class="hs-none"><span class="hs-none-ic">' + IC.search + '</span><p class="hs-none-t">' + esc(T('none', { q: q })) + '</p>' +
        '<p class="hs-none-d">' + esc(T('tip')) + '</p><a class="hs-opt hs-ask" href="' + esc(ix.contact) + '">' + IC.chat + '<span>' + esc(T('ask')) + '</span></a></div>' +
        section(esc(T('popular')), '', chips(ix.pop));
    }
    return h;
  }

  function opts() { return [].slice.call(body.querySelectorAll('.hs-opt')); }
  function highlight(i, mouse) {
    var all = opts();
    all.forEach(function (o, k) { o.classList.toggle('is-active', k === i); o.setAttribute('aria-selected', String(k === i)); });
    active = i;
    if (i >= 0 && all[i]) {
      input.setAttribute('aria-activedescendant', all[i].id);
      if (!mouse) all[i].scrollIntoView({ block: 'nearest' });
    } else input.removeAttribute('aria-activedescendant');
  }
  function onKey(ev) {
    var all = opts();
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      if (!all.length) return;
      ev.preventDefault();
      var n = all.length, i = ev.key === 'ArrowDown' ? (active + 1) % n : (active <= 0 ? n - 1 : active - 1);
      highlight(i);
    } else if (ev.key === 'Enter') {
      ev.preventDefault();
      if (active >= 0 && all[active]) { all[active].click(); return; }
      var q = input.value.trim();
      if (q) go(resultsUrl(q), q);
    }
  }
  function go(url, q) {
    if (q) remember(q);
    var a = D.createElement('a');
    a.href = url;
    var here = location.pathname.replace(/\/index\.html$/, '/').replace(/\/$/, '') || '/';
    var there = a.pathname.replace(/\/index\.html$/, '/').replace(/\/$/, '') || '/';
    if (here === there && a.search === location.search && a.hash) {          // a section of this page
      close();
      var el = D.getElementById(a.hash.slice(1));
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return;
    }
    if (here === there && /[?&]q=/.test(a.search) && W.HAListQuery) {        // already on the results page: filter in place
      close();
      W.HAListQuery(new URLSearchParams(a.search).get('q') || '');
      return;
    }
    if (here === '/' && there === '/' && a.hash) { close(); var t = D.getElementById(a.hash.slice(1)); if (t) { t.scrollIntoView({ behavior: 'smooth' }); return; } }
    location.href = a.href;
  }
  function onClick(ev) {
    if (ev.target.closest('[data-hs-close]')) { close(); return; }
    var rm = ev.target.closest('[data-rm]');
    if (rm) {
      var v = rm.getAttribute('data-rm');
      saveRecent(recent().filter(function (x) { return x !== v; }));
      paint(); input.focus({ preventScroll: true });
      return;
    }
    if (ev.target.closest('[data-act="clear"]')) { saveRecent([]); paint(); input.focus({ preventScroll: true }); return; }
    var qb = ev.target.closest('[data-q]');
    if (qb) { input.value = qb.getAttribute('data-q'); clearBtn.hidden = false; paint(); input.focus({ preventScroll: true }); return; }
    var a = ev.target.closest('a[href]');
    if (a && !ev.metaKey && !ev.ctrlKey && !ev.shiftKey && ev.button === 0) {
      ev.preventDefault();
      go(a.getAttribute('href'), a.hasAttribute('data-save') ? input.value : '');
    } else if (a && a.hasAttribute('data-save')) remember(input.value);
  }

  /* ---------------- the search boxes in the header / nav bar ---------------- */
  function placeholders() {
    [].forEach.call(D.querySelectorAll('form.search input'), function (el) {
      el.setAttribute('data-no-i18n', '');
      el.placeholder = PH[lang()];
    });
  }
  function bind(form) {
    if (form.__hs) return;
    form.__hs = 1;
    var inp = form.querySelector('input');
    if (!inp) return;
    inp.setAttribute('aria-haspopup', 'dialog');
    inp.readOnly = false;
    form.addEventListener('submit', function (ev) { ev.preventDefault(); open(inp, inp.value); });
    inp.addEventListener('focus', function () { var v = inp.value; inp.value = ''; open(inp, v || null); });
    inp.addEventListener('click', function () { if (!box || box.hidden) open(inp); });
    ['pointerenter', 'touchstart'].forEach(function (t) { inp.addEventListener(t, function () { load().catch(function () {}); }, { passive: true }); });
  }
  function init() {
    [].forEach.call(D.querySelectorAll('form.search'), bind);
    placeholders();
    if (D.readyState === 'complete') mover(); else D.addEventListener('DOMContentLoaded', mover);
    D.addEventListener('keydown', onShortcut);
    D.addEventListener('ha:langchange', function () {
      placeholders();
      if (box && !box.hidden) paint();
    });
    var idle = W.requestIdleCallback || function (f) { return setTimeout(f, 1500); };
    setTimeout(function () { idle(function () { load().catch(function () {}); }); }, 2500);
  }
  // phones: the bar's search box moves into the header under the contact buttons (main.js already does it on the homepage)
  function mover() {
    var form = D.querySelector('.navbar form.search'), header = D.querySelector('.header-inner');
    if (form && header && !D.querySelector('.msearch') && W.matchMedia) {
      var home = form.parentNode, slot = D.createElement('div'), small = W.matchMedia('(max-width: 1000px)');
      slot.className = 'msearch';
      header.appendChild(slot);
      var place = function () { var t = small.matches ? slot : home; if (form.parentNode !== t) t.appendChild(form); };
      if (small.addEventListener) small.addEventListener('change', place); else small.addListener(place);
      place();
    }
  }
  function onShortcut(ev) {
    var tag = (ev.target.tagName || '').toLowerCase(), typing = tag === 'input' || tag === 'textarea' || tag === 'select' || ev.target.isContentEditable;
    if ((ev.key === 'k' || ev.key === 'K') && (ev.metaKey || ev.ctrlKey)) { ev.preventDefault(); open(D.activeElement); }
    else if (ev.key === '/' && !typing && !ev.metaKey && !ev.ctrlKey && !ev.altKey) { ev.preventDefault(); open(D.activeElement); }
  }

  W.HASearch = {
    load: load,
    open: function (q) { open(null, q || null); },
    /* ranked product URLs for a query (the products page filters its cards with this) */
    query: function (q) {
      return load().then(function (data) {
        var r = search(data, q, true);
        return { urls: r.items.map(function (x) { return x.e.u; }), near: r.near, t: data.t };
      });
    },
    remember: remember
  };
  if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', init); else init();
})();
