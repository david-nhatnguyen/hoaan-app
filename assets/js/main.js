/* Hoa An minisite: banner pagers + click-to-zoom lightbox (no dependencies) */
(function () {
  'use strict';
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* Focus rings only for keyboard users: hide them after pointer input, bring them back on Tab */
  var root = document.documentElement;
  document.addEventListener('pointerdown', function () { root.classList.add('pointer-nav'); }, true);
  document.addEventListener('keydown', function (e) { if (e.key === 'Tab') root.classList.remove('pointer-nav'); }, true);

  /* ---------------- Banner pagers: next/prev swaps the small images inside each banner ---------------- */
  function initPager(root) {
    var view = root.querySelector('.pager-view');
    var pages = Array.prototype.slice.call(view.querySelectorAll('.pager-page'));
    var dots = Array.prototype.slice.call(root.querySelectorAll('.pager-dots button'));
    var index = 0;

    function setState() {
      pages.forEach(function (p, n) {
        var on = n === index;
        p.classList.toggle('is-active', on);
        p.toggleAttribute('inert', !on);
        p.setAttribute('aria-hidden', on ? 'false' : 'true');
      });
      dots.forEach(function (d, n) { d.setAttribute('aria-current', n === index ? 'true' : 'false'); });
    }
    function go(i, dir) {
      var nextIndex = (i + pages.length) % pages.length;
      if (nextIndex === index) return;
      dir = dir || (nextIndex > index ? 1 : -1);
      var incoming = pages[nextIndex], outgoing = pages[index];
      // Incoming page starts offset in the travel direction, outgoing leaves the other way
      incoming.style.transition = 'none';
      incoming.style.setProperty('--dx', (dir * 28) + 'px');
      void incoming.offsetWidth;
      incoming.style.transition = '';
      outgoing.style.setProperty('--dx', (-dir * 28) + 'px');
      index = nextIndex;
      setState();
      // Warm up lazy images of the page after this one
      var after = pages[(index + dir + pages.length) % pages.length];
      after.querySelectorAll('img[loading="lazy"]').forEach(function (im) { im.loading = 'eager'; });
    }
    root.querySelector('.pager-arrow.next').addEventListener('click', function () { go(index + 1, 1); });
    root.querySelector('.pager-arrow.prev').addEventListener('click', function () { go(index - 1, -1); });
    dots.forEach(function (d, n) { d.addEventListener('click', function () { go(n); }); });

    // Touch swipe on the item area (mouse clicks still open the image viewer)
    var sx = 0, sy = 0, tracking = false, swipedAt = 0;
    view.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'mouse') return;
      tracking = true; sx = e.clientX; sy = e.clientY;
    });
    view.addEventListener('pointerup', function (e) {
      if (!tracking) return;
      tracking = false;
      var dx = e.clientX - sx, dy = e.clientY - sy;
      if (Math.abs(dx) > 45 && Math.abs(dx) > Math.abs(dy) * 1.3) {
        go(index + (dx < 0 ? 1 : -1), dx < 0 ? 1 : -1);
        swipedAt = Date.now();
      }
    });
    // A swipe must not also open the image viewer
    view.addEventListener('click', function (ev) {
      if (Date.now() - swipedAt < 500) { ev.preventDefault(); ev.stopPropagation(); }
    }, true);
    view.addEventListener('pointercancel', function () { tracking = false; });

    setState();
  }
  document.querySelectorAll('[data-pager]').forEach(initPager);

  /* ---------------- Lightbox ---------------- */
  var box = document.querySelector('.lightbox');
  if (!box) return;
  var ICON = {
    close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    prev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
    next: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>'
  };
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-label', 'Image viewer');
  box.innerHTML =
    '<div class="lb-top"><span class="lb-title"></span><span class="lb-count" aria-live="polite"></span>' +
    '<button class="lb-close" type="button" aria-label="Close">' + ICON.close + '</button></div>' +
    '<div class="lb-stage">' +
      '<button class="lb-nav prev" type="button" aria-label="Previous image">' + ICON.prev + '</button>' +
      '<figure class="lb-figure"><img class="lb-img" alt=""><span class="lb-spinner" aria-hidden="true"></span></figure>' +
      '<button class="lb-nav next" type="button" aria-label="Next image">' + ICON.next + '</button>' +
    '</div>' +
    '<div><p class="lb-caption"></p><div class="lb-thumbs"></div></div>';

  var elTitle = box.querySelector('.lb-title'), elCount = box.querySelector('.lb-count');
  var elFig = box.querySelector('.lb-figure'), elImg = box.querySelector('.lb-img');
  var elCap = box.querySelector('.lb-caption'), elThumbs = box.querySelector('.lb-thumbs');
  var btnPrev = box.querySelector('.lb-nav.prev'), btnNext = box.querySelector('.lb-nav.next');
  var items = [], cur = 0, opener = null, loadToken = 0, closeTimer = 0;

  function captionFor(img) {
    var card = img.closest('.p-card, .steps li');
    if (card) {
      var h = card.querySelector('h3');
      if (h) return h.textContent + (card.querySelector('p') && card.matches('.steps li') ? ' — ' + card.querySelector('p').textContent : '');
    }
    // a visible caption next to the photo (gallery, customer visits) is already in the reader's language
    var li = img.closest('li'), cap = li && li.querySelector('.g-cap, .visit-cap');
    if (cap) {
      var parts = [].map.call(cap.children.length ? cap.children : [cap], function (n) { return n.textContent.replace(/\s+/g, ' ').trim(); }).filter(Boolean);
      if (parts.length) return parts.join(' — ');
    }
    return img.getAttribute('alt') || '';
  }
  function groupTitle(img) {
    var g = img.closest('[data-lightbox]');
    if (!g) return '';
    var t = g.getAttribute('data-lightbox');
    if (t) return t;
    var sec = img.closest('.category');
    var head = sec && sec.querySelector('.cat-title, .cat-banner');
    if (!head) return '';
    return head.classList.contains('cat-banner') ? head.getAttribute('alt') : head.textContent.replace(/\s+/g, ' ').trim();
  }
  function collect(img) {
    var g = img.closest('[data-lightbox]');
    return g ? Array.prototype.slice.call(g.querySelectorAll('img.zoomable')) : [img];
  }

  function show(i, dir) {
    cur = (i + items.length) % items.length;
    var img = items[cur];
    var full = img.getAttribute('data-full') || img.currentSrc || img.src;
    var token = ++loadToken;
    elImg.classList.remove('is-in');
    elImg.classList.toggle('is-light', !!img.closest('.new-row, .hero-products, .cert-row'));
    elFig.classList.add('is-loading');
    var pre = new Image();
    pre.onload = pre.onerror = function () {
      if (token !== loadToken) return;
      elImg.src = full;
      elImg.alt = img.getAttribute('alt') || '';
      elFig.classList.remove('is-loading');
      requestAnimationFrame(function () { elImg.classList.add('is-in'); });
    };
    pre.src = full;
    elTitle.textContent = groupTitle(img);
    elCap.textContent = captionFor(img);
    elCount.textContent = items.length > 1 ? (cur + 1) + ' / ' + items.length : '';
    var multi = items.length > 1;
    btnPrev.hidden = btnNext.hidden = !multi;
    Array.prototype.forEach.call(elThumbs.children, function (b, n) { b.setAttribute('aria-current', n === cur ? 'true' : 'false'); });
    var active = elThumbs.children[cur];
    if (active) elThumbs.scrollTo({ left: active.offsetLeft - (elThumbs.clientWidth - active.offsetWidth) / 2, behavior: 'smooth' }); // strip only, never the page
    // Preload neighbours for instant next/prev
    if (multi) [cur + 1, cur - 1].forEach(function (k) {
      var n = items[(k + items.length) % items.length];
      new Image().src = n.getAttribute('data-full') || n.src;
    });
  }

  function open(img) {
    clearTimeout(closeTimer); // opened again while the last one is still fading out
    opener = img;
    items = collect(img);
    elThumbs.innerHTML = '';
    if (items.length > 1) items.forEach(function (it, n) {
      var b = document.createElement('button');
      b.type = 'button';
      var dl = (window.HA_I18N || {})[document.documentElement.lang] || {};
      b.setAttribute('aria-label', (dl['Show image'] || 'Show image') + ' ' + (n + 1));
      b.innerHTML = '<img src="' + (it.currentSrc || it.src) + '" alt="">';
      b.addEventListener('click', function () { show(n); });
      elThumbs.appendChild(b);
    });
    box.hidden = false;
    box.style.pointerEvents = '';
    document.body.classList.add('lb-lock');
    requestAnimationFrame(function () { box.classList.add('is-open'); });
    show(items.indexOf(img));
    box.querySelector('.lb-close').focus();
  }
  function close() {
    box.classList.remove('is-open');
    box.style.pointerEvents = 'none'; // while it fades out, a tap already reaches the next photo
    document.body.classList.remove('lb-lock');
    loadToken++; // a photo still loading must not show up after closing
    clearTimeout(closeTimer);
    closeTimer = setTimeout(function () { box.hidden = true; elImg.removeAttribute('src'); }, reduceMotion ? 0 : 250);
    if (opener) opener.focus({ preventScroll: true });
  }

  box.querySelector('.lb-close').addEventListener('click', close);
  btnPrev.addEventListener('click', function () { show(cur - 1); });
  btnNext.addEventListener('click', function () { show(cur + 1); });
  box.addEventListener('click', function (e) {
    if (e.target === box || e.target.classList.contains('lb-stage') || e.target === elFig) close();
  });
  document.addEventListener('keydown', function (e) {
    if (box.hidden) return;
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowRight') show(cur + 1);
    else if (e.key === 'ArrowLeft') show(cur - 1);
    else if (e.key === 'Tab') {
      var f = Array.prototype.filter.call(box.querySelectorAll('button'), function (b) { return !b.hidden && b.offsetParent; });
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
  // Swipe inside the viewer
  var sx = 0;
  elFig.addEventListener('touchstart', function (e) { sx = e.touches[0].clientX; }, { passive: true });
  elFig.addEventListener('touchend', function (e) {
    var d = e.changedTouches[0].clientX - sx;
    if (Math.abs(d) > 50 && items.length > 1) show(cur + (d < 0 ? 1 : -1));
  });

  // Whole product card opens its photo in the lightbox
  document.querySelectorAll('.p-card').forEach(function (card) {
    card.addEventListener('click', function (e) {
      if (e.target.closest('img.zoomable')) return;
      var img = card.querySelector('img.zoomable');
      if (img) img.click();
    });
  });

  // Make images zoomable
  var zoomables = [];
  // keep the "View larger: …" screen-reader label in the page language (the alt text itself is translated by i18n.js)
  document.addEventListener('ha:langchange', function (e) {
    var dict = (window.HA_I18N || {})[e.detail && e.detail.lang] || {};
    var vl = dict['View larger'] || 'View larger';
    zoomables.forEach(function (img) { img.setAttribute('aria-label', vl + ': ' + (img.getAttribute('alt') || '')); });
  });
  function zoomable(img) {
    if (img.closest('.lightbox') || img.classList.contains('zoomable')) return;
    img.classList.add('zoomable');
    img.setAttribute('tabindex', '0');
    img.setAttribute('role', 'button');
    var zl = (window.HA_I18N || {})[document.documentElement.lang] || {};
    img.setAttribute('aria-label', (zl['View larger'] || 'View larger') + ': ' + (img.getAttribute('alt') || 'image'));
    zoomables.push(img);
    img.addEventListener('click', function () { open(img); });
    img.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(img); }
    });
  }
  document.querySelectorAll('[data-lightbox] img, img[data-zoom]').forEach(zoomable);
  window.HA_ZOOM = zoomable; // product.js adds photos when a colour/size pill is picked

  /* ---------------- Header: company profile dropdown ---------------- */
  var pToggle = document.querySelector('.profile-toggle');
  var pPanel = document.getElementById('company-profile');
  if (pToggle && pPanel) {
    var setProfile = function (open) {
      pPanel.hidden = !open;
      pToggle.setAttribute('aria-expanded', String(open));
      var dp = (window.HA_I18N || {})[document.documentElement.lang] || {}, kp = open ? 'Hide company profile' : 'Show company profile';
      pToggle.setAttribute('aria-label', dp[kp] || kp);
    };
    pToggle.addEventListener('click', function () { setProfile(pPanel.hidden); });
    // following a link inside the panel (certificates / contact) closes it
    pPanel.addEventListener('click', function (e) { if (e.target.closest('a')) setProfile(false); });
    document.addEventListener('click', function (e) {
      if (!pPanel.hidden && !pPanel.contains(e.target) && !pToggle.contains(e.target)) setProfile(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !pPanel.hidden) { setProfile(false); pToggle.focus(); }
    });
  }

  /* (scroll-spy lives in the 'Sticky nav: state, scroll-spy' block) */
})();

