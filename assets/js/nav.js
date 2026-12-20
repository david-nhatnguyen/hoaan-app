/* Hoa An Plastic — main menu, shared by the homepage, inner pages and product.html.
   Desktop: panels open on hover/focus (CSS); the chevron buttons toggle them for touch and keyboard.
   On phones a burger opens the menu as a sheet (homepage and inner pages alike). */
(function () {
  'use strict';
  var D = document, root = D.documentElement;
  var burger = D.querySelector('.nav-burger'), menu = D.getElementById('site-menu');
  function closeAll(except) {
    [].forEach.call(D.querySelectorAll('.has-dd.is-open'), function (li) {
      if (li !== except) { li.classList.remove('is-open'); li.querySelector('.dd-btn').setAttribute('aria-expanded', 'false'); }
    });
    // panels also open on :focus-within, so drop focus from a closed item (the chevron keeps it after a click)
    var f = D.activeElement, own = f && f.closest && f.closest('.has-dd');
    if (own && own !== except && f.blur) f.blur();
  }
  [].forEach.call(D.querySelectorAll('.dd-btn'), function (b) {
    b.addEventListener('click', function (ev) {
      ev.stopPropagation();
      var li = b.closest('li'), open = !li.classList.contains('is-open');
      closeAll(li);
      li.classList.toggle('is-open', open);
      b.setAttribute('aria-expanded', String(open));
      if (!open) b.blur();
    });
  });
  D.addEventListener('click', function (ev) { if (!ev.target.closest('.has-dd')) closeAll(); });
  // a click on a link inside a panel closes it (same-page #anchors on the homepage do not reload the page)
  [].forEach.call(D.querySelectorAll('.dd a'), function (a) {
    a.addEventListener('click', function () { closeAll(); if (a.blur) a.blur(); if (burger && burger.getAttribute('aria-expanded') === 'true') toggleMenu(false); });
  });
  D.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape') return;
    closeAll();
    if (burger && burger.getAttribute('aria-expanded') === 'true') toggleMenu(false);
  });
  function toggleMenu(open) {
    // the bar is sticky: bring it to the top of the screen first so the whole sheet below it is visible
    var bar = burger.closest('.navbar');
    if (open && bar && bar.getBoundingClientRect().top > 1) window.scrollBy({ top: bar.getBoundingClientRect().top, behavior: 'instant' });
    burger.setAttribute('aria-expanded', String(open));
    root.classList.toggle('menu-open', open);
    burger.innerHTML = open
      ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>'
      : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
  }
  if (burger && menu) burger.addEventListener('click', function () { toggleMenu(burger.getAttribute('aria-expanded') !== 'true'); });

  /* Desktop bar: long languages (vi, de, pt, es, ru, tr, id…) can make the menu wider than the screen.
     Step down to a tighter bar (nav-fit-1, then nav-fit-2: smaller labels, narrower search) only while it overflows. */
  var nav = D.querySelector('.navbar--site'), inner = nav && nav.querySelector('.navbar-inner');
  var wide = window.matchMedia ? window.matchMedia('(min-width: 1001px)') : { matches: true };
  function fitBar() {
    if (!inner) return;
    nav.classList.remove('nav-fit-1', 'nav-fit-2');
    if (!wide.matches) return;
    var over = function () { return inner.scrollWidth > inner.clientWidth + 1; };
    if (over()) nav.classList.add('nav-fit-1');
    if (over()) nav.classList.add('nav-fit-2');
  }
  var fitRaf = 0;
  function refitBar() { cancelAnimationFrame(fitRaf); fitRaf = requestAnimationFrame(fitBar); }
  fitBar();
  window.addEventListener('resize', refitBar);
  // at once (new labels are in place), and again right after the other listeners (main.js relabels the language pill)
  D.addEventListener('ha:langchange', function () { fitBar(); setTimeout(fitBar, 0); });
  if (D.fonts && D.fonts.ready) D.fonts.ready.then(refitBar);
  // the language pill / search change width after a language switch: re-check whenever the bar's parts resize
  if (inner && window.ResizeObserver) {
    var ro = new ResizeObserver(refitBar);
    [].forEach.call(inner.querySelectorAll(':scope > *, .nav-links > li, .nav-tools > *'), function (c) { ro.observe(c); });
  }
})();
