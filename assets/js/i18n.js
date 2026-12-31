/* Hoa An minisite – page language switcher.
 * English text in the HTML is the source. Each run of consecutive text / <br> nodes is one key
 * (whitespace collapsed, <br> = "\n"); dictionaries in assets/i18n/xx.js map English key -> translation.
 * Missing keys keep the English text. Elements marked [data-no-i18n] are never touched. */
(function () {
  'use strict';
  var D = document, root = D.documentElement;
  var STORE = 'ha-lang';
  var RTL = { ar: 1, he: 1 };
  var FONTS = {
    ar: 'Noto+Sans+Arabic:wght@300;400;500;700',
    he: 'Noto+Sans+Hebrew:wght@300;400;500;700',
    th: 'Noto+Sans+Thai:wght@300;400;500;700',
    hi: 'Noto+Sans+Devanagari:wght@300;400;500;700',
    ko: 'Noto+Sans+KR:wght@300;400;500;700',
    ja: 'Noto+Sans+JP:wght@300;400;500;700'
  };
  var SKIP = { SCRIPT: 1, STYLE: 1, SVG: 1, NOSCRIPT: 1, TEMPLATE: 1, svg: 1 };
  var HAS_LETTER = /\p{L}/u;
  // attributes that carry words: image descriptions (also lightbox captions), tooltips, screen-reader labels, lightbox group names
  var ATTRS = ['placeholder', 'alt', 'title', 'aria-label', 'data-lightbox'];

  var src = (D.currentScript && D.currentScript.src) || 'assets/js/i18n.js';
  var DICT_BASE = src.replace(/js\/i18n\.js(\?.*)?$/, 'i18n/');
  // carry the page's cache-busting version (?v=...) over to the dictionaries
  var DICT_Q = (/[?&]v=([^&#]+)/.exec(src) || [])[1]; DICT_Q = DICT_Q ? '?v=' + DICT_Q : '';

  var flags = [].slice.call(D.querySelectorAll('.flag[data-lang]'));
  var select = D.getElementById('lang-select');
  var status = D.getElementById('lang-status');
  var NAMES = {};
  flags.forEach(function (b) { NAMES[b.dataset.lang] = b.textContent.trim(); });
  var LANGS = Object.keys(NAMES);
  if (!LANGS.length && select) [].forEach.call(select.options, function (o) { NAMES[o.value] = o.textContent; LANGS.push(o.value); });

  /* ---------- 1. Collect translatable runs (mirrors scratch extract.py) ---------- */
  function norm(raw) {
    var lines = raw.split('\n').map(function (l) { return l.replace(/\s+/g, ' ').trim(); });
    while (lines.length && !lines[0]) lines.shift();
    while (lines.length && !lines[lines.length - 1]) lines.pop();
    return lines.join('\n');
  }

  var runs = [], attrs = [];
  function walk(el) {
    if (SKIP[el.nodeName] || el.hasAttribute('data-no-i18n')) return;
    var run = [];
    function flush() {
      if (!run.length) return;
      var raw = run.map(function (n) { return n.nodeType === 3 ? n.data.replace(/[\n\r\t]/g, ' ') : '\n'; }).join('');
      var key = norm(raw);
      if (HAS_LETTER.test(key)) {
        runs.push({ key: key, orig: run, cur: run, lead: /^[  ]/.test(raw) ? ' ' : '', trail: /[  ]$/.test(raw) ? ' ' : '' });
      }
      run = [];
    }
    var kids = [].slice.call(el.childNodes);
    for (var i = 0; i < kids.length; i++) {
      var k = kids[i];
      if (k.nodeType === 3) run.push(k);
      else if (k.nodeType === 1 && k.nodeName === 'BR') run.push(k);
      else if (k.nodeType === 1) flush();
    }
    flush();
    ATTRS.forEach(function (name) {
      var v = el.getAttribute(name);
      if (v && HAS_LETTER.test(v) && !/^View larger: /.test(v)) attrs.push({ el: el, name: name, key: v });
    });
    for (var j = 0; j < kids.length; j++) if (kids[j].nodeType === 1) walk(kids[j]);
  }
  walk(D.body);
  var titleKey = D.title;

  /* ---------- 2. Apply a dictionary ---------- */
  function build(text, rec) {
    var out = [], lines = text.split('\n');
    lines.forEach(function (line, i) {
      if (i) out.push(D.createElement('br'));
      var t = line;
      if (i === 0) t = rec.lead + t;
      if (i === lines.length - 1) t += rec.trail;
      else if (t && !/\s$/.test(t)) t += ' '; // invisible before <br>, keeps words apart where a banner hides its <br>
      out.push(D.createTextNode(t));
    });
    return out;
  }
  function swap(rec, nodes) {
    var first = rec.cur[0], parent = first && first.parentNode;
    if (!parent) return;
    nodes.forEach(function (n) { parent.insertBefore(n, first); });
    rec.cur.forEach(function (n) { if (n.parentNode) n.parentNode.removeChild(n); });
    rec.cur = nodes;
  }
  var missing = [];
  function apply(dict) {
    missing = [];
    runs.forEach(function (rec) {
      var tr = dict && dict[rec.key];
      if (dict && tr == null && !missing.includes(rec.key)) missing.push(rec.key);
      if (tr == null) { if (rec.cur !== rec.orig) swap(rec, rec.orig); }
      else swap(rec, build(tr, rec));
    });
    attrs.forEach(function (a) { a.el.setAttribute(a.name, (dict && dict[a.key]) || a.key); });
    D.title = (dict && dict[titleKey]) || titleKey;
  }

  /* ---------- 3. Load dictionaries (script injection works on file:// too) ---------- */
  var cache = {}; // code -> Promise<dict>
  function load(code) {
    if (code === 'en') return Promise.resolve(null);
    var have = window.HA_I18N && window.HA_I18N[code];
    if (have) return Promise.resolve(have);
    if (cache[code]) return cache[code];
    cache[code] = new Promise(function (res, rej) {
      // (the <head> snippet may already be fetching it – a second request is served from cache)
      var s = D.createElement('script');
      function done() { var d = window.HA_I18N && window.HA_I18N[code]; d ? res(d) : rej(new Error('dict ' + code)); }
      s.addEventListener('load', done);
      s.addEventListener('error', function () { delete cache[code]; rej(new Error('load ' + code)); });
      s.src = DICT_BASE + code + '.js' + DICT_Q; s.async = true; D.head.appendChild(s);
    });
    return cache[code];
  }
  function loadFont(code) {
    var fam = FONTS[code];
    if (!fam || D.getElementById('i18n-font-' + code)) return Promise.resolve();
    return new Promise(function (res) {
      var l = D.createElement('link');
      l.id = 'i18n-font-' + code; l.rel = 'stylesheet';
      l.href = 'https://fonts.googleapis.com/css2?family=' + fam + '&display=swap';
      l.onload = l.onerror = function () { res(); };
      D.head.appendChild(l);
      setTimeout(res, 1500); // never block the switch on a slow font CSS
    });
  }

  /* ---------- 4. Fit translated one-line text into the fixed 1920 design ---------- */
  function unitOf(el) {
    var st = el.closest('.hero-stage, .cat-stage');
    return st ? st.clientWidth / 1920 : 1;
  }
  function padBox(el) {
    var cs = getComputedStyle(el);
    return el.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
  }
  var FIT = [
    ['.hero-title, .hero-sub', function (el) { return el.closest('.hero-stage').clientWidth * 0.92; }],
    ['.steps h3, .steps p', function (el) { return 250 * unitOf(el); }],
    ['.years-oem, .years-pm', function (el) { return 560 * unitOf(el); }],
    // the machines line also has to stop short of the arrow beside the photos (arrow centre 540 units in, at least 44px wide)
    ['.years-facts', function (el) {
      var u = unitOf(el), line = el.children[1], lim = 540 * u - Math.max(28 * u, 22) - 8 * u;
      return Math.min(560 * u, lim * textWidth(el) / (textWidth(line) + parseFloat(getComputedStyle(line).paddingLeft)));
    }],
    ['.years-label', function (el) { return 330 * unitOf(el); }],
    ['.cat-hero--garden .cat-title', function (el) { return 1100 * unitOf(el); }],
    ['.cat-hero--automotive .cat-title, .cat-hero--packaging .cat-title', function (el) { return 620 * unitOf(el); }],
    ['.cat-title', function (el) { return 660 * unitOf(el); }],
    ['.btn-learn, .cat-btn, .new-badge', function (el) { return el.clientWidth * 0.84; }],
    ['.why-card h3', function (el) { return padBox(el.parentNode); }]
  ];
  var fitted = [];
  function textWidth(el) {
    var r = D.createRange(); r.selectNodeContents(el);
    return r.getBoundingClientRect().width;
  }
  function clearFit() {
    fitted.forEach(function (el) { el.style.fontSize = ''; el.style.letterSpacing = ''; });
    fitted = [];
  }
  function fit() {
    clearFit();
    FIT.forEach(function (row) {
      if (current === 'en' && row[0].indexOf('.years-facts') < 0) return; // the English layout is drawn to size, except the facts list
      [].forEach.call(D.querySelectorAll(row[0]), function (el) {
        if (fitted.indexOf(el) > -1) return;
        var cs = getComputedStyle(el);
        if (cs.whiteSpace.indexOf('nowrap') < 0 && cs.whiteSpace !== 'pre') return; // wraps normally (mobile)
        var max = row[1](el), w = textWidth(el);
        if (!max || !w || w <= max + 0.5) return;
        var k = max / w;
        el.style.fontSize = (parseFloat(cs.fontSize) * k).toFixed(2) + 'px';
        var ls = parseFloat(cs.letterSpacing);
        if (ls) el.style.letterSpacing = (ls * k).toFixed(2) + 'px';
        fitted.push(el);
      });
    });
  }
  var fitRaf = 0;
  function refit() { cancelAnimationFrame(fitRaf); fitRaf = requestAnimationFrame(fit); }
  var fitW = window.innerWidth; // mobile URL bar show/hide fires resize with the same width: skip the re-measure
  window.addEventListener('resize', function () { if (window.innerWidth === fitW) return; fitW = window.innerWidth; refit(); });

  /* ---------- 5. Switch ---------- */
  var current = 'en', token = 0;
  function sync(code, busy) {
    flags.forEach(function (b) {
      var on = b.dataset.lang === code;
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.classList.toggle('is-loading', !!busy && on);
    });
    if (select) select.value = code;
  }
  function persist(code) {
    try { localStorage.setItem(STORE, code); } catch (e) {} // English is saved too, so a chosen English beats the browser language
    try {
      var u = new URL(location.href);
      if (code === 'en') u.searchParams.delete('lang'); else u.searchParams.set('lang', code);
      if (u.href !== location.href) history.replaceState(history.state, '', u.href);
    } catch (e) {}
  }
  function setLang(code, opts) {
    opts = opts || {};
    if (!NAMES[code]) code = 'en';
    var my = ++token;
    sync(code, code !== 'en');
    return Promise.all([load(code), loadFont(code)]).then(function (r) {
      if (my !== token) return;
      var dict = r[0];
      current = code;
      apply(dict);
      root.lang = code;
      root.dir = RTL[code] ? 'rtl' : 'ltr';
      sync(code, false);
      if (!opts.silent) persist(code);
      if (status && !opts.initial) { status.lang = code; status.textContent = NAMES[code]; }
      root.classList.remove('i18n-pending');
      fit();
      if (D.fonts && D.fonts.ready) D.fonts.ready.then(function () { if (my === token) refit(); });
      D.dispatchEvent(new CustomEvent('ha:langchange', { detail: { lang: code } }));
    }).catch(function () {
      if (my !== token) return;
      sync(current, false);
      root.classList.remove('i18n-pending');
      if (status) { status.lang = 'en'; status.textContent = 'Could not load ' + NAMES[code] + '. Please try again.'; }
    });
  }

  flags.forEach(function (b) {
    b.addEventListener('click', function () { if (b.dataset.lang !== current || b.classList.contains('is-loading')) setLang(b.dataset.lang); });
    // Warm the dictionary on intent so the click feels instant
    b.addEventListener('pointerenter', function () { load(b.dataset.lang).catch(function () {}); }, { once: true });
  });
  if (select) select.addEventListener('change', function () { setLang(select.value); });

  // Initial language: ?lang= beats the saved choice; default English.
  // Initial language: ?lang= beats the saved choice; with neither, the browser's preferred language (first one the
  // site supports, English included); otherwise English. A browser-picked language is not saved or put in the URL.
  function browserLang() {
    var list = navigator.languages || [navigator.language || ''];
    for (var i = 0; i < list.length; i++) {
      var c = String(list[i]).slice(0, 2).toLowerCase();
      c = c === 'iw' ? 'he' : c === 'in' ? 'id' : c;
      if (NAMES[c]) return c;
    }
    return 'en';
  }
  var init = 'en', auto = false;
  try {
    var q = new URLSearchParams(location.search).get('lang');
    init = (q && NAMES[q]) ? q : localStorage.getItem(STORE);
    if (!init || !NAMES[init]) { init = browserLang(); auto = true; }
  } catch (e) {}
  if (init !== 'en' && NAMES[init]) setLang(init, { initial: true, silent: auto });
  else {
    sync('en', false); root.classList.remove('i18n-pending');
    fit();
    if (D.fonts && D.fonts.ready) D.fonts.ready.then(refit);
  }

  // Diagnostics for QA (no UI): HA_I18N_DEBUG.missing() lists English keys absent from the active dictionary.
  window.HA_I18N_DEBUG = {
    lang: function () { return current; },
    keys: function () { return runs.map(function (r) { return r.key; }); },
    missing: function () { return missing.slice(); },
    fitted: function () { return fitted.map(function (el) { return el.className || el.tagName; }); },
    set: setLang
  };
})();
