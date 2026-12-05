"""Re-measure Saint Kitts and Nevis (knfleet, 2026-12-05). Updates world-law-ops
tools/readme-charts/generator/remeasured/saint-kitts-and-nevis.json in place (other fields kept).

Held: instrument folders on saint-kitts-and-nevis-law main under the primary-law folders the coverage measure counts:
laws/cap-* (Revised Edition chapters), nevis/laws/cap-* (Nevis Revised Edition chapters), acts/<year>/<NNN>-*
(Acts as passed), nevis/ordinances/<year>/<NNN>-* (Nevis Ordinances as passed). S.R.O.s are subsidiary and not counted.

Universe (a sourced lower bound):
  1. Revised Edition chapters of the Laws of Saint Christopher and Nevis: distinct chapter numbers (Cap. a.bb) seen in
     the Law Commission's published file names (Internet Archive CDX of lawcommission.gov.kn: 2009, 2017 and 2020
     editions, repealed list), the Revised Edition indices (2017, 2020) when fetched, and the chapters held;
  2. Nevis Revised Edition chapters (Cap. a.bb(N)), the same way;
  3. Acts of Parliament 1983-2026: for each year, the highest Act number seen (Law Commission annual-law file names,
     catalogue titles, Act citations 'Act No. N of YYYY' / 'Act N of YYYY' in the Revised Edition texts held or
     fetched, and the Acts held);
  4. Nevis Island Assembly Ordinances 1983-2026: the highest Ordinance number seen per year, the same way.
Lower bound: years with no Act seen count 0; chapters never named in any listing are not counted.
    python -X utf8 remeasure_kn.py [--dry]"""
from __future__ import annotations

import datetime as dt
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

W = Path.home() / 'Documents' / 'knfleet'
REPO = W / 'repo'
REC = Path('C:/Users/alany/Documents/world-law-ops/tools/readme-charts/generator/remeasured/saint-kitts-and-nevis.json')
Y0, Y1 = 1983, dt.date.today().year
MAXN = 70        # a higher Act number in one year is a misread (the most seen in any listed year is in the 50s)


def git(*a):
    return subprocess.run(['git', '-C', str(REPO), *a], capture_output=True, text=True, encoding='utf-8',
                          errors='replace').stdout


