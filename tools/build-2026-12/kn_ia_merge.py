"""Turn Internet Archive captures (ia/files/index.jsonl, fetched by ia_worker.py) into builder records in
leg/fetched-ia.json (same fields as kn_acquire.py, plus ia_ts). Captures of lawcommission.gov.kn are never used as
text (its terms of use forbid reuse); they serve the measure only.

    python -X utf8 kn_ia_merge.py"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kn_fetch as F  # noqa: E402

OUT = F.W / 'leg' / 'fetched-ia.json'
BODIES = {
    'fsrc.kn': ('Financial Services Regulatory Commission Law Library', 'https://www.fsrc.kn/law-library', True),
    'nevisfsrc.com': ('Financial Services Regulatory Commission, Nevis Branch', 'https://www.nevisfsrc.com/', True),
    'nia.gov.kn': ('Nevis Island Administration', 'https://www.nia.gov.kn/', True),
    'gov.kn': ('Government of Saint Kitts and Nevis website', 'https://www.gov.kn/', True),
    'sknis.gov.kn': ('Saint Kitts and Nevis Information Service', 'https://www.sknis.gov.kn/', True),
    'mof.gov.kn': ('Ministry of Finance of Saint Christopher and Nevis', 'https://mof.gov.kn/', True),
    'sknird.com': ('Inland Revenue Department of Saint Christopher and Nevis', 'https://www.sknird.com/', True),
    'ciu.gov.kn': ('Citizenship by Investment Unit', 'https://ciu.gov.kn/', True),
    'faolex.fao.org': ('FAOLEX', None, False),
    'wipo.int': ('WIPO Lex', None, False),
    'unodc.org': ('UNODC SHERLOC', None, False),
    'oas.org': ('OAS', None, False),
    'ilo.org': ('ILO NATLEX', None, False),
}


ECOLEX = F.jload(F.W / 'leg' / 'ecolex.json', {})   # FAOLEX file stem (stk12345) -> ECOLEX title and record page


def body(url: str):
    h = urllib.parse.urlparse(url).netloc.lower().split(':')[0]
    h = re.sub(r'^www\.', '', h)
    for k, v in BODIES.items():
        if h == k or h.endswith('.' + k):
            return v
    return None


def main() -> None:
    import pymupdf
    got = F.jload(OUT, {})
    idx = F.W / 'ia' / 'files' / 'index.jsonl'
    n = 0
    for line in idx.read_text(encoding='utf-8').splitlines() if idx.exists() else []:
        try:
            x = json.loads(line)
        except ValueError:
            continue
        url = x['url']
        if 'lawcommission.gov.kn' in url or url in got:
            continue
        b = body(url)
        f = F.W / x['file']
        if not b or not f.exists():
            continue
        data = f.read_bytes()
        if data[:5] != b'%PDF-':
            continue
        name, page, official = b
        fn = urllib.parse.unquote(url.split('?')[0].rstrip('/').rsplit('/', 1)[-1])
        if fn == 'file':
            fn = urllib.parse.unquote(url.split('?')[0].rstrip('/').rsplit('/', 2)[-2])
            fn = re.sub(r'^\d+-', '', fn)
        title = re.sub(r'\s+', ' ', re.sub(r'\.pdf$', '', fn, flags=re.I).replace('-', ' ').replace('_', ' ')).strip()
        eco = ECOLEX.get(re.sub(r'\.pdf$', '', fn, flags=re.I).lower())
        if eco:
            title, page = eco['title'], eco['page']
        rec = dict(url=url, title=title, source=name, host=urllib.parse.urlparse(url).netloc, page=page or url,
                   official=official, ia_ts=x['ts'], status=200, file=x['file'].replace('\\', '/'),
                   sha256=hashlib.sha256(data).hexdigest())
        try:
            d = pymupdf.open(str(f))
            rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d),
                       producer=d.metadata.get('producer'), author=d.metadata.get('author'))
        except Exception:
            rec.update(pages=0, chars=-1)
        got[url] = rec
        n += 1
    F.jsave(OUT, got)
    print('ia records', len(got), 'new', n)


if __name__ == '__main__':
    main()