/* FAQ: open the answer a link points to (#faq-3), e.g. when shared */
(function () {
  function openFromHash() {
    var id = decodeURIComponent(location.hash.slice(1));
    var el = id && document.getElementById(id);
    if (el && el.matches('details.faq-item') && !el.open) el.open = true;
  }
  openFromHash();
  window.addEventListener('hashchange', openFromHash);
})();

/* Factory video tour: autoplays (muted) when scrolled into view, playlist, pauses when scrolled away */
(function () {
  var player = document.querySelector('.tour-player');
  if (!player) return;
  var section = player.closest('.tour');
  var video = player.querySelector('video'), play = player.querySelector('.tour-play');
  var now = player.querySelector('.tour-now'), dur = player.querySelector('.tour-play-d');
  var sound = player.querySelector('.tour-sound');
  var items = [].slice.call(document.querySelectorAll('.tour-item'));
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var saveData = !!(navigator.connection && navigator.connection.saveData);
  var touchSmall = window.matchMedia && window.matchMedia('(max-width: 1000px), (hover: none)').matches; // phones/tablets: tap to play
  var userPaused = false;  // the visitor paused it themselves: never auto-resume
  var ourPause = false;    // the pause came from this script (scrolled away / switching clip)

  function state(s) {
    player.dataset.state = s;
    if (section) section.toggleAttribute('data-playing', s === 'playing');
  }
  function active() { return items.filter(function (b) { return b.getAttribute('aria-pressed') === 'true'; })[0] || items[0]; }
  function syncTitle() { var a = active(); if (a && now) now.textContent = a.querySelector('.tour-t').textContent; }
  function syncSound() { if (sound) sound.hidden = !(video.muted && !video.paused && !video.ended); }
  function start(withSound) {
    if (withSound) video.muted = false;
    userPaused = false;
    state('loading'); video.controls = true;
    var p = video.play();
    if (p && p.catch) p.catch(function () { state('idle'); video.controls = false; syncSound(); });
  }
  // Ambient autoplay: muted (browsers only allow that), skipped for reduced motion / data saver
  function autoStart() {
    if (calm || saveData || touchSmall || userPaused || !video.paused || video.ended) return;
    video.muted = true;
    start(false);
  }
  function quietPause() { if (!video.paused) { ourPause = true; video.pause(); } }

  play.addEventListener('click', function () { start(true); });
  if (sound) sound.addEventListener('click', function () {
    video.muted = false;
    if (video.paused) start(true);
    syncSound();
  });
  video.addEventListener('playing', function () { state('playing'); syncSound(); });
  video.addEventListener('waiting', function () { if (player.dataset.state !== 'idle') state('loading'); });
  video.addEventListener('pause', function () {
    if (ourPause) ourPause = false; else if (!video.ended) userPaused = true;
    if (!video.ended && player.dataset.state !== 'idle') state('paused');
    syncSound();
  });
  video.addEventListener('volumechange', syncSound);
  video.addEventListener('ended', function () { state('ended'); video.controls = false; syncSound(); });

  items.forEach(function (b) {
    b.addEventListener('click', function () {
      if (b.getAttribute('aria-pressed') === 'true') { if (video.paused) start(true); return; }
      items.forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      quietPause();
      video.setAttribute('poster', b.dataset.poster);
      video.querySelector('source').src = b.dataset.src;
      video.load();
      if (dur) dur.textContent = b.dataset.dur;
      syncTitle();
      start(true); // a click is a user gesture, so playback with sound is allowed
      if (window.matchMedia('(max-width: 1000px)').matches) player.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'center' });
    });
  });

  // Play when at least half the player is on screen, pause once it is mostly gone
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.intersectionRatio >= 0.5) autoStart();
        else if (e.intersectionRatio < 0.25) quietPause();
      });
    }, { threshold: [0, 0.25, 0.5] }).observe(player);
  }
  document.addEventListener('ha:langchange', syncTitle);
  syncTitle();
})();