def pdf_texts() -> list[str]:
    """Text of every fetched PDF (cached in leg/text/<sha16>.txt) and every OCR output."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    out = []
    cache = W / 'leg' / 'text'
    cache.mkdir(parents=True, exist_ok=True)
    for f in glob.glob(str(W / 'leg' / 'pdf' / '*.pdf')) + glob.glob(str(W / 'ia' / 'files' / '**' / '*.pdf'), recursive=True):
        c = cache / (Path(f).stem + '.txt')
        if not c.exists():
            try:
                import pymupdf
                d = pymupdf.open(f)
                c.write_text('\n'.join(p.get_text() for p in d), encoding='utf-8')
            except Exception:
                c.write_text('', encoding='utf-8')
        out.append(c.read_text(encoding='utf-8', errors='replace'))
    for f in glob.glob(str(W / 'ocr' / '*.txt')):
        out.append(Path(f).read_text(encoding='utf-8', errors='replace'))
    return out


def main():
    sha = git('rev-parse', 'origin/main').strip() or git('rev-parse', 'main').strip()
    files = git('ls-tree', '-r', '--name-only', sha).split('\n')
    laws = {m.group(0) for f in files if (m := re.match(r'laws/cap-\d+-\d{2}-[^/]+', f))}
    nlaws = {m.group(0) for f in files if (m := re.match(r'nevis/laws/cap-\d+-\d{2}-[^/]+', f))}
    acts = {m.group(0) for f in files if (m := re.match(r'acts/\d{4}/\d{3}-[^/]+', f))}
    nords = {m.group(0) for f in files if (m := re.match(r'nevis/ordinances/\d{4}/\d{3}-[^/]+', f))}
    held = len(laws) + len(nlaws) + len(acts) + len(nords)

    capk, capn = set(), set()
    for d in laws:
        m = re.match(r'laws/cap-(\d+)-(\d{2})', d); capk.add(f'{int(m.group(1))}.{m.group(2)}')
    for d in nlaws:
        m = re.match(r'nevis/laws/cap-(\d+)-(\d{2})', d); capn.add(f'{int(m.group(1))}.{m.group(2)}')
    actmax: dict[int, int] = {}
    ordmax: dict[int, int] = {}

    def seen(tab, y, n):
        y, n = int(y), int(n)
        if Y0 <= y <= Y1 and 1 <= n <= MAXN:
            tab[y] = max(tab.get(y, 0), n)
    for d in acts:
        m = re.match(r'acts/(\d{4})/(\d{3})', d); seen(actmax, m.group(1), m.group(2))
    for d in nords:
        m = re.match(r'nevis/ordinances/(\d{4})/(\d{3})', d); seen(ordmax, m.group(1), m.group(2))

    # 1. Law Commission file names (CDX listings; names only, nothing is taken from the site)
    names = []
    for cdx in glob.glob(str(W / 'ia' / 'cdx' / '*lawcommission*.txt')):
        names += [l.split(' ')[0] for l in Path(cdx).read_text(encoding='utf-8', errors='replace').splitlines()]
    for u in names:
        u2 = re.sub(r'%2F', '/', u)
        for m in re.finditer(r'Ch-(\d{2})_(\d{2})(N?)\b', u2):
            (capn if m.group(3) else capk).add(f'{int(m.group(1))}.{m.group(2)}')
        m = re.search(r'Annual-Laws/(\d{4})/ACTs/Act-?(?:No-?)?(\d{1,2})\b', u2)
        if m:
            seen(actmax, m.group(1), m.group(2))
        m = re.search(r'Annual-Laws/(\d{4})/NEVIS[^/]*/(?:No|Ord)[-_.]*(\d{1,2})-of-(\d{4})', u2)
        if m:
            seen(ordmax, m.group(3), m.group(2))
        m = re.search(r'Revised-Ordinances-of-Nevis-\d{4}/Ord[-_.]*(\d{1,2})-of-(\d{4})', u2)
        if m:
            seen(ordmax, m.group(2), m.group(1))
    # 2. catalogue titles and texts
    titles = []
    for fp in glob.glob(str(W / 'leg' / 'fetched*.json')):
        try:
            titles += [r.get('title', '') for r in json.loads(Path(fp).read_text(encoding='utf-8')).values()]
        except Exception:
            pass
    texts = [git('grep', '-h', '-E', r'(Act|Ordinance|Ord\.|CAP\.|Cap\.|CHAPTER)', sha, '--', 'laws', 'nevis', 'acts')]
    texts += pdf_texts()
    for t in titles:
        m = re.search(r'\bAct\b.*?\bNo\.?\s*(\d{1,2})\s+of\s+(\d{4})', t) or re.search(r'^Act[- ](?:No\.?[- ]?)?(\d{1,2})[- ]of[- ](\d{4})', t)
        if m:
            seen(actmax, m.group(2), m.group(1))
    act_rx = re.compile(r'\bAct(?:s)?\s+(?:No\.?\s*)?(\d{1,2})\s+of\s+(\d{4})\b')
    ord_rx = re.compile(r'\b(?:Ordinance|Ord\.)\s+(?:No\.?\s*)?(\d{1,2})\s+of\s+(\d{4})\b')
    cap_rx = re.compile(r'\b(?:CHAPTER|Cap\.|CAP\.)\s*(\d{1,2})\.(\d{2})\s*(\(N\))?')
    for t in texts:
        for m in act_rx.finditer(t):
            seen(actmax, m.group(2), m.group(1))
        for m in ord_rx.finditer(t):
            seen(ordmax, m.group(2), m.group(1))
        for m in cap_rx.finditer(t):
            if 1 <= int(m.group(1)) <= 25:
                (capn if m.group(3) else capk).add(f'{int(m.group(1))}.{m.group(2)}')
    acts_u = sum(actmax.values())
    ords_u = sum(ordmax.values())
    universe = max(len(capk) + len(capn) + acts_u + ords_u, held)
    pct = round(100 * held / universe, 1)
    out = dict(main_sha=sha, held=held, held_laws=len(laws), held_nevis_laws=len(nlaws), held_acts=len(acts),
               held_nevis_ordinances=len(nords), chapters=len(capk), nevis_chapters=len(capn),
               acts_universe=acts_u, act_years=len(actmax), ordinances_universe=ords_u, universe=universe, pct=pct)
    (W / 'remeasure.json').write_text(json.dumps({**out, 'act_max_by_year': dict(sorted(actmax.items())),
                                                  'ordinance_max_by_year': dict(sorted(ordmax.items()))}, indent=1),
                                      encoding='utf-8')
    print(json.dumps(out))
    if '--dry' in sys.argv:
        return
    r = json.loads(REC.read_text(encoding='utf-8'))
    r.update({
        'remeasured_on': dt.date.today().isoformat(),
        'method': f'live fleet measure (knfleet), git tree count of saint-kitts-and-nevis-law main {sha[:10]}',
        'main_sha': sha,
        'held_acts': held,
        'held_by_type': {'revised_edition_chapters': len(laws), 'nevis_revised_chapters': len(nlaws),
                         'acts_as_passed': len(acts), 'nevis_ordinances_as_passed': len(nords)},
        'official_universe': universe,
        'universe_source': (f'Sourced lower bound (scripts/knfleet/remeasure_kn.py): {len(capk)} Revised Edition chapters of the '
                            f'Laws of Saint Christopher and Nevis and {len(capn)} Nevis Revised Edition chapters (distinct '
                            f'Cap. numbers in the Law Commission file listings archived by the Internet Archive, the '
                            f'Revised Edition indices and the chapters held), plus {acts_u} Acts of Parliament '
                            f'{Y0}-{Y1} (the highest Act number seen for each of {len(actmax)} years: Law Commission '
                            f'annual-law listings, catalogue titles, Act citations in Revised Edition texts), plus '
                            f'{ords_u} Nevis Ordinances (highest number per year seen). Replaces the 400 placeholder.'),
    })
    r.setdefault('scores', {})['national_primary_pct'] = pct
    r['estimated'] = [e for e in r.get('estimated', []) if e != 'national_primary_pct']
    notes = [n for n in r.get('notes', []) if not n.startswith('knfleet')]
    notes.append(f'knfleet {dt.date.today()}: {held} instruments held of a sourced universe of {universe} ({pct}%)')
    r['notes'] = notes
    REC.write_text(json.dumps(r, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
