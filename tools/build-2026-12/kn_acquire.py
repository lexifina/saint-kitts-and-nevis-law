"""knfleet live acquisition from official Saint Kitts and Nevis sites that serve plain HTML/PDF (no login, no
challenge). Never contacts lawcommission.gov.kn (its terms of use forbid reuse).

    python -X utf8 kn_acquire.py catalogue     # build leg/catalogue-live.json
    python -X utf8 kn_acquire.py fetch         # fetch PDFs into leg/pdf, records in leg/fetched.json
    python -X utf8 kn_acquire.py               # both

Sources: FSRC Law Library (www.fsrc.kn, Joomla DOCman RSS per category); Nevis FSRC regulatory-framework pages;
WordPress media listings (kn_wpmedia.py) of www.sknird.com (Inland Revenue), www.sknis.gov.kn, mof.gov.kn,
ciu.gov.kn, www.gov.kn, nia.gov.kn, filtered to titles that look like legal instruments. Bills are listed (the
builder holds them as Bills). Records in fetched.json follow tools/build-2026-11/acquire.py (status, file, sha256,
pages, chars, producer)."""
from __future__ import annotations

import hashlib
import html as H
import json
import re
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kn_fetch as F  # noqa: E402

LEG = F.W / 'leg'
PD = LEG / 'pdf'
CAT = LEG / 'catalogue-live.json'
GOT = LEG / 'fetched.json'
LEGAL = re.compile(r'\b(act|acts|regulations?|regs|order|orders|ordinance|ord|rules|bill|sro|s r o|code|proclamation|'
                   r'constitution|ch|chapter|cap|amendment|amend|law|laws|notice|resolution|by laws?|bye laws?)\b', re.I)
NOT_LAW = re.compile(r'(?i)\b(form|application|newsletter|report|guidance|guidelines?|statistics|brochure|advisory|'
                     r'press|budget address|speech|presentation|faq|list update|sdn|ofac|treasury cracks|checklist|'
                     r'questionnaire|template|policy|strategy|handbook|manual|notice to|public notice|vacanc|tender)\b')
BODIES = {
    'www.fsrc.kn': 'Financial Services Regulatory Commission Law Library',
    'www.nevisfsrc.com': 'Financial Services Regulatory Commission, Nevis Branch',
    'www.sknird.com': 'Inland Revenue Department of Saint Christopher and Nevis',
    'www.sknis.gov.kn': 'Saint Kitts and Nevis Information Service',
    'mof.gov.kn': 'Ministry of Finance of Saint Christopher and Nevis',
    'ciu.gov.kn': 'Citizenship by Investment Unit',
    'www.gov.kn': 'Government of Saint Kitts and Nevis',
    'nia.gov.kn': 'Nevis Island Administration',
}
FSRC_CATS = ['anti-money-laundering', 'anti-proliferation-financing', 'anti-terrorism', 'companies', 'credit-unions',
             'designated-non-financial-businesses-and-professions-dnfbps',
             'escrow-business-for-citizenship-by-investment', 'exchange-of-information', 'financial-services',
             'foundations', 'gaming', 'insurance-businesses', 'limited-partnerships', 'merchant-shipping',
             'money-service-business', 'non-government-organisations', 'trusts', 'virtual-assets']
NEVIS_PAGES = ['regulatory-framework/supervision/', 'regulatory-framework/international-cooperation/',
               'regulatory-framework/anti-money-laundering-anti-terrorism-regime/', 'regulatory-framework/',
               'regulatory-framework/legislation/', 'aml-cft-2019/', 'aml-cft-2023/', 'aml-cft-cpf-2022/',
               'aml-cft-cpf-2024/', 'aml-cft-cpf-2026/', 'fatca/']


