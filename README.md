# Hoa An Plastic — Minisite

Static one-page minisite for **Hoa An Import Export JSC** (OEM & ODM plastic injection molding, Bac Ninh, Vietnam).
Plain HTML/CSS/JS — no build step, no dependencies.

## Structure

```
index.html            the whole page
product.html          product detail page (product.html?id=<id>), rendered by assets/js/product.js
assets/css/styles.css styles
assets/js/main.js     banners, lightbox, search, language dropdown
assets/js/i18n.js     16-language switcher (loads assets/i18n/<lang>.js on demand)
assets/i18n/*.js      translation dictionaries
assets/img/           all images (webp/png); assets/img/full/ = lightbox originals
assets/video/         factory aerial tour
assets/fonts/         local fonts
vercel.json           cache headers for Vercel
```

## Run locally

```bash
python3 -m http.server 8080
```

Then open http://localhost:8080 (add `?lang=vi`, `?lang=de`, … to preview a language).

## Deploy on Vercel

1. Import this repository in Vercel.
2. Framework preset: **Other**. Build command: *none*. Output directory: `./` (project root).
3. Deploy. Every push to `main` redeploys.

## Product cards and detail pages

The product cards on the homepage, `assets/js/catalog.js` and the `product.html` shell are generated from the data in
`tools/catalog.py` (resin specs come from `content/products-resin.json`). Edit the data there, then run:

```bash
python3 tools/catalog.py
```

Rerun it after changing the homepage header, nav bar or footer too, so `product.html` picks them up.

## Updating assets

CSS/JS/i18n URLs carry a cache-busting `?v=YYYYMMDDx` query in `index.html`.
After editing them, bump that value (all occurrences) so browsers fetch the new files.
When replacing an image, keep the same file name or update its reference in `index.html` / `styles.css`.
