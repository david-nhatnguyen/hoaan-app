# Hoa An Plastic — Minisite

Static one-page minisite for **Hoa An Import Export JSC** (OEM & ODM plastic injection molding, Bac Ninh, Vietnam).
Plain HTML/CSS/JS — no build step, no dependencies.

## Structure

```
index.html            the whole page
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

## Updating assets

CSS/JS/i18n URLs carry a cache-busting `?v=YYYYMMDDx` query in `index.html`.
After editing them, bump that value (all occurrences) so browsers fetch the new files.
When replacing an image, keep the same file name or update its reference in `index.html` / `styles.css`.
