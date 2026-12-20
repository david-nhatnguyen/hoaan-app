#!/usr/bin/env python3
"""Download every old-site image referenced in content/*.json, make optimised local copies, record them in content/images.json.

  python3 tools/fetch_images.py [cache_dir]

full  : longest side <= 1400 px     thumb : longest side <= 560 px
JPEG stays JPEG (quality 80), PNG stays PNG (keeps transparent cut-outs). Uses macOS `sips`. Re-running skips done files.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, 'content')
OUT = os.path.join(ROOT, 'assets', 'img', 'site')
CACHE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, '.img-cache')
os.makedirs(OUT, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)


def urls():
    found = []
    for f in sorted(os.listdir(CONTENT)):
        if f.endswith('.json') and f != 'images.json':
            s = open(os.path.join(CONTENT, f), encoding='utf-8').read()
            for u in re.findall(r'"src":\s*"(https://hoaangroup\.com/[^"]+)"', s):
                if u not in found:
                    found.append(u)
    return found


def local_name(u):
    base = os.path.basename(urllib.parse.urlparse(u).path)
    stem, ext = os.path.splitext(base)
    ext = ext.lower()
    if ext == '.jpeg':
        ext = '.jpg'
    slug = re.sub(r'[^a-z0-9]+', '-', stem.lower().encode('ascii', 'ignore').decode()).strip('-')[:60] or 'img'
    return f'{slug}-{hashlib.md5(u.encode()).hexdigest()[:6]}', ext


def dims(path):
    out = subprocess.run(['sips', '-g', 'pixelWidth', '-g', 'pixelHeight', path], capture_output=True, text=True).stdout
    w = re.search(r'pixelWidth: (\d+)', out)
    h = re.search(r'pixelHeight: (\d+)', out)
    return (int(w.group(1)), int(h.group(1))) if w and h else (0, 0)


def make(src, dst, maxside, fmt):
    args = ['sips', '-Z', str(maxside), '-s', 'format', fmt]
    if fmt == 'jpeg':
        args += ['-s', 'formatOptions', '80']
    subprocess.run(args + [src, '--out', dst], capture_output=True)


def main():
    mp = os.path.join(CONTENT, 'images.json')
    done = json.load(open(mp, encoding='utf-8')) if os.path.exists(mp) else {}
    todo = [u for u in urls() if u not in done]
    print(len(todo), 'to fetch')
    for i, u in enumerate(todo):
        name, ext = local_name(u)
        raw = os.path.join(CACHE, name + ext)
        if not os.path.exists(raw):
            p = urllib.parse.urlparse(u)
            enc = p._replace(path=urllib.parse.quote(p.path)).geturl()
            r = subprocess.run(['curl', '-sfL', '--max-time', '60', '-o', raw, enc])
            if r.returncode != 0 or not os.path.exists(raw):
                print('  ! failed', u)
                continue
        w, h = dims(raw)
        if not w:
            print('  ! not an image', u)
            continue
        fmt, oext = ('png', '.png') if ext == '.png' else ('jpeg', '.jpg')
        full = os.path.join(OUT, name + oext)
        thumb = os.path.join(OUT, name + '-t' + oext)
        make(raw, full, min(1400, max(w, h)), fmt)
        make(raw, thumb, min(560, max(w, h)), fmt)
        fw, fh = dims(full)
        tw, th = dims(thumb)
        done[u] = {'full': os.path.relpath(full, ROOT), 'thumb': os.path.relpath(thumb, ROOT), 'w': fw, 'h': fh, 'tw': tw, 'th': th}
        if i % 20 == 0:
            print(f'  {i + 1}/{len(todo)}')
            json.dump(done, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(done, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('images.json:', len(done))


if __name__ == '__main__':
    main()