def clean(s: str) -> str:
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def catalogue() -> list[dict]:
    cat, seen = [], set()

    def add(url, title, host, page, **kw):
        k = url.split('#')[0]
        if k in seen:
            return
        seen.add(k)
        cat.append(dict(url=k, title=title, source=BODIES.get(host, host), host=host, page=page, official=True, **kw))

    for c in FSRC_CATS:
        page = f'https://www.fsrc.kn/law-library/{c}'
        st, b, _ = F.get(page + '?format=rss&limit=0')
        if st != 200:
            F.log(f'fsrc rss {c}: HTTP {st}')
            continue
        for it in re.findall(r'<item>(.*?)</item>', b.decode('utf8', 'replace'), re.S):
            t = re.search(r'<title>(.*?)</title>', it, re.S)
            u = re.search(r'<enclosure url="([^"]+)"', it)
            if t and u:
                title = clean(t.group(1))
                if NOT_LAW.search(title):
                    continue
                add(H.unescape(u.group(1)), title, 'www.fsrc.kn', page)
    for p in NEVIS_PAGES:
        page = 'https://www.nevisfsrc.com/' + p
        st, b, _ = F.get(page)
        if st != 200:
            continue
        s = b.decode('utf8', 'replace')
        pairs = re.findall(r'href="([^"]+\.pdf)"[^>]*>(.*?)</a>', s, re.S | re.I)
        for enc, txt in re.findall(r'href="[^"]*tnc_pvfw=([A-Za-z0-9+/=]+)[^"]*"[^>]*>(.*?)</a>', s, re.S):
            import base64
            try:
                q = base64.b64decode(enc + '=' * (-len(enc) % 4)).decode('utf8', 'replace')
            except Exception:
                continue
            m = re.match(r'file=([^&]+)', q)
            if m:
                pairs.append((urllib.parse.unquote(m.group(1)), txt))
        for href, txt in pairs:
            u = urllib.parse.urljoin(page, H.unescape(href))
            title = clean(txt) or urllib.parse.unquote(u.rsplit('/', 1)[-1])
            fn = urllib.parse.unquote(u.rsplit('/', 1)[-1]).replace('-', ' ').replace('_', ' ')
            if NOT_LAW.search(title + ' ' + fn) or not LEGAL.search(title + ' ' + fn):
                continue
            add(u, title if len(title) > 6 else fn[:-4], 'www.nevisfsrc.com', page)
    for f in sorted((F.W / 'wpmedia').glob('*.json')):
        host = f.stem
        for x in json.loads(f.read_text(encoding='utf-8')):
            title = clean(x['title'])
            fn = urllib.parse.unquote(x['url'].rsplit('/', 1)[-1])
            hay = (title + ' ' + x['slug'] + ' ' + fn).replace('-', ' ').replace('_', ' ')
            if NOT_LAW.search(hay) or not LEGAL.search(hay):
                continue
            add(x['url'], title, host, f'https://{host}/' + (f'?p={x["post"]}' if x.get('post') else ''),
                listed=x['date'][:10])
    F.jsave(CAT, cat)
    F.log(f'catalogue-live {len(cat)} items')
    print('catalogue', len(cat))
    return cat


def fetch_one(c: dict, got: dict) -> None:
    key = c['url']
    if key in got and got[key].get('status') == 200:
        return
    st, b, fu = F.get(c['url'], timeout=300)
    rec = dict(c, status=st)
    if st == 200 and b[:5] == b'%PDF-':
        h = hashlib.sha256(b).hexdigest()
        fn = PD / (h[:16] + '.pdf')
        PD.mkdir(parents=True, exist_ok=True)
        fn.write_bytes(b)
        try:
            import pymupdf
            d = pymupdf.open(str(fn))
            rec.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d),
                       producer=d.metadata.get('producer'), author=d.metadata.get('author'))
        except Exception:
            rec.update(pages=0, chars=-1)
        rec.update(file='leg/pdf/' + h[:16] + '.pdf', sha256=h)
    elif st == 200:
        rec['status'] = 'not-pdf'
    got[key] = rec


def fetch(cat: list[dict]) -> None:
    got = F.jload(GOT, {})
    todo = [c for c in cat if not (c['url'] in got and got[c['url']].get('status') == 200)]
    by_host: dict[str, list] = {}
    for c in todo:
        by_host.setdefault(c['host'], []).append(c)

    def run(host):
        for i, c in enumerate(by_host[host]):
            if F.stopped():
                return
            fetch_one(c, got)
            if i % 10 == 9:
                F.jsave(GOT, got)
            r = got[c['url']]
            F.log(f"pdf {host} {r['status']} {r.get('pages')}p {r.get('chars')}ch {c['title'][:70]}")

    with ThreadPoolExecutor(len(by_host) or 1) as ex:
        list(ex.map(run, list(by_host)))
    F.jsave(GOT, got)
    print('fetched', sum(1 for r in got.values() if r.get('status') == 200), 'of', len(got))


def inspect(path: Path = GOT) -> None:
    """Fill pages/chars/producer for records whose PDF could not be read (chars -1)."""
    import pymupdf
    got = F.jload(path, {})
    n = 0
    for r in got.values():
        if r.get('file') and (r.get('chars') in (None, -1) or not r.get('pages')):
            try:
                d = pymupdf.open(str(F.W / r['file']))
                r.update(pages=d.page_count, chars=sum(len(p.get_text().strip()) for p in d),
                         producer=d.metadata.get('producer'), author=d.metadata.get('author'))
                n += 1
            except Exception as e:  # noqa: BLE001
                F.log(f'inspect fail {r["file"]} {e}')
    F.jsave(path, got)
    print('inspected', n)


def main() -> None:
    a = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if a == 'inspect':
        inspect(Path(sys.argv[2]) if len(sys.argv) > 2 else GOT)
        return
    cat = catalogue() if a in ('catalogue', 'all') else F.jload(CAT, [])
    if a in ('fetch', 'all'):
        fetch(cat)


if __name__ == '__main__':
    main()