/* ---------------- Sticky nav: state, scroll-spy ---------------- */
(function () {
  var bar = document.querySelector('.navbar');
  if (!bar) return;
  var links = bar.querySelector('.nav-links');
  var anchors = [].slice.call(bar.querySelectorAll('.nav-links > li > a[href^="#"]')); // top-level only: panel links never light up
  var targets = anchors.map(function (a) {
    return { a: a, el: document.getElementById(a.getAttribute('href').slice(1)) };
  }).filter(function (t) { return t.el; });

  function fades() {
    if (!links) return;
    var max = links.scrollWidth - links.clientWidth;
    links.style.setProperty('--fade-l', links.scrollLeft > 4 ? '26px' : '0px');
    links.style.setProperty('--fade-r', max - links.scrollLeft > 4 ? '26px' : '0px');
  }

  var ticking = false, shown, stuck;
  var spyOff = window.matchMedia('(max-width: 1000px)');
  function update() {
    ticking = false;
    // phones/tablets: this bar is hidden (bottom tab bar instead) - no reads, no writes while scrolling
    if (spyOff.matches) {
      if (shown !== null) { shown = null; anchors.forEach(function (a) { a.removeAttribute('aria-current'); }); }
      return;
    }
    var st = bar.getBoundingClientRect().top <= 0.5;
    if (st !== stuck) { stuck = st; bar.classList.toggle('is-stuck', st); }
    // scroll-spy: of the targets already under the bar, the one lowest on the page wins
    // (menu order is not page order: Company profile sits above Mold shop)
    var line = window.scrollY + bar.offsetHeight + 24, current = null, best = -Infinity, last = null, lastTop = -Infinity;
    targets.forEach(function (t) {
      var top = t.el.getBoundingClientRect().top + window.scrollY;
      if (top <= line && top > best) { best = top; current = t; }
      if (top > lastTop) { lastTop = top; last = t; }
    });
    // at the very bottom the lowest section wins, so a short final section still lights up
    if (window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4) current = last;
    if (current === shown) return; // nothing changed: no DOM writes while scrolling
    shown = current;
    anchors.forEach(function (a) {
      if (current && a === current.a) a.setAttribute('aria-current', 'true');
      else a.removeAttribute('aria-current');
    });
    if (current && links) {
      var r = current.a.getBoundingClientRect(), lr = links.getBoundingClientRect();
      // scroll only the tab strip (never Element.scrollIntoView: it also nudged the page up ~56px = the jerk on mobile)
      if (r.left < lr.left || r.right > lr.right) links.scrollTo({ left: links.scrollLeft + (r.left - lr.left) - (lr.width - r.width) / 2, behavior: 'smooth' });
    }
  }
  function onScroll() { if (!ticking) { ticking = true; requestAnimationFrame(update); } }

  window.addEventListener('scroll', onScroll, { passive: true });
  var lastW = window.innerWidth;
  window.addEventListener('resize', function () { if (window.innerWidth === lastW) return; lastW = window.innerWidth; fades(); onScroll(); }, { passive: true });
  if (links) links.addEventListener('scroll', fades, { passive: true });
  fades(); update();
})();

