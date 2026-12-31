#!/usr/bin/env python3
"""Homepage product catalog: one source for the product cards on index.html and the detail page (product.html).

  python3 tools/catalog.py

Writes
  index.html               the cards inside every <div class="product-grid" id="...-products">
  assets/js/catalog.js     window.HA_CATALOG, read by assets/js/product.js to render product.html?id=<id>
  product.html             the detail page shell: header, nav bar and footer copied from index.html (links pointed back to it)
  assets/i18n/vi.js        Vietnamese for every new card / detail-page string (one Object.assign line, replaced on rerun)

English is the source text (the homepage i18n works on English keys). Prices are not published (B2B, quoted per order),
so cards show "Contact for price" where a shop would show a price. Specs only state what is known: the product name,
the homepage copy, and for resin the data sheets in content/products-resin.json.
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = lambda s: html.escape(s or '', quote=True)  # noqa: E731

HEX = {'Green': '#0a9441', 'Blue': '#1257c9', 'Yellow': '#ffb800', 'Teal': '#00a19a', 'Orange': '#f26a00', 'Red': '#d52c32',
       'Black': '#1d1d1f', 'White': '#f4f4f4', 'Natural': '#efe9da', 'Transparent': '#e6f1f8'}   # rich tones, close to the site palette

# ---------------------------------------------------------------- categories
CATS = {
    'garden': {
        'label': 'Garden hoses', 'anchor': 'garden-hoses', 'badge': 'Private label',
        'gallery': [('assets/img/full/garden-card-1.webp', 'Flat garden hose in hexagon retail pack, private label'),
                    ('assets/img/full/garden-card-2.webp', '50 ft expandable burst-proof hose in hexagon clamshell, private label'),
                    ('assets/img/full/garden-card-3.webp', 'Garden hose spray nozzles in six color options')],
        'about': ['Garden hoses and spray nozzles made for retail programs in the USA, Canada and Japan: flat, expandable and accessory lines in the lengths and colors your market needs.',
                  'Every item can carry your brand: custom colors, printed logo, hang tags and retail packaging such as hexagon clamshells and gift boxes.'],
    },
    'construction': {
        'label': 'Construction tools', 'anchor': 'construction-tools', 'badge': 'Private label',
        'gallery': [('assets/img/full/construction-1.webp', 'Trowel display box with private-label handles'),
                    ('assets/img/full/construction-3.webp', 'Wall-mounted retail display for taping knives'),
                    ('assets/img/full/construction-4.webp', 'Putty knife retail display with your brand card')],
        'about': ['Drywall and finishing tools – taping knives, joint knives, trowels and mud pans – with molded handles made in our own factory.',
                  'Choose handle colors, blade sizes and your logo; we deliver them in retail displays or bulk export cartons.'],
    },
    'packaging': {
        'label': 'Packaging & household', 'anchor': 'packaging-household', 'badge': 'OEM · ODM',
        'gallery': [('assets/img/full/packaging-1.webp', 'Brown vacuum jug with your brand print'),
                    ('assets/img/full/packaging-2.webp', 'Light blue vacuum flask with your brand print'),
                    ('assets/img/full/packaging-3.webp', 'Cream vacuum flask with handle and brown cup lid')],
        'about': ['Crates, bins, buckets and household items injection molded in-house, from mold design to export packing.',
                  'Produce our existing designs in your colors and branding, or develop a new mold from your drawing or sample.'],
    },
    'automotive': {
        'label': 'Automotive & electronics', 'anchor': 'automotive-electronics', 'badge': 'Built to drawing',
        'gallery': [('assets/img/full/automotive-1.webp', 'Black injection-molded automotive bumper trim, upper'),
                    ('assets/img/full/automotive-2.webp', 'Automotive front bumper part with fog lamp opening'),
                    ('assets/img/full/automotive-3.webp', 'Molded display frame for electronics'),
                    ('assets/img/full/automotive-4.webp', 'Appliance control panel housing with LED light bar')],
        'about': ['Technical parts and housings molded to customer drawings: exterior trim, panels, light covers and electronics enclosures.',
                  'Machines from 90 to 1,400 tons, in-house mold making and documented quality plans for every part number.'],
    },
    'resin': {
        'label': 'Virgin plastic resin', 'anchor': 'plastic-resin', 'badge': 'Virgin resin',
        'gallery': [],
        'about': ['Virgin ABS, PP, HDPE and PC resin from established producers, supplied in original packaging.',
                  'Contact us for current prices and availability.'],
    },
}

# ---------------------------------------------------------------- products
# group: products sharing a group show each other as variant pills (size/type) or color dots (by='color')
GROUPS = {
    'flat-hose': 'size', 'exp-hose': 'size', 'nozzle': 'color', 'joint-flex': 'size', 'trowel': 'size', 'crate': 'color',
}


def P(pid, cat, n, name, chips, group=None, opt=None, color=None, specs=(), extra=None):
    return dict(id=pid, cat=cat, img=f'assets/img/products/p-{n}.webp', full=f'assets/img/full/p-{n}.webp', name=name,
                chips=list(chips), group=group, opt=opt, color=color, specs=list(specs), extra=extra or {})


PRODUCTS = [
    P('flat-hose-50', 'garden', 'garden-1', '50 ft Flat Garden Hose, Green', ['50 ft', 'Flat hose'], 'flat-hose', '50 ft', 'Green',
      [('Type', 'Flat garden hose'), ('Length', '50 ft (15 m)')]),
    P('flat-hose-25', 'garden', 'garden-2', '25 ft Flat Garden Hose, Blue', ['25 ft', 'Flat hose'], 'flat-hose', '25 ft', 'Blue',
      [('Type', 'Flat garden hose'), ('Length', '25 ft (7.5 m)')]),
    P('flat-hose-100', 'garden', 'garden-3', '100 ft Flat Garden Hose, Yellow', ['100 ft', 'Flat hose'], 'flat-hose', '100 ft', 'Yellow',
      [('Type', 'Flat garden hose'), ('Length', '100 ft (30 m)')]),
    P('exp-hose-50', 'garden', 'garden-4', '50 ft Expandable Garden Hose, Hexagon Pack', ['50 ft', 'Expandable', 'Hexagon pack'], 'exp-hose', '50 ft', None,
      [('Type', 'Expandable garden hose'), ('Length', '50 ft (15 m)'), ('Retail packaging', 'Hexagon clamshell')]),
    P('exp-hose-200', 'garden', 'garden-5', '200 ft Expandable Garden Hose, Gift Box', ['200 ft', 'Expandable', 'Gift box'], 'exp-hose', '200 ft', None,
      [('Type', 'Expandable garden hose'), ('Length', '200 ft (60 m)'), ('Retail packaging', 'Gift box')]),
    P('nozzle-green', 'garden', 'garden-6', 'Garden Hose Spray Nozzle, Green', ['Spray nozzle', 'Multi-pattern'], 'nozzle', 'Green', 'Green',
      [('Type', 'Hose spray nozzle')]),
    P('nozzle-teal', 'garden', 'garden-7', 'Garden Hose Spray Nozzle, Teal', ['Spray nozzle', 'Multi-pattern'], 'nozzle', 'Teal', 'Teal',
      [('Type', 'Hose spray nozzle')]),
    P('nozzle-orange', 'garden', 'garden-8', 'Garden Hose Spray Nozzle, Orange', ['Spray nozzle', 'Multi-pattern'], 'nozzle', 'Orange', 'Orange',
      [('Type', 'Hose spray nozzle')]),

    P('taping-knife-8', 'construction', 'constr-1', '8 in Stainless Taping Knife', ['8 in', 'Stainless blade'], None, None, None,
      [('Type', 'Taping knife'), ('Blade width', '8 in (200 mm)'), ('Blade', 'Stainless steel')]),
    P('joint-knife-4', 'construction', 'constr-2', '4 in Flexible Joint Knife', ['4 in', 'Flexible blade'], 'joint-flex', '4 in', None,
      [('Type', 'Joint knife'), ('Blade width', '4 in (100 mm)'), ('Blade', 'Flexible')]),
    P('joint-knife-5-red', 'construction', 'constr-3', '5 in Joint Knife, Red Soft Grip', ['5 in', 'Soft grip'], None, None, 'Red',
      [('Type', 'Joint knife'), ('Blade width', '5 in (125 mm)'), ('Handle', 'Soft grip')]),
    P('joint-knife-5', 'construction', 'constr-4', '5 in Flexible Joint Knife', ['5 in', 'Flexible blade'], 'joint-flex', '5 in', None,
      [('Type', 'Joint knife'), ('Blade width', '5 in (125 mm)'), ('Blade', 'Flexible')]),
    P('mud-pan', 'construction', 'constr-5', 'Stainless Steel Mud Pan', ['Stainless steel', 'Drywall'], None, None, None,
      [('Type', 'Mud pan'), ('Body', 'Stainless steel')]),
    P('trowel-long', 'construction', 'constr-6', 'Long-Blade Finishing Trowel', ['Long blade', 'Finishing'], 'trowel', 'Long blade', None,
      [('Type', 'Finishing trowel'), ('Blade', 'Long blade')]),
    P('trowel-drywall', 'construction', 'constr-7', 'Drywall Finishing Trowel', ['Drywall', 'Finishing'], 'trowel', 'Drywall', None,
      [('Type', 'Finishing trowel'), ('Use', 'Drywall finishing')]),
    P('trowel-soft', 'construction', 'constr-8', 'Finishing Trowel with Soft Grip', ['Soft grip', 'Finishing'], 'trowel', 'Soft grip', None,
      [('Type', 'Finishing trowel'), ('Handle', 'Soft grip')]),

    P('crate-yellow', 'packaging', 'pack-1', 'Stackable Plastic Crate, Yellow', ['Stackable', 'Crate'], 'crate', 'Yellow', 'Yellow',
      [('Type', 'Stackable crate')]),
    P('crate-blue', 'packaging', 'pack-2', 'Stackable Plastic Crate, Blue', ['Stackable', 'Crate'], 'crate', 'Blue', 'Blue',
      [('Type', 'Stackable crate')]),
    P('storage-tray', 'packaging', 'pack-3', 'Plastic Storage Tray, Blue', ['Tray', 'Storage'], None, None, 'Blue', [('Type', 'Storage tray')]),
    P('parts-bin', 'packaging', 'pack-4', 'Stackable Parts Bin', ['Stackable', 'Parts bin'], None, None, None, [('Type', 'Parts bin')]),
    P('paint-bucket', 'packaging', 'pack-5', 'Plastic Paint Bucket with Lid', ['Bucket', 'With lid'], None, None, None, [('Type', 'Paint bucket'), ('Lid', 'Included')]),
    P('laundry-hamper', 'packaging', 'pack-6', 'Laundry Hamper with Lid', ['Household', 'With lid'], None, None, None, [('Type', 'Laundry hamper'), ('Lid', 'Included')]),
    P('vacuum-flask', 'packaging', 'pack-7', 'Vacuum Flask', ['Household', 'Flask'], None, None, None, [('Type', 'Vacuum flask')]),
    P('baby-bathtub', 'packaging', 'pack-8', 'Baby Bathtub', ['Household', 'Baby care'], None, None, None, [('Type', 'Baby bathtub')]),

    P('auto-trim', 'automotive', 'auto-1', 'Automotive Exterior Trim', ['Automotive', 'Exterior'], None, None, None, [('Type', 'Exterior trim')]),
    P('auto-panel', 'automotive', 'auto-2', 'Vehicle Body Trim Panel', ['Automotive', 'Body panel'], None, None, None, [('Type', 'Body trim panel')]),
    P('control-housing', 'automotive', 'auto-3', 'Control Panel Housing with LED', ['Electronics', 'Housing'], None, None, None, [('Type', 'Control panel housing')]),
    P('display-frame', 'automotive', 'auto-4', 'Molded Display Frame', ['Electronics', 'Frame'], None, None, None, [('Type', 'Display frame')]),
    P('light-cover', 'automotive', 'auto-5', 'Round Light Cover', ['Lighting', 'Cover'], None, None, None, [('Type', 'Light cover')]),
    P('desk-lamp', 'automotive', 'auto-6', 'LED Desk Lamp', ['Lighting', 'Electronics'], None, None, None, [('Type', 'LED desk lamp')]),
    P('power-strip', 'automotive', 'auto-7', 'Power Strip Housing', ['Electronics', 'Housing'], None, None, None, [('Type', 'Power strip housing')]),
    P('robot-vacuum', 'automotive', 'auto-8', 'Robot Vacuum Housing', ['Appliance', 'Housing'], None, None, None, [('Type', 'Robot vacuum housing')]),
]

# resin: card order of the homepage, data from content/products-resin.json (old-site data sheets)
RESIN_ORDER = [('abs-gp22', 'ABS GP22', 'bfe0cf36ed24287a7135'), ('pp-bj300z', 'PP BJ300Z', 'z3622623373401_d7d1ea302f493eac2d74cbd15b93778b'),
               ('pp-k8009a', 'PP K8009A', 'z5446835592116_58ca4541a4f6a751a87b29619bf8a02b'), ('pp-105g', 'PP 105G', 'z3632835379540_702e69631a050366352e267e54f6e72d'),
               ('pp-640j', 'PP 640J', 'z4365491980078_5e472b400238f00a8ba8a0a77fbe114b'), ('pp-p700j', 'PP P700J', 'z4408268431069_7cc837707d9b2470a24eba12b010d190'),
               ('hdpe-m200056', 'HDPE M200056', 'z4831182473381_063e3f03950245fab9e84f2875ae541b'), ('pc-1003r', 'PC 1003R', 'z3829619254845_8d5648d40df213249e29a750ba1a2d8e'),
               ('pc-1100u', 'PC 1100U', 'z3474193734072_392233e7fe1c2fb02bdf7fcf8abe056d')]
RESIN = {r['slug']: r for r in json.load(open(os.path.join(ROOT, 'content', 'products-resin.json'), encoding='utf-8'))}
VI_EXTRA = {}   # English -> Vietnamese collected from the resin data sheets
for slug, model, img in RESIN_ORDER:
    r = RESIN[slug]
    specs = [(s['k']['en'], s['v']['en']) for s in r['specs']]
    for s in r['specs']:
        VI_EXTRA[s['k']['en']] = s['k']['vi']
        VI_EXTRA[s['v']['en']] = s['v']['vi']
    family = model.split()[0]
    sp = dict(specs)
    chips = [family]
    if sp.get('Producer'):
        chips.append(sp['Producer'].split(' (')[0])
    if sp.get('Melt flow index (MFI)'):
        chips.append('MFI ' + sp['Melt flow index (MFI)'])
    gallery = [i['src'] for i in r.get('images', [])[1:4]]
    p = dict(id=slug, cat='resin', img=f'https://hoaangroup.com/upload/images/{img}_thumb.jpg', full=f'https://hoaangroup.com/upload/images/{img}.jpg',
             name=model, chips=chips, group=None, opt=None, color=None, specs=specs, mono=True,
             extra={'summary': r['summary']['en'], 'highlights': [h['en'] for h in r.get('highlights', [])],
                    'applications': [a['en'] for a in r.get('applications', [])], 'gallery': gallery})
    VI_EXTRA[r['summary']['en']] = r['summary']['vi']
    for k in ('highlights', 'applications'):
        for h in r.get(k, []):
            VI_EXTRA[h['en']] = h['vi']
    PRODUCTS.append(p)

# extra photos of one product (gallery + description). Only photos that show this very item or its own retail display:
# the gallery of a product must never mix in other products of the category. No entry = the product's own photo only.
_NOZZLES = [('garden-card-3', 'Garden hose spray nozzles in six color options')]
_PUTTY = [('construction-4', 'Putty knife retail display with your brand card')]
PRODUCT_PHOTOS = {
    'flat-hose-50': [('garden-card-1', 'Flat garden hose in hexagon retail pack, private label')],
    'exp-hose-50': [('garden-card-2', '50 ft expandable burst-proof hose in hexagon clamshell, private label')],
    'nozzle-green': _NOZZLES, 'nozzle-teal': _NOZZLES, 'nozzle-orange': _NOZZLES,
    'taping-knife-8': [('construction-3', 'Wall-mounted retail display for taping knives')],
    'joint-knife-4': _PUTTY, 'joint-knife-5': _PUTTY, 'joint-knife-5-red': _PUTTY,
    'paint-bucket': [('construction-2', 'Private-label paint buckets stacked on a pallet')],
    'auto-trim': [('automotive-2', 'Automotive front bumper part with fog lamp opening')],
    'auto-panel': [('automotive-1', 'Black injection-molded automotive bumper trim, upper')],
    'control-housing': [('automotive-4', 'Appliance control panel housing with LED light bar')],
    'display-frame': [('automotive-3', 'Molded display frame for electronics')],
}
for p in PRODUCTS:
    if p['id'] in PRODUCT_PHOTOS:
        p['extra'] = dict(p['extra'], photos=[(f'assets/img/full/{n}.webp', cap) for n, cap in PRODUCT_PHOTOS[p['id']]])

# resin photos: the copies kept in this repo (content/images.json), never the old website's own files
_LOCAL = json.load(open(os.path.join(ROOT, 'content', 'images.json'), encoding='utf-8'))
for p in PRODUCTS:
    if p['cat'] == 'resin':
        p['img'], p['full'] = _LOCAL[p['img']]['full'], _LOCAL[p['full']]['full']
        p['extra']['gallery'] = [_LOCAL[u]['full'] for u in p['extra']['gallery']]

# rows every OEM product shares (all stated on the homepage)
OEM_SPECS = [('Service', 'OEM / ODM · private label'), ('Customization', 'Colors, logo and packaging'),
             ('Tooling', 'In-house mold design and fabrication'), ('Packing', 'Export packing'), ('Made in', 'Bac Ninh, Vietnam')]
for p in PRODUCTS:
    if p['cat'] == 'resin':
        continue
    rows = [('Product line', CATS[p['cat']]['label'])] + p['specs']
    if p['color']:
        rows.append(('Color', p['color']))
    p['specs'] = rows + OEM_SPECS

BY_ID = {p['id']: p for p in PRODUCTS}


def siblings(p):
    sib = [q for q in PRODUCTS if p['group'] and q['group'] == p['group']]
    num = lambda q: float(re.match(r'[\d.]+', q['opt']).group()) if re.match(r'[\d.]+', q['opt'] or '') else 0  # noqa: E731
    return sorted(sib, key=num) if all(num(q) for q in sib) else sib


# ---------------------------------------------------------------- card HTML (shared look with product.js: keep in step)
def card(p):
    url = f'product.html?id={p["id"]}'
    c = CATS[p['cat']]
    opts = ''
    sib = siblings(p)
    if sib and GROUPS[p['group']] == 'size':
        opts = '<ul class="tcard-opts">' + ''.join(
            f'<li><a href="product.html?id={q["id"]}"{" aria-current=" + chr(34) + "true" + chr(34) if q is p else ""}>{E(q["opt"])}</a></li>' for q in sib) + '</ul>'
    dots = ''
    if sib and GROUPS[p['group']] == 'color':
        dots = '<ul class="tcard-dots">' + ''.join(
            f'<li><a href="product.html?id={q["id"]}" style="--dot:{HEX[q["color"]]}" title="{E(q["color"])}" aria-label="{E(q["color"])}"{" aria-current=" + chr(34) + "true" + chr(34) if q is p else ""}></a></li>' for q in sib) + '</ul>'
    elif p['color']:
        dots = f'<ul class="tcard-dots"><li><span style="--dot:{HEX[p["color"]]}" title="{E(p["color"])}" aria-label="{E(p["color"])}" aria-current="true"></span></li></ul>'
    w, h = (261, 175) if p['cat'] == 'resin' else (400, 400)
    mono = ' data-no-i18n' if p.get('mono') else ''
    return (f'<article class="tcard">'
            f'<a class="tcard-media" href="{url}" tabindex="-1" aria-hidden="true"><img class="tcard-img" src="{E(p["img"])}" width="{w}" height="{h}" alt="{E(p["name"])}" loading="lazy"></a>'
            f'<div class="tcard-body">'
            f'<span class="tcard-badge">{E(c["badge"])}</span>'
            f'<h3 class="tcard-t"><a href="{url}"{mono}>{E(p["name"])}</a></h3>'
            f'{opts}{dots}'
            f'<p class="tcard-price">Contact for price</p>'
            f'<p class="tcard-sub">{E("Original packaging · TDS on request" if p["cat"] == "resin" else "Your colors, logo & packaging")}</p>'
            f'<div class="tcard-foot"><span class="tcard-cert"><svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="10"/><path d="m5.8 10.3 2.8 2.8 5.6-6"/></svg>SGS-verified factory</span>'
            f'<a class="tcard-q" href="mailto:partners@hoaangroup.com?subject={E(("Quote: " + p["name"]).replace(" ", "%20"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/></svg>Get a quote</a></div>'
            f'</div></article>')


GRID_IDS = {'garden': 'garden-products', 'construction': 'construction-products', 'packaging': 'packaging-products',
            'automotive': 'automotive-products', 'resin': 'resin-products'}


def write_index():
    path = os.path.join(ROOT, 'index.html')
    s = open(path, encoding='utf-8').read()
    for cat, gid in GRID_IDS.items():
        cards = '\n'.join('      ' + card(p) for p in PRODUCTS if p['cat'] == cat)
        pat = re.compile(r'(<div class="product-grid[^"]*" id="' + gid + r'"[^>]*>\n)(.*?)(\n\s*(?:<a class="resin-cta"|</div>\n(?:    <p class="cat-more">[^\n]*\n)?  </section>))', re.S)
        m = pat.search(s)
        if not m:
            raise SystemExit('grid not found: ' + gid)
        open_tag = re.sub(r' data-lightbox(="[^"]*")?', '', m.group(1))
        s = s[:m.start()] + open_tag + cards + m.group(3) + s[m.end():]
    open(path, 'w', encoding='utf-8').write(s)


def write_js():
    data = {'cats': {k: {kk: v[kk] for kk in ('label', 'anchor', 'badge', 'about')} for k, v in CATS.items()},
            'groups': GROUPS, 'hex': HEX, 'products': PRODUCTS}
    out = '/* generated by tools/catalog.py – edit the data there, then rerun */\nwindow.HA_CATALOG=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
    open(os.path.join(ROOT, 'assets', 'js', 'catalog.js'), 'w', encoding='utf-8').write(out)


def write_product_page():
    """product.html = index.html's head, header, nav bar and footer around an empty <main data-pdp> that product.js fills."""
    s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    top = s[:s.index('<main id="top">')]
    foot = s[s.index('<footer'):s.index('</footer>') + len('</footer>')]
    top = top.replace('<h1 class="company-name">', '<p class="company-name">', 1).replace('</h1>', '</p>', 1)  # the product name is the h1
    top = top.replace(' aria-current="true">Home</a>', '>Home</a>')
    ver = re.search(r'styles\.css\?v=([\w]+)', top).group(1)
    top = top.replace('</head>', f'<link rel="stylesheet" href="assets/css/product.css?v={ver}">\n</head>', 1)
    top = top.replace('<body>', '<body class="pdp-page" data-home="index.html">', 1)
    page = top + foot
    page = re.sub(r'href="#([\w-]+)"', r'href="index.html#\1"', page)
    tail = (f'\n<div class="lightbox" hidden></div>\n<script src="assets/js/catalog.js?v={ver}" defer></script>\n'
            f'<script src="assets/js/product.js?v={ver}" defer></script>\n<script src="assets/js/routes.js?v={ver}" defer></script>\n'
            f'<script src="assets/js/nav.js?v={ver}" defer></script>\n<script src="assets/js/search.js?v={ver}" defer></script>\n<script src="assets/js/main.js?v={ver}" defer></script>\n'
            f'<script src="assets/js/i18n.js?v={ver}" defer></script>\n</body>\n</html>\n')
    header_end = page.index('</nav>') + len('</nav>')
    page = page[:header_end] + '\n\n<main id="main-products" class="pdp" data-pdp></main>\n\n' + page[header_end:].lstrip('\n') + tail
    page = page.replace('<title>Hoa An Plastic | OEM &amp; ODM Plastic Manufacturing in Vietnam</title>', '<title>Product | Hoa An Plastic</title>')
    open(os.path.join(ROOT, 'product.html'), 'w', encoding='utf-8').write(page)


