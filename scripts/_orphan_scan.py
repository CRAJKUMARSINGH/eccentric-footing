import re
from pathlib import Path

ROOT = Path('.')
SKIP_DIRS = {'.git','node_modules','dist','__pycache__','_archive','.venv','venv',
             'struds.egg-info','examples','output','auto-struct-pack','site','docs',
             'fixtures','design-projects/rajat-villa/input','ATTACHED ASSETS','CODE-JUNCTION','design-projects/rajat-villa/jinalaya/ocr',
             'struds-design-automation/examples','design-projects/rajat-villa/jinly'}

def skipped(s):
    s = s.replace(chr(92), '/')
    return any(s == d or s.startswith(d + '/') for d in SKIP_DIRS)

pyfiles = [p for p in ROOT.rglob('*.py') if not skipped(str(p))]
print('py files scanned:', len(pyfiles))

corpus = []
for p in ROOT.rglob('*'):
    if p.is_dir() or skipped(str(p)):
        continue
    if p.suffix.lower() in ('.png','.jpg','.jpeg','.pdf','.dxf','.std','.bld','.fds','.cds',
                            '.db','.zip','.ico','.woff','.woff2','.ttf','.pyc','.log','.err','.bak'):
        continue
    try:
        if p.stat().st_size > 2_000_000:
            continue
        corpus.append(p)
    except OSError:
        pass

texts = {}
for p in corpus:
    try:
        texts[p] = p.read_text(encoding='utf-8', errors='replace')
    except Exception:
        pass

def stem_refs(stem, selfpath):
    pat = re.compile(r'(?<![\w.])' + re.escape(stem) + r'(?![\w])')
    hits = []
    for p, t in texts.items():
        if p == selfpath:
            continue
        if pat.search(t):
            hits.append(str(p).replace(chr(92), '/'))
    return hits

rows = []
for p in sorted(pyfiles):
    stem = p.stem
    hits = stem_refs(stem, p)
    rows.append((str(p).replace(chr(92), '/'), stem, len(hits), hits[:8]))

zero = [r for r in rows if r[2] == 0]
print('\n=== ZERO inbound references: %d ===' % len(zero))
for s, stem, n, h in zero:
    print(' ', s)

one = [r for r in rows if r[2] == 1]
print('\n=== referenced exactly once: %d ===' % len(one))
for s, stem, n, h in one:
    print(' ', s, '<-', h[0])