/* ---------------- Store search: suggestions over sections and products ---------------- */
(function () {
  var form = document.querySelector('.search');
  if (!form || window.HASearch) return;   // the site-wide search (search.js) runs this box now
  var input = form.querySelector('#q');
  var panel = form.querySelector('.search-panel');
  var list = form.querySelector('.search-list');
  var empty = form.querySelector('.search-empty');
  var clear = form.querySelector('.search-clear');
  if (!input || !panel || !list) return;

  var SECTION_ICON = '<span class="search-ico"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg></span>';
  var index = [], hits = [], active = -1, timer;

  // lowercase + strip accents, keeping a map back to the original indexes so we can highlight
  function norm(s) {
    var out = '', map = [];
    for (var i = 0; i < s.length; i++) {
      var ch = s[i].toLowerCase().replace(/đ/g, 'd').normalize('NFD').replace(/[̀-ͯ]/g, '');
      for (var k = 0; k < ch.length; k++) { out += ch[k]; map.push(i); }
    }
    return { t: out, map: map };
  }
  function clean(el) { return el ? el.textContent.replace(/\s+/g, ' ').trim() : ''; }

  // English label behind a translated one (reverse of the active i18n dictionary), so "garden hose" also finds "Ống tưới vườn"
  function englishMap() {
    var sel = document.getElementById('lang-select'), dict = (window.HA_I18N || {})[sel && sel.value], rev = {};
    if (dict) Object.keys(dict).forEach(function (en) { rev[String(dict[en]).replace(/\s+/g, ' ').trim().toLowerCase()] = en.replace(/\s+/g, ' ').trim(); });
    return rev;
  }

  function build() {
    var out = [], seen = {}, rev = englishMap();
    function add(item) {
      var key = item.type + '|' + item.label.toLowerCase();
      if (!item.label || !item.el || seen[key]) return;
      seen[key] = 1; item.n = norm(item.label);
      var en = rev[item.label.toLowerCase()];
      if (en && en.toLowerCase() !== item.label.toLowerCase()) item.e = norm(en).t;
      out.push(item);
    }
    document.querySelectorAll('.nav-sections a[href^="#"], .nav-links a[href^="#"]').forEach(function (a) {
      add({ type: 'section', label: clean(a), sub: '', el: document.getElementById(a.getAttribute('href').slice(1)) });
    });
    document.querySelectorAll('section.category').forEach(function (sec) {
      add({ type: 'section', label: clean(sec.querySelector('.cat-title')), sub: '', el: sec });
    });
    [['#factory-tour', '.tour-title'], ['#faq', '.faq-head h2'], ['#certificates', '.section-title']].forEach(function (pair) {
      var sec = document.querySelector(pair[0]);
      if (sec) add({ type: 'section', label: clean(sec.querySelector(pair[1])), sub: '', el: sec });
    });
    document.querySelectorAll('.p-card, .tcard').forEach(function (card) {
      var sec = card.closest('section.category');
      add({
        type: 'product', label: clean(card.querySelector('h3')),
        sub: sec ? clean(sec.querySelector('.cat-title')) : '', el: card, img: card.querySelector('.ph, .tcard-img')
      });
    });
    index = out;
  }

  function search(q) {
    var nq = norm(q).t;
    if (!nq) return [];
    return index.map(function (it) {
      var t = it.n.t, at = t.indexOf(nq), alt = false;
      if (at < 0 && it.e) { t = it.e; at = t.indexOf(nq); alt = true; }   // matched the English name instead
      if (at < 0) return null;
      var wordStart = at === 0 || /[\s,.\-/(]/.test(t[at - 1]);
      return { it: it, at: alt ? -1 : at, score: (at === 0 ? 0 : wordStart ? 1 : 2) * 10 + (it.type === 'section' ? 0 : 1) + (alt ? 5 : 0) + at / 1000 };
    }).filter(Boolean).sort(function (a, b) { return a.score - b.score; }).slice(0, 8);
  }

  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function mark(it, at, len) {
    if (at < 0) return esc(it.label);
    var s = it.label, a = it.n.map[at], b = at + len < it.n.map.length ? it.n.map[at + len] : s.length;
    return esc(s.slice(0, a)) + '<mark>' + esc(s.slice(a, b)) + '</mark>' + esc(s.slice(b));
  }

  function open(on) {
    panel.hidden = !on;
    input.setAttribute('aria-expanded', String(!!on));
    if (!on) { active = -1; input.removeAttribute('aria-activedescendant'); }
  }

  function render(q) {
    hits = search(q);
    list.innerHTML = hits.map(function (h, i) {
      var it = h.it;
      var media = it.type === 'product' && it.img
        ? '<img src="' + esc(it.img.getAttribute('src')) + '" alt="" loading="lazy">' : SECTION_ICON;
      return '<li id="sr-' + i + '" role="option" aria-selected="false"><button type="button">' + media +
        '<span class="search-tx"><b>' + mark(it, h.at, norm(q).t.length) + '</b>' +
        (it.sub ? '<span>' + esc(it.sub) + '</span>' : '') + '</span></button></li>';
    }).join('');
    if (empty) empty.hidden = !!hits.length || !q;
    active = -1;
    open(!!q && (hits.length > 0 || !!empty));
  }

  function highlight(i) {
    var items = list.children;
    for (var k = 0; k < items.length; k++) {
      items[k].classList.toggle('is-active', k === i);
      items[k].setAttribute('aria-selected', String(k === i));
    }
    active = i;
    if (i >= 0) { input.setAttribute('aria-activedescendant', 'sr-' + i); items[i].scrollIntoView({ block: 'nearest' }); }
    else input.removeAttribute('aria-activedescendant');
  }

  function go(i) {
    var hit = hits[i];
    if (!hit) return;
    open(false);
    var el = hit.it.el;
    var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    el.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: hit.it.type === 'product' ? 'center' : 'start' });
    el.classList.remove('ha-flash');
    void el.offsetWidth;
    el.classList.add('ha-flash');
    setTimeout(function () { el.classList.remove('ha-flash'); }, 1800);
    var img = el.querySelector && el.querySelector('img.zoomable');
    if (img) img.setAttribute('tabindex', '0');
    input.blur();
  }

  input.addEventListener('input', function () {
    if (clear) clear.hidden = !input.value;
    clearTimeout(timer);
    timer = setTimeout(function () { render(input.value.trim()); }, 120);
  });
  input.addEventListener('focus', function () { if (input.value.trim()) render(input.value.trim()); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      if (panel.hidden || !hits.length) return;
      e.preventDefault();
      highlight((active + (e.key === 'ArrowDown' ? 1 : hits.length - 1) + (active < 0 && e.key === 'ArrowUp' ? 1 : 0)) % hits.length);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      go(active >= 0 ? active : 0);
    } else if (e.key === 'Escape') {
      if (!panel.hidden) { open(false); } else { input.value = ''; if (clear) clear.hidden = true; }
    }
  });
  list.addEventListener('click', function (e) {
    var li = e.target.closest('li');
    if (li) go([].indexOf.call(list.children, li));
  });
  if (clear) clear.addEventListener('click', function () {
    input.value = ''; clear.hidden = true; open(false); input.focus();
  });
  document.addEventListener('click', function (e) { if (!form.contains(e.target)) open(false); });
  document.addEventListener('ha:langchange', function () { build(); if (!panel.hidden) render(input.value.trim()); });
  build();
})();

/* ===== Language picker: styled dropdown on top of the native <select> (the select stays the source of truth for i18n.js) ===== */
(function () {
  'use strict';
  var select = document.getElementById('lang-select');
  var wrap = select && select.closest('.lang-pick');
  if (!wrap) return;
  var opts = [].slice.call(select.options);
  var uid = 'lang-dd';

  var btn = document.createElement('button');
  btn.type = 'button'; btn.className = 'lang-btn';
  btn.setAttribute('aria-haspopup', 'listbox'); btn.setAttribute('aria-expanded', 'false'); btn.setAttribute('aria-controls', uid);
  var label = document.createElement('span'); label.className = 'lang-btn-txt'; btn.appendChild(label);

  var panel = document.createElement('ul');
  panel.id = uid; panel.className = 'lang-dd'; panel.setAttribute('role', 'listbox'); panel.setAttribute('aria-label', 'Language'); panel.tabIndex = -1; panel.hidden = true;
  var items = opts.map(function (o) {
    var li = document.createElement('li');
    li.setAttribute('role', 'option'); li.dataset.value = o.value; li.id = uid + '-' + o.value;
    li.innerHTML = '<span class="lang-code"></span><span class="lang-name"></span><svg class="lang-check" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>';
    li.querySelector('.lang-code').textContent = o.value.toUpperCase();
    var nm = li.querySelector('.lang-name'); nm.textContent = o.textContent; nm.lang = o.value;
    if (/^(ar|he)$/.test(o.value)) nm.dir = 'rtl';
    panel.appendChild(li);
    return li;
  });

  select.classList.add('lang-native'); select.tabIndex = -1; select.setAttribute('aria-hidden', 'true');
  wrap.insertBefore(btn, select); wrap.appendChild(panel);
  wrap.classList.add('is-enhanced');
  // the wrapper is a <label>: stop it forwarding clicks inside the panel to the button
  wrap.addEventListener('click', function (e) { if (panel.contains(e.target)) e.preventDefault(); });

  var active = -1;
  function sync() {
    var v = select.value;
    var o = opts.filter(function (x) { return x.value === v; })[0] || opts[0];
    label.textContent = o.textContent; label.lang = o.value; label.setAttribute('data-code', o.value.toUpperCase());
    items.forEach(function (li) { li.setAttribute('aria-selected', li.dataset.value === v ? 'true' : 'false'); });
  }
  function setActive(i) {
    active = (i + items.length) % items.length;
    items.forEach(function (li, k) { li.classList.toggle('is-active', k === active); });
    panel.setAttribute('aria-activedescendant', items[active].id);
    var li = items[active], top = li.offsetTop, bot = top + li.offsetHeight;
    if (top < panel.scrollTop) panel.scrollTop = top - 6; else if (bot > panel.scrollTop + panel.clientHeight) panel.scrollTop = bot - panel.clientHeight + 6;
  }
  function isOpen() { return !panel.hidden; }
  function open(on, focusList) {
    if (on === isOpen()) return;
    panel.hidden = !on; btn.setAttribute('aria-expanded', on ? 'true' : 'false'); wrap.classList.toggle('is-open', on);
    if (on) {
      sync();
      panel.classList.remove('to-left');
      var r = panel.getBoundingClientRect();
      if (r.left < 8) panel.classList.add('to-left');
      setActive(Math.max(0, opts.map(function (o) { return o.value; }).indexOf(select.value)));
      if (focusList) panel.focus({ preventScroll: true });
    } else { active = -1; panel.removeAttribute('aria-activedescendant'); }
  }
  function choose(i) {
    var v = items[i].dataset.value;
    open(false); btn.focus({ preventScroll: true });
    if (v !== select.value) { select.value = v; select.dispatchEvent(new Event('change', { bubbles: true })); }
    sync();
  }

  btn.addEventListener('click', function (e) { e.preventDefault(); open(!isOpen(), e.detail === 0); });
  btn.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); open(true, true); }
  });
  panel.addEventListener('click', function (e) {
    var li = e.target.closest('[role="option"]'); if (li) choose(items.indexOf(li));
  });
  panel.addEventListener('mousemove', function (e) {
    var li = e.target.closest('[role="option"]'); if (li && items.indexOf(li) !== active) setActive(items.indexOf(li));
  });
  panel.addEventListener('keydown', function (e) {
    var cols = getComputedStyle(panel).gridTemplateColumns.split(' ').length || 1;
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + cols); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - cols); }
    else if (e.key === 'ArrowRight' && cols > 1) { e.preventDefault(); setActive(active + (document.dir === 'rtl' ? -1 : 1)); }
    else if (e.key === 'ArrowLeft' && cols > 1) { e.preventDefault(); setActive(active + (document.dir === 'rtl' ? 1 : -1)); }
    else if (e.key === 'Home') { e.preventDefault(); setActive(0); }
    else if (e.key === 'End') { e.preventDefault(); setActive(items.length - 1); }
    else if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); if (active > -1) choose(active); }
    else if (e.key === 'Escape') { e.preventDefault(); open(false); btn.focus(); }
    else if (e.key === 'Tab') { open(false); }
    else if (e.key.length === 1) {
      var ch = e.key.toLowerCase();
      for (var k = 1; k <= items.length; k++) {
        var j = (active + k) % items.length;
        if (opts[j].textContent.toLowerCase().indexOf(ch) === 0 || opts[j].value.indexOf(ch) === 0) { setActive(j); break; }
      }
    }
  });
  document.addEventListener('click', function (e) { if (isOpen() && !wrap.contains(e.target)) open(false); });
  var ddW = window.innerWidth;
  window.addEventListener('resize', function () { if (window.innerWidth !== ddW) { ddW = window.innerWidth; open(false); } });
  select.addEventListener('change', sync);
  document.addEventListener('ha:langchange', sync);
  sync();
})();