# ---------------------------------------------------------------- Vietnamese
VI = {
    # card
    'Private label': 'Nhãn riêng', 'OEM · ODM': 'OEM · ODM', 'Built to drawing': 'Theo bản vẽ', 'Virgin resin': 'Hạt nguyên sinh',
    'Contact for price': 'Liên hệ báo giá', 'Your colors, logo & packaging': 'Theo màu, logo & bao bì của bạn',
    'Original packaging · TDS on request': 'Bao bì gốc · có TDS theo yêu cầu',
    'SGS-verified factory': 'Nhà máy SGS xác minh', 'Get a quote': 'Báo giá',
    'Flat hose': 'Ống dẹt', 'Expandable': 'Co giãn', 'Hexagon pack': 'Hộp lục giác', 'Gift box': 'Hộp quà', 'Spray nozzle': 'Vòi phun',
    'Multi-pattern': 'Nhiều kiểu phun', 'Stainless blade': 'Lưỡi inox', 'Flexible blade': 'Lưỡi dẻo', 'Soft grip': 'Tay cầm mềm',
    'Stainless steel': 'Thép không gỉ', 'Drywall': 'Thạch cao', 'Long blade': 'Lưỡi dài', 'Finishing': 'Hoàn thiện', 'Stackable': 'Xếp chồng',
    'Crate': 'Thùng', 'Tray': 'Khay', 'Storage': 'Lưu trữ', 'Parts bin': 'Khay linh kiện', 'Bucket': 'Xô', 'With lid': 'Có nắp',
    'Household': 'Gia dụng', 'Flask': 'Phích', 'Baby care': 'Đồ cho bé', 'Automotive': 'Ô tô', 'Exterior': 'Ngoại thất', 'Body panel': 'Tấm thân xe',
    'Electronics': 'Điện tử', 'Housing': 'Vỏ', 'Frame': 'Khung', 'Lighting': 'Chiếu sáng', 'Cover': 'Nắp chụp', 'Appliance': 'Thiết bị gia dụng',
    'Green': 'Xanh lá', 'Blue': 'Xanh dương', 'Yellow': 'Vàng', 'Teal': 'Xanh ngọc', 'Orange': 'Cam', 'Red': 'Đỏ',
    # specs
    'Product line': 'Dòng sản phẩm', 'Type': 'Loại', 'Length': 'Chiều dài', 'Retail packaging': 'Bao bì bán lẻ', 'Hexagon clamshell': 'Vỉ lục giác',
    'Color': 'Màu sắc', 'Blade width': 'Bản lưỡi', 'Blade': 'Lưỡi', 'Handle': 'Tay cầm', 'Body': 'Thân', 'Use': 'Công dụng', 'Lid': 'Nắp',
    'Included': 'Kèm theo', 'Service': 'Dịch vụ', 'Customization': 'Tùy biến', 'Tooling': 'Khuôn mẫu', 'Packing': 'Đóng gói', 'Made in': 'Sản xuất tại',
    'OEM / ODM · private label': 'OEM / ODM · nhãn riêng', 'Colors, logo and packaging': 'Màu sắc, logo và bao bì',
    'In-house mold design and fabrication': 'Tự thiết kế và chế tạo khuôn', 'Export packing': 'Đóng gói xuất khẩu', 'Bac Ninh, Vietnam': 'Bắc Ninh, Việt Nam',
    'Flat garden hose': 'Ống tưới dẹt', 'Expandable garden hose': 'Ống tưới co giãn', 'Hose spray nozzle': 'Vòi phun tưới', 'Taping knife': 'Dao trét băng keo',
    'Joint knife': 'Dao trét mối nối', 'Flexible': 'Dẻo', 'Mud pan': 'Khay đựng bột trét', 'Finishing trowel': 'Bay hoàn thiện', 'Drywall finishing': 'Hoàn thiện thạch cao',
    'Stackable crate': 'Thùng xếp chồng', 'Storage tray': 'Khay lưu trữ', 'Paint bucket': 'Thùng sơn', 'Laundry hamper': 'Giỏ đựng đồ giặt', 'Vacuum flask': 'Phích giữ nhiệt',
    'Baby bathtub': 'Chậu tắm em bé', 'Exterior trim': 'Ốp ngoại thất', 'Body trim panel': 'Tấm ốp thân xe', 'Control panel housing': 'Vỏ bảng điều khiển',
    'Display frame': 'Khung màn hình', 'Light cover': 'Chụp đèn', 'LED desk lamp': 'Đèn bàn LED', 'Power strip housing': 'Vỏ ổ cắm điện', 'Robot vacuum housing': 'Vỏ robot hút bụi',
    '50 ft (15 m)': '50 ft (15 m)', 'Virgin plastic resin': 'Hạt nhựa nguyên sinh',
    # detail page
    'Product': 'Sản phẩm', 'Specifications': 'Thông số kỹ thuật', 'Full specifications': 'Xem chi tiết', 'Description': 'Mô tả',
    'Product information': 'Thông tin sản phẩm', 'Show more': 'Xem thêm', 'Show less': 'Thu gọn', 'Price': 'Giá',
    'Price depends on quantity, colors and packaging.': 'Giá phụ thuộc số lượng, màu sắc và bao bì.',
    'Price depends on grade, quantity and delivery.': 'Giá phụ thuộc mã hạt, số lượng và giao hàng.',
    'Choose a service': 'Chọn dịch vụ', 'OEM – this design, your brand': 'OEM – mẫu có sẵn, thương hiệu của bạn',
    'Your colors, logo and retail packaging on our existing mold.': 'Màu, logo và bao bì bán lẻ của bạn trên khuôn có sẵn.',
    'ODM – new mold from your drawing': 'ODM – khuôn mới theo bản vẽ', 'Recommended': 'Khuyên dùng',
    'Mold design, fabrication and trials in our own tool shop.': 'Thiết kế, chế tạo và thử khuôn tại xưởng khuôn của chúng tôi.',
    'Every order includes': 'Mỗi đơn hàng bao gồm',
    'Samples and trials before mass production': 'Mẫu và chạy thử trước khi sản xuất hàng loạt',
    'Product-specific quality plan, documented end to end': 'Kế hoạch chất lượng riêng cho từng sản phẩm, có hồ sơ đầy đủ',
    'Your colors, logo and packaging': 'Màu sắc, logo và bao bì theo yêu cầu', 'Export packing for container shipping': 'Đóng gói xuất khẩu, đóng container',
    'Ask for current prices and availability': 'Hỏi giá và tình trạng hàng hiện tại', 'Original producer packaging': 'Bao bì gốc của nhà sản xuất',
    'TDS / MSDS on request': 'Có TDS / MSDS theo yêu cầu', 'Delivery from Bac Ninh, Vietnam': 'Giao hàng từ Bắc Ninh, Việt Nam',
    'Request a Quote': 'Yêu cầu báo giá', 'Reply within one business day': 'Phản hồi trong 1 ngày làm việc', 'Chat on WhatsApp': 'Chat WhatsApp',
    'Talk to sales': 'Liên hệ kinh doanh', 'Mobile / WhatsApp / WeChat': 'Di động / WhatsApp / WeChat', 'Email': 'Email',
    'Factory': 'Nhà máy', 'View factory tour': 'Xem tham quan nhà máy',
    'Hoa An commits': 'Hòa An cam kết', 'In-house tooling: mold design and fabrication under one roof': 'Tự làm khuôn: thiết kế và chế tạo khuôn tại chỗ',
    'Factory verified by SGS Group': 'Nhà máy được SGS Group xác minh', 'One accountable team from mold to export packing': 'Một đội chịu trách nhiệm từ khuôn đến đóng gói xuất khẩu',
    'Quote reply within one business day': 'Phản hồi báo giá trong 1 ngày làm việc',
    'How an OEM order works': 'Quy trình đặt hàng OEM', 'Send drawing, sample or photo': 'Gửi bản vẽ, mẫu hoặc ảnh', 'Quote and DFM review': 'Báo giá và đánh giá DFM',
    'Mold and samples': 'Làm khuôn và mẫu', 'Mass production and QC': 'Sản xuất hàng loạt và QC', 'Export packing and shipping': 'Đóng gói và xuất hàng',
    'More in this range': 'Sản phẩm cùng nhóm', 'View all': 'Xem tất cả', 'Previous image': 'Ảnh trước', 'Next image': 'Ảnh tiếp theo',
    'Product not found': 'Không tìm thấy sản phẩm', 'Back to products': 'Quay lại sản phẩm', 'Highlights': 'Ưu điểm nổi bật', 'Applications': 'Ứng dụng',
    'Size': 'Kích thước', 'Variant': 'Phiên bản', 'Model': 'Mã', 'Share': 'Chia sẻ', 'Link copied': 'Đã sao chép liên kết',
    'OEM & ODM plastic injection molding · In-house tooling · Bac Ninh, Vietnam': 'Ép nhựa OEM & ODM · Chế tạo khuôn tại xưởng · Bắc Ninh, Việt Nam',
    'HOA AN IMPORT EXPORT JOINT STOCK COMPANY': 'CÔNG TY CỔ PHẦN XUẤT NHẬP KHẨU HÒA AN', 'Language': 'Ngôn ngữ',
}
VI_ABOUT = {
    'Garden hoses and spray nozzles made for retail programs in the USA, Canada and Japan: flat, expandable and accessory lines in the lengths and colors your market needs.':
        'Ống tưới và vòi phun sản xuất cho các chương trình bán lẻ tại Mỹ, Canada và Nhật Bản: ống dẹt, ống co giãn và phụ kiện theo chiều dài, màu sắc thị trường của bạn cần.',
    'Every item can carry your brand: custom colors, printed logo, hang tags and retail packaging such as hexagon clamshells and gift boxes.':
        'Mỗi sản phẩm đều có thể mang thương hiệu của bạn: màu riêng, in logo, thẻ treo và bao bì bán lẻ như vỉ lục giác, hộp quà.',
    'Drywall and finishing tools – taping knives, joint knives, trowels and mud pans – with molded handles made in our own factory.':
        'Dụng cụ thạch cao và hoàn thiện – dao trét, bay, khay bột trét – với tay cầm nhựa ép tại nhà máy của chúng tôi.',
    'Choose handle colors, blade sizes and your logo; we deliver them in retail displays or bulk export cartons.':
        'Chọn màu tay cầm, bản lưỡi và logo; chúng tôi giao hàng kèm kệ trưng bày bán lẻ hoặc thùng carton xuất khẩu.',
    'Crates, bins, buckets and household items injection molded in-house, from mold design to export packing.':
        'Thùng, khay, xô và đồ gia dụng ép phun tại nhà máy, từ thiết kế khuôn đến đóng gói xuất khẩu.',
    'Produce our existing designs in your colors and branding, or develop a new mold from your drawing or sample.':
        'Sản xuất mẫu có sẵn theo màu và thương hiệu của bạn, hoặc phát triển khuôn mới theo bản vẽ hay mẫu thực.',
    'Technical parts and housings molded to customer drawings: exterior trim, panels, light covers and electronics enclosures.':
        'Chi tiết kỹ thuật và vỏ sản phẩm ép theo bản vẽ khách hàng: ốp ngoại thất, tấm ốp, chụp đèn và vỏ thiết bị điện tử.',
    'Machines from 90 to 1,400 tons, in-house mold making and documented quality plans for every part number.':
        'Máy ép từ 90 đến 1.400 tấn, tự làm khuôn và kế hoạch chất lượng có hồ sơ cho từng mã chi tiết.',
    'Virgin ABS, PP, HDPE and PC resin from established producers, supplied in original packaging.':
        'Hạt nhựa nguyên sinh ABS, PP, HDPE và PC từ các nhà sản xuất uy tín, giao trong bao bì gốc.',
    'Contact us for current prices and availability.': 'Liên hệ để nhận giá và tình trạng hàng hiện tại.',
}


def write_vi():
    path = os.path.join(ROOT, 'assets', 'i18n', 'vi.js')
    s = open(path, encoding='utf-8').read()
    marker = '/*catalog*/'
    s = '\n'.join(l for l in s.split('\n') if not l.startswith(marker)).rstrip('\n') + '\n'
    d = {}
    d.update(VI_EXTRA)
    d.update(VI)
    d.update(VI_ABOUT)
    d = {k: v for k, v in d.items() if k and v and k != v}
    s += marker + 'Object.assign(window.HA_I18N["vi"],' + json.dumps(d, ensure_ascii=False) + ');\n'
    open(path, 'w', encoding='utf-8').write(s)


if __name__ == '__main__':
    write_index()
    write_js()
    write_product_page()
    write_vi()
    print(f'{len(PRODUCTS)} products written')