/* ---------------- Mobile app-style bottom tab bar + "More" sheet (<=1000px; the top nav bar is hidden there) ---------------- */
(function () {
  var D = document, nav = D.querySelector('.navbar'), select = D.getElementById('lang-select');
  if (!nav || !window.matchMedia) return;
  var mq = window.matchMedia('(max-width: 1000px)');
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var WORDS = { // the three words this UI adds (everything else is read from the translated page)
    more:  { en: 'More', de: 'Mehr', pt: 'Mais', es: 'Más', fr: 'Plus', it: 'Altro', ru: 'Ещё', ko: '더보기', ja: 'その他', ar: 'المزيد', th: 'เพิ่มเติม', vi: 'Thêm', tr: 'Daha fazla', nl: 'Meer', id: 'Lainnya', he: 'עוד', hi: 'और' },
    lang:  { en: 'Language', de: 'Sprache', pt: 'Idioma', es: 'Idioma', fr: 'Langue', it: 'Lingua', ru: 'Язык', ko: '언어', ja: '言語', ar: 'اللغة', th: 'ภาษา', vi: 'Ngôn ngữ', tr: 'Dil', nl: 'Taal', id: 'Bahasa', he: 'שפה', hi: 'भाषा' },
    close: { en: 'Close', de: 'Schließen', pt: 'Fechar', es: 'Cerrar', fr: 'Fermer', it: 'Chiudi', ru: 'Закрыть', ko: '닫기', ja: '閉じる', ar: 'إغلاق', th: 'ปิด', vi: 'Đóng', tr: 'Kapat', nl: 'Sluiten', id: 'Tutup', he: 'סגור', hi: 'बंद करें' }
  };
  var IC = {
    home: '<path d="M3.5 10.5 12 4l8.5 6.5"/><path d="M5.5 9v10.5h4.5v-6h4v6h4.5V9"/>',
    box:  '<path d="m12 3.5 8 4v9l-8 4-8-4v-9z"/><path d="m4 7.5 8 4 8-4M12 11.5v9"/>',
    mold: '<rect x="3.5" y="4" width="17" height="6" rx="1.5"/><rect x="3.5" y="14" width="17" height="6" rx="1.5"/><path d="M8 10v4M16 10v4M12 7h0M12 17h0"/>',
    mail: '<rect x="3.5" y="5.5" width="17" height="13" rx="2"/><path d="m4.5 7 7.5 6 7.5-6"/>',
    more: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.6"/>',
    org:  '<path d="M4 20.5V8l6-3.5V20.5M10 20.5V10l10 3.5v7"/><path d="M2.5 20.5h19M6.5 10h1M6.5 13.5h1M6.5 17h1M14 15h1.5M14 18h1.5"/>',
    cert: '<circle cx="12" cy="9.5" r="5.5"/><path d="m9 14.5-1.5 6 4.5-2.5 4.5 2.5-1.5-6"/><path d="m9.8 9.6 1.5 1.5 3-3"/>',
    news: '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M7 8.5h10M7 12h10M7 15.5h6"/>',
    job:  '<rect x="3.5" y="7.5" width="17" height="12" rx="2"/><path d="M9 7.5V5.5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5.5v2M3.5 12.5h17"/>',
    chev: '<path d="m9.5 6 6 6-6 6"/>',
    x:    '<path d="M6 6l12 12M18 6 6 18"/>'
  };
  function svg(k, cls) { return '<svg class="' + (cls || 'mt-ic') + '" viewBox="0 0 24 24" aria-hidden="true">' + IC[k] + '</svg>'; }
  // inner pages (product.html) set <body data-home="index.html">: tabs then link back to the homepage sections
  var HOME = D.body.getAttribute('data-home') || '';
  function navText(id) { var a = nav.querySelector('.nav-sections a[href="' + HOME + '#' + id + '"]') || nav.querySelector('.nav-links a[href="' + HOME + '#' + id + '"]'); return a ? a.textContent.trim() : id; }
  function lang() { return (select && select.value) || D.documentElement.lang || 'en'; }
  function w(k) { return WORDS[k][lang()] || WORDS[k].en; }

  // tab -> page section(s) it lights up for (page order: hero, products, company, ..., mold shop, certificates, ..., contact)
  var TABS = [
    { key: 'top', icon: 'home', href: HOME + '#top', ids: ['top'] },
    { key: 'main-products', icon: 'box', href: HOME + '#main-products', ids: ['main-products'] },
    { key: 'company', icon: 'org', href: HOME + '#about', ids: ['about'] },
    { key: 'certificates', icon: 'cert', href: HOME + '#certificates', ids: ['certificates'] },
    { key: 'more', icon: 'more', ids: ['mold-shop', 'news', 'careers', 'contact'] }
  ];
  var SHEET_LINKS = [{ id: 'mold-shop', icon: 'mold' }, { id: 'news', icon: 'news' }, { id: 'careers', icon: 'job' }, { id: 'contact', icon: 'mail' }];

  var bar = D.createElement('nav');
  bar.className = 'mtab'; bar.setAttribute('data-no-i18n', ''); bar.setAttribute('aria-label', 'Menu');
  bar.innerHTML = TABS.map(function (t) {
    return t.href
      ? '<a class="mtab-i" href="' + t.href + '" data-k="' + t.key + '">' + svg(t.icon) + '<span class="mtab-t"></span></a>'
      : '<button class="mtab-i" type="button" data-k="more" aria-haspopup="dialog" aria-expanded="false" aria-controls="msheet">' + svg(t.icon) + '<span class="mtab-t"></span></button>';
  }).join('');

  var sheet = D.createElement('div');
  sheet.className = 'msheet'; sheet.id = 'msheet'; sheet.hidden = true; sheet.setAttribute('data-no-i18n', '');
  sheet.innerHTML =
    '<div class="msheet-bg" data-close></div>' +
    '<div class="msheet-panel" role="dialog" aria-modal="true" aria-labelledby="msheet-title" tabindex="-1">' +
      '<div class="msheet-grab" aria-hidden="true"></div>' +
      '<div class="msheet-head"><h2 class="msheet-title" id="msheet-title"></h2><button class="msheet-x" type="button" data-close>' + svg('x') + '</button></div>' +
      '<ul class="msheet-list">' + SHEET_LINKS.map(function (l) {
        return '<li><a href="' + HOME + '#' + l.id + '" data-close>' + '<span class="msheet-ic">' + svg(l.icon) + '</span><span class="msheet-t" data-id="' + l.id + '"></span>' + svg('chev', 'msheet-chev') + '</a></li>';
      }).join('') + '</ul>' +
      '<div class="msheet-cta"></div>' +
      '<h3 class="msheet-sub"></h3>' +
      '<ul class="msheet-langs" role="listbox"></ul>' +
    '</div>';
  D.body.appendChild(bar); D.body.appendChild(sheet);
  // real height of the tab bar (labels can wrap to 2 lines in long languages): bars and buttons that sit above it read --mtab-h
  (function () { var R = document.documentElement; function h() { var v = bar.offsetHeight; if (v) R.style.setProperty('--mtab-h', v + 'px'); }
    h(); window.addEventListener('resize', h); document.addEventListener('ha:langchange', h);
    if ('ResizeObserver' in window) new ResizeObserver(h).observe(bar); if (document.fonts && document.fonts.ready) document.fonts.ready.then(h); })();

  var panel = sheet.querySelector('.msheet-panel'), moreBtn = bar.querySelector('[data-k="more"]');
  var langList = sheet.querySelector('.msheet-langs'), cta = sheet.querySelector('.msheet-cta');
  var opts = select ? [].slice.call(select.options) : [];
  langList.innerHTML = opts.map(function (o) {
    return '<li><button type="button" role="option" data-v="' + o.value + '" lang="' + o.value + '"><span class="msheet-code">' + o.value.toUpperCase() + '</span><span class="msheet-ln"></span></button></li>';
  }).join('');
  [].forEach.call(langList.querySelectorAll('.msheet-ln'), function (s, i) { s.textContent = opts[i].textContent; });
  // the two header call-to-action buttons, cloned (they carry their own translated labels)
  ['.btn-contact', '.btn-chat'].forEach(function (sel) {
    var src = D.querySelector('.site-header ' + sel) || D.querySelector(sel);
    if (src) { var c = src.cloneNode(true); c.removeAttribute('id'); c.setAttribute('data-close', ''); cta.appendChild(c); }
  });

  function labels() {
    bar.lang = lang(); // lets the browser hyphenate long single-word tab labels (e.g. de "Unternehmensprofil")
    TABS.forEach(function (t) {
      bar.querySelector('[data-k="' + t.key + '"] .mtab-t').textContent = t.key === 'more' ? w('more') : navText(t.key);
    });
    sheet.querySelector('.msheet-title').textContent = w('more');
    sheet.querySelector('.msheet-sub').textContent = w('lang');
    sheet.querySelector('.msheet-x').setAttribute('aria-label', w('close'));
    [].forEach.call(sheet.querySelectorAll('.msheet-t'), function (s) { s.textContent = navText(s.dataset.id); });
    [].forEach.call(langList.querySelectorAll('[role="option"]'), function (b) { b.setAttribute('aria-selected', b.dataset.v === lang() ? 'true' : 'false'); });
    // re-clone CTA text after a language switch
    var srcs = [D.querySelector('.site-header .btn-contact'), D.querySelector('.site-header .btn-chat')];
    [].forEach.call(cta.children, function (c, i) { if (srcs[i]) c.innerHTML = srcs[i].innerHTML; });
  }

  /* open / close */
  var lastFocus = null;
  function isOpen() { return !sheet.hidden; }
  function open() {
    if (isOpen()) return;
    lastFocus = D.activeElement;
    sheet.hidden = false; D.documentElement.classList.add('msheet-lock');
    moreBtn.setAttribute('aria-expanded', 'true');
    requestAnimationFrame(function () { requestAnimationFrame(function () { sheet.classList.add('is-open'); panel.focus({ preventScroll: true }); }); });
  }
  function close(restore) {
    if (!isOpen()) return;
    sheet.classList.remove('is-open'); moreBtn.setAttribute('aria-expanded', 'false');
    D.documentElement.classList.remove('msheet-lock');
    setTimeout(function () { if (!sheet.classList.contains('is-open')) sheet.hidden = true; }, calm ? 0 : 260);
    if (restore !== false && lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
  }
  moreBtn.addEventListener('click', function () { isOpen() ? close() : open(); });
  sheet.addEventListener('click', function (e) {
    var b = e.target.closest('[role="option"]');
    if (b && select) {
      if (select.value !== b.dataset.v) { select.value = b.dataset.v; select.dispatchEvent(new Event('change', { bubbles: true })); }
      labels(); return;
    }
    var c = e.target.closest('[data-close]');
    if (!c) return;
    var href = c.getAttribute('href');
    if (href && href.charAt(0) === '#') { e.preventDefault(); close(false); go(href.slice(1)); }
    else close(!href);
  });
  D.addEventListener('keydown', function (e) {
    if (!isOpen()) return;
    if (e.key === 'Escape') { close(); return; }
    if (e.key === 'Tab') { // keep focus inside the sheet
      var f = [].slice.call(panel.querySelectorAll('a[href], button')).filter(function (x) { return x.offsetParent; });
      if (!f.length) return;
      if (e.shiftKey && D.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && D.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  });
  // swipe the sheet down to dismiss
  var y0 = null, dy = 0;
  panel.addEventListener('touchstart', function (e) { if (panel.scrollTop <= 0) { y0 = e.touches[0].clientY; dy = 0; } }, { passive: true });
  panel.addEventListener('touchmove', function (e) {
    if (y0 === null) return;
    dy = Math.max(0, e.touches[0].clientY - y0);
    panel.style.transform = dy ? 'translateY(' + dy + 'px)' : '';
  }, { passive: true });
  panel.addEventListener('touchend', function () {
    if (y0 === null) return;
    panel.style.transform = ''; if (dy > 90) close(); y0 = null;
  });

  /* tab taps: Home goes to the very top; others to their section */
  function go(id) {
    var el = id === 'top' ? null : D.getElementById(id);
    var y = el ? el.getBoundingClientRect().top + window.scrollY - 8 : 0;
    setActive(TABS.filter(function (t) { return t.ids.indexOf(id) > -1; })[0] || null);
    lockSpy();                                   // keep the tapped tab lit while the page glides there (no hopping through the tabs in between)
    window.scrollTo({ top: Math.max(0, y), behavior: calm ? 'auto' : 'smooth' });
    if (id !== 'top' && history.replaceState) history.replaceState(null, '', '#' + id);
  }
  /* spy lock: released when the programmatic scroll settles (scrollend, or 140ms with no scroll), when the user grabs the page, or after 1.6s */
  var locked = false, settleT = 0, capT = 0;
  function unlock() { if (!locked) return; locked = false; clearTimeout(settleT); clearTimeout(capT); spy(); }
  function lockSpy() {
    locked = true; clearTimeout(settleT); clearTimeout(capT);
    settleT = setTimeout(unlock, 400);           // in case the page is already there and no scroll event fires
    capT = setTimeout(unlock, 1600);
  }
  if ('onscrollend' in window) window.addEventListener('scrollend', function () { if (locked) unlock(); });
  window.addEventListener('scroll', function () { if (locked) { clearTimeout(settleT); settleT = setTimeout(unlock, 140); } }, { passive: true });
  ['touchstart', 'wheel'].forEach(function (ev) { window.addEventListener(ev, function (e) { if (locked && !bar.contains(e.target)) unlock(); }, { passive: true }); });
  [].forEach.call(bar.querySelectorAll('a.mtab-i'), function (a) {
    a.addEventListener('click', function (e) { if (HOME) return; e.preventDefault(); go(a.getAttribute('href').slice(1)); });
  });

  /* active tab: cached section offsets + scrollY only (no layout reads while scrolling); DOM writes only on change */
  var marks = [], active = null, tick = false;
  function measure() {
    marks = [];
    TABS.forEach(function (t) { t.ids.forEach(function (id) {
      var el = D.getElementById(id); if (el) marks.push({ y: id === 'top' ? 0 : el.getBoundingClientRect().top + window.scrollY, t: t });
    }); });
    marks.sort(function (a, b) { return a.y - b.y; });
    spy();
  }
  function setActive(t) {
    if (t === active) return; active = t;
    [].forEach.call(bar.querySelectorAll('.mtab-i'), function (el) {
      var on = t && el.dataset.k === t.key;
      el.classList.toggle('is-on', !!on);
      if (on && el.tagName === 'A') el.setAttribute('aria-current', 'true'); else el.removeAttribute('aria-current');
    });
  }
  function spy() {
    tick = false;
    if (locked || !mq.matches || !marks.length) return;
    var line = window.scrollY + window.innerHeight * 0.35, cur = marks[0].t;
    for (var i = 0; i < marks.length; i++) { if (marks[i].y <= line) cur = marks[i].t; else break; }
    if (window.scrollY + window.innerHeight >= D.documentElement.scrollHeight - 4) cur = marks[marks.length - 1].t;
    setActive(cur);
  }
  window.addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(spy); } }, { passive: true });
  if ('ResizeObserver' in window) new ResizeObserver(function () { measure(); }).observe(D.body); // images/fonts/language change the page height
  window.addEventListener('load', measure);
  var lastW = window.innerWidth;
  window.addEventListener('resize', function () { if (window.innerWidth !== lastW) { lastW = window.innerWidth; if (!mq.matches) close(false); measure(); } });
  D.addEventListener('ha:langchange', function () { labels(); measure(); });
  if (select) select.addEventListener('change', labels);
  labels(); measure();
})();

/* ---------------- Back-to-top button (all screen sizes): shows after ~1 screen of scrolling ---------------- */
(function () {
  var D = document, select = D.getElementById('lang-select');
  var calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var small = window.matchMedia ? window.matchMedia('(max-width: 1000px)') : { matches: false };
  var LABEL = { en: 'Back to top', de: 'Nach oben', pt: 'Voltar ao topo', es: 'Volver arriba', fr: 'Haut de page', it: 'Torna su',
    ru: 'Наверх', ko: '맨 위로', ja: 'トップへ戻る', ar: 'العودة إلى الأعلى', th: 'กลับขึ้นด้านบน', vi: 'Lên đầu trang', tr: 'Başa dön',
    nl: 'Naar boven', id: 'Kembali ke atas', he: 'חזרה למעלה', hi: 'ऊपर जाएँ' };
  var btn = D.createElement('button');
  btn.type = 'button'; btn.className = 'to-top'; btn.setAttribute('data-no-i18n', '');
  btn.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5.5M5.5 12 12 5.5 18.5 12"/></svg>';
  D.body.appendChild(btn);
  function label() {
    var l = (select && select.value) || D.documentElement.lang || 'en', t = LABEL[l] || LABEL.en;
    btn.setAttribute('aria-label', t); btn.title = t;
  }
  btn.addEventListener('click', function (e) {
    if (location.hash && history.replaceState) history.replaceState(null, '', location.pathname + location.search);
    var home = small.matches && D.querySelector('.mtab-i[data-k="top"]');
    if (home) home.click();                                   // mobile: same path as the Home tab (keeps the tab bar from flickering)
    else window.scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' });
    if (e.detail === 0) { var logo = D.querySelector('.header-logo'); if (logo) logo.focus({ preventScroll: true }); } // keyboard users land at the top too
  });
  var shown = false, tick = false;
  function update() {
    tick = false;
    var on = window.scrollY > window.innerHeight * 0.9;
    if (on !== shown) { shown = on; btn.classList.toggle('is-shown', on); }
  }
  window.addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(update); } }, { passive: true });
  D.addEventListener('ha:langchange', label);
  if (select) select.addEventListener('change', label);
  label(); update();
})();

/* ===== Mobile search: the top nav bar (and its search box) is hidden on <=1000px, so the same search form
   moves into the header, under the contact buttons. One form, one id, same suggestions; it moves back on desktop. ===== */
(function () {
  var form = document.querySelector('.search');
  var home = form && form.parentNode;
  var header = document.querySelector('.header-inner');
  if (!form || !home || !header || !window.matchMedia) return;
  var slot = document.createElement('div');
  slot.className = 'msearch';
  header.appendChild(slot);
  var small = window.matchMedia('(max-width: 1000px)');
  function place() {
    var target = small.matches ? slot : home;
    if (form.parentNode !== target) target.appendChild(form);
  }
  if (small.addEventListener) small.addEventListener('change', place); else small.addListener(place);
  place();
})();

/* Machinery & capability: bento photo groups — the arrows, arrow keys and a swipe move between groups; each photo
   opens the lightbox. Smooth turns: the neighbouring groups' photos are fetched ahead, a group is only swapped in once
   its photos are decoded, then the old group fades out while the new one's tiles fade up one after another. */
(function () {
  var g = document.querySelector('.cap-gallery');
  if (!g) return;
  var groups = [].slice.call(g.querySelectorAll('.cap-group'));
  var notes = [].slice.call(g.querySelectorAll('.cap-note'));
  var count = g.querySelector('.cap-count b');
  var n = groups.length, cur = 0, shown = 0, token = 0, timer = 0;
  if (n < 2) return;
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');

  function pad(k) { return (k < 10 ? '0' : '') + k; }
  function imgs(el) { return [].slice.call(el.querySelectorAll('img')); }
  function preload(i) {                          // hidden groups load once they are next in line
    [i - 1, i, i + 1].forEach(function (k) { imgs(groups[(k + n) % n]).forEach(function (im) { im.loading = 'eager'; }); });
  }
  function ready(el) {
    var all = imgs(el).map(function (im) {
      if (im.complete && im.naturalWidth) return im.decode ? im.decode().catch(function () {}) : Promise.resolve();
      return new Promise(function (r) { im.addEventListener('load', r, { once: true }); im.addEventListener('error', r, { once: true }); })
        .then(function () { return im.decode ? im.decode().catch(function () {}) : null; });
    });
    return Promise.race([Promise.all(all), new Promise(function (r) { setTimeout(r, 1200); })]);
  }
  function finish() {
    clearTimeout(timer);
    groups.forEach(function (el, k) { el.classList.remove('is-leaving', 'is-entering'); el.hidden = k !== shown; });
  }
  function swap(i) {
    if (i === shown) return;
    finish();
    var old = groups[shown], neu = groups[i];
    notes.forEach(function (p, k) { p.hidden = k !== i; p.classList.toggle('is-in', k === i && !reduce.matches); });
    shown = i;
    if (reduce.matches) { finish(); return; }
    old.classList.add('is-leaving');
    neu.hidden = false; void neu.offsetWidth; neu.classList.add('is-entering');
    timer = setTimeout(finish, 760);
  }
  function go(i) {
    i = (i + n) % n;
    if (i === cur) return;
    cur = i;
    if (count) count.textContent = pad(cur + 1);
    preload(i);
    var t = ++token;
    ready(groups[i]).then(function () { if (t === token) swap(i); });
  }

  g.querySelector('.cap-pg.prev').addEventListener('click', function () { go(cur - 1); });
  g.querySelector('.cap-pg.next').addEventListener('click', function () { go(cur + 1); });
  g.addEventListener('keydown', function (e) {
    if (document.body.classList.contains('lb-lock') || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
    var fwd = (e.key === 'ArrowRight') !== (getComputedStyle(g).direction === 'rtl');
    e.preventDefault(); go(cur + (fwd ? 1 : -1));
  });
  var box = g.querySelector('.cap-groups'), x0 = null, y0 = 0;
  box.addEventListener('touchstart', function (e) { if (e.touches.length === 1) { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; } }, { passive: true });
  box.addEventListener('touchend', function (e) {
    if (x0 === null) return;
    var p = e.changedTouches[0], dx = p.clientX - x0, dy = p.clientY - y0; x0 = null;
    if (Math.abs(dx) < 48 || Math.abs(dx) < Math.abs(dy) * 1.4) return;
    go(cur + ((dx < 0) !== (getComputedStyle(g).direction === 'rtl') ? 1 : -1));
  }, { passive: true });
  // start fetching the next and previous groups once the gallery is close to the screen
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { if (es[0].isIntersecting) { preload(0); io.disconnect(); } }, { rootMargin: '600px 0px' });
    io.observe(g);
  } else preload(0);
})();

/* ---------------- Links to the inner pages (<a data-page>) follow the chosen language (routes from tools/build.py) ---------------- */
(function () {
  var R = window.HA_ROUTES;
  if (!R) return;
  function apply() {
    var l = document.documentElement.lang || 'en';
    [].forEach.call(document.querySelectorAll('a[data-page]'), function (a) {
      var r = R[a.getAttribute('data-page')];
      if (r) a.setAttribute('href', (r[l] || r.en) + (a.getAttribute('data-q') || ''));   // data-q: a ?f= filter for list pages
    });
  }
  document.addEventListener('ha:langchange', apply);
  apply();
})();

/* ---------------- Section mini bar (scroll-spy): shows where you are, click/tap jumps to a section ---------------- */
(function () {
  var D = document, W = window, nav = D.querySelector('.spy');
  if (!nav) return;
  var list = nav.querySelector('.spy-list');
  var links = [].slice.call(nav.querySelectorAll('.spy-a'));
  var targets = links.map(function (a) { return D.getElementById(a.getAttribute('href').slice(1)); });
  var calm = W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var small = W.matchMedia ? W.matchMedia('(max-width: 1000px)') : { matches: false };
  var bar = D.querySelector('.navbar--home') || D.querySelector('.navbar');
  var now = D.createElement('span');
  now.className = 'spy-now'; now.setAttribute('aria-hidden', 'true');
  nav.appendChild(now);

  var cur = -1, shown = false, tick = false, lockUntil = 0, peekT = 0, lastY = W.scrollY, pending = -1, fixes = 0;

  function barBottom() {                       // bottom edge of the sticky menu bar while it is stuck (0 when hidden / not stuck)
    if (!bar || !bar.offsetHeight) return 0;
    var r = bar.getBoundingClientRect();
    return r.top <= 1 ? Math.max(0, r.bottom) : 0;
  }
  function head() { return barBottom() + (small.matches && shown ? list.offsetHeight : 0); }

  function setActive(i) {
    if (i === cur) return;
    if (cur >= 0) { links[cur].classList.remove('is-on'); links[cur].removeAttribute('aria-current'); }
    cur = i;
    var a = links[i];
    a.classList.add('is-on'); a.setAttribute('aria-current', 'true');
    now.textContent = a.querySelector('.spy-t').textContent;
    now.style.setProperty('--now-y', (a.offsetTop + a.offsetHeight / 2 + list.offsetTop) + 'px');
    if (small.matches) {                        // keep the current chip centred in the strip (scrolls only the strip, never the page)
      var lr = list.getBoundingClientRect(), ar = a.getBoundingClientRect();
      var dx = (ar.left + ar.width / 2) - (lr.left + lr.width / 2);
      if (Math.abs(dx) > 2) list.scrollBy({ left: dx, behavior: calm ? 'auto' : 'smooth' });
    }
  }

  function peek() {
    if (small.matches) return;
    nav.classList.add('is-peek');
    clearTimeout(peekT);
    peekT = setTimeout(function () { nav.classList.remove('is-peek'); }, 1300);
  }

  function update() {
    tick = false;
    var y = W.scrollY, vh = W.innerHeight;
    var on = y > vh * 0.6;
    if (on !== shown) { shown = on; nav.classList.toggle('is-shown', on); if (!on) nav.classList.remove('is-peek'); }
    if (small.matches) nav.style.setProperty('--spy-top', barBottom() + 'px');
    if (Date.now() < lockUntil) return;
    var line = head() + Math.min(vh * 0.32, 260), idx = 0;
    for (var i = 0; i < targets.length; i++) {
      if (targets[i] && targets[i].getBoundingClientRect().top <= line) idx = i;
    }
    if (y + vh >= D.documentElement.scrollHeight - 4) idx = targets.length - 1;   // bottom of the page = last item
    var was = cur;
    setActive(idx);
    if (shown && (Math.abs(y - lastY) > 2 || was !== cur)) peek();
    lastY = y;
  }

  function dest(i) {                          // page offset that puts section i just under the sticky bar (+ strip on phones)
    var t = targets[i];
    if (i === 0) return 0;
    var y = t.getBoundingClientRect().top + W.scrollY - (barBottom() || (bar && !small.matches ? bar.offsetHeight : 0)) - (small.matches ? list.offsetHeight + 6 : 10);
    return Math.max(0, Math.min(y, D.documentElement.scrollHeight - W.innerHeight));
  }
  // click = quick hop: when the section is far, jump straight to just short of it, then a short eased glide (own rAF tween:
  // the browser's smooth scroll got cancelled right after the jump). Images loading on the way can move the section,
  // so it re-aims up to twice before handing back to the spy. Wheel/touch/keys stop it at once.
  var anim = 0, gliding = false;
  function jump(y) { W.scrollTo({ top: y, behavior: 'instant' }); }
  function finish() { cancelAnimationFrame(anim); gliding = false; pending = -1; lockUntil = 0; requestAnimationFrame(update); }
  function glide(i) {
    var y0 = W.scrollY, to = dest(i), hop = Math.min(W.innerHeight * 0.3, 240);
    if (calm) { jump(to); finish(); return; }
    if (Math.abs(to - y0) > hop * 1.5) { y0 = to - (to > y0 ? hop : -hop); jump(y0); to = dest(i); }   // bar may change after the jump
    var d = to - y0, dur = Math.min(420, 200 + Math.abs(d) * 0.8), t0 = 0;
    gliding = true;
    anim = requestAnimationFrame(function step(now) {
      if (!t0) t0 = now;
      var p = Math.min(1, (now - t0) / dur);
      jump(y0 + d * (1 - Math.pow(1 - p, 3)));                            // ease-out cubic
      if (p < 1) { anim = requestAnimationFrame(step); return; }
      if (fixes < 2 && Math.abs(dest(i) - W.scrollY) > 4) { fixes++; glide(i); } else finish();
    });
  }
  function go(i) {
    cancelAnimationFrame(anim);
    setActive(i);
    lockUntil = Date.now() + 5000;                 // released by finish()
    pending = i; fixes = 0;
    glide(i);
  }
  links.forEach(function (a, i) {
    a.addEventListener('click', function (e) {
      if (!targets[i]) return;
      e.preventDefault();
      go(i);
    });
  });
  function takeOver() { if (gliding) finish(); }   // the user grabbed the page: stop right there
  W.addEventListener('wheel', takeOver, { passive: true });
  W.addEventListener('touchstart', takeOver, { passive: true });
  W.addEventListener('keydown', function (e) { if (/^(Arrow|Page|Home|End| )/.test(e.key)) takeOver(); });
  W.addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(update); } }, { passive: true });
  W.addEventListener('resize', function () { var i = cur; cur = -1; if (i >= 0) setActive(i); update(); });
  D.addEventListener('ha:langchange', function () { if (cur >= 0) { var i = cur; cur = -1; setActive(i); } });
  update();
})();
