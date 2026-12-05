"""Refresh the docs of the saint-kitts-and-nevis-law checkout in place (worktree must match main), for the December
2026 build (knfleet):
- README.md: the "What is in it now" paragraph, the "Most of the law" bullet and the OCR sentence (in place, no new
  sections);
- data/held.json: the earlier list, less what is now on main, merged with this build's held list (leg/held.json);
- tools/build-2026-12/: copies of the knfleet build scripts;
- REPRODUCE.md: a "Build of December 2026" section (replaced on each run).
    python -X utf8 kn_docs.py"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
W = Path.home() / 'Documents' / 'knfleet'
REPO = W / 'repo'


def git(*a):
    return subprocess.run(['git', '-C', str(REPO), *a], capture_output=True, text=True, encoding='utf-8').stdout


def main():
    files = git('ls-tree', '-r', '--name-only', 'main').split('\n')
    laws = sorted({m.group(0) for f in files if (m := re.match(r'laws/cap-[^/]+', f))})
    nlaws = sorted({m.group(0) for f in files if (m := re.match(r'nevis/laws/cap-[^/]+', f))})
    acts = sorted({m.group(0) for f in files if (m := re.match(r'acts/\d{4}/[^/]+', f))})
    nords = sorted({m.group(0) for f in files if (m := re.match(r'nevis/ordinances/\d{4}/[^/]+', f))})
    sros = sorted({m.group(0) for f in files if (m := re.match(r'statutory-rules-and-orders/\d{4}/[^/]+', f))})
    on_main = {x.strip() for x in git('log', '--format=%(trailers:key=Source,valueonly,separator=%x0A)', 'main').split('\n') if x.strip()}
    status = [x for x in git('log', '--format=%(trailers:key=Source-status,valueonly)', 'main').split('\n') if x.strip()]
    official = sum(1 for s in status if s.startswith('official copy'))
    secondary = sum(1 for s in status if s.startswith('secondary copy'))
    ocr_n = sum(1 for x in git('log', '--format=%(trailers:key=Text-source,valueonly)', 'main').split('\n') if x.startswith('OCR of the scanned'))
    total = len(laws) + len(nlaws) + len(acts) + len(nords) + len(sros)
    years = sorted({int(a.split('/')[1]) for a in acts})

    # held list
    old = json.loads((REPO / 'data' / 'held.json').read_text(encoding='utf-8'))
    new = json.loads((W / 'leg' / 'held.json').read_text(encoding='utf-8')) if (W / 'leg' / 'held.json').exists() else []
    seen, held = set(), []
    for h in new + old:
        if h['source'] in on_main or h['source'] in seen or h['reason'].startswith(('already in the record', 'duplicate copy')):
            continue
        seen.add(h['source'])
        held.append(h)
    (REPO / 'data' / 'held.json').write_text(json.dumps(held, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')

    rd = (REPO / 'README.md').read_text(encoding='utf-8')
    what = (f"**What is in it now:** the Saint Christopher and Nevis Constitution Order 1983 (SI 1983/881) as made, in two "
            f"parts (`constitution/`, `constitution-order/`); {len(laws)} chapters of the Laws of Saint Christopher and "
            f"Nevis, Revised Edition, under `laws/` and {len(nlaws)} Nevis Ordinance chapters under `nevis/laws/`, each "
            f"as at the day its title page gives; {len(acts)} Acts as passed under `acts/` ({years[0]} to {years[-1]}), "
            f"{len(nords)} Nevis Ordinances under `nevis/ordinances/` and {len(sros)} statutory rules and orders under "
            f"`statutory-rules-and-orders/`. {official} of these were taken from official copies published by bodies of "
            f"the Federation (the Financial Services Regulatory Commission's Law Library and its Nevis Branch, the Inland "
            f"Revenue Department, the Citizenship by Investment Unit, the Nevis Island Administration, the Ministry of "
            f"Finance and the Government's websites) and {secondary} from copies held by FAOLEX and WIPO Lex. "
            f"[STRUCTURE.md](STRUCTURE.md) gives the layout and the dating rules; [`data/held.json`](data/held.json) "
            f"lists the {len(held)} texts found but not taken, and why. No amendment made since 1983 is applied to the "
            f"Constitution.")
    rd = re.sub(r'\*\*What is in it now:\*\*.*', lambda m: what, rd, count=1)
    most = (f"- **Most of the law.** Only the {total} chapters and instruments published with a usable text and a known "
            f"day by the sources above are here; Acts that come into force on a day fixed by an order not in the record "
            f"are held back. The Attorney General's Chambers (lawcommission.gov.kn) publishes the laws of the Federation "
            f"under terms that forbid reuse, so nothing is taken from it, and copies elsewhere that repeat its \"no part "
            f"may be reproduced\" notice are not used. Case law is in a separate repository.")
    rd = re.sub(r'^- \*\*Most of the law\.\*\*.*$', lambda m: most, rd, count=1, flags=re.M)
    if ocr_n:
        rd = rd.replace("Everything else is the PDF's own text layer; Lexifina ran no OCR on it",
                        f"Everything else is the PDF's own text layer, except {ocr_n} instruments published only as page "
                        f"scans, which Lexifina read by OCR (each such commit says so in its `Text-source`)")
    (REPO / 'README.md').write_text(rd, encoding='utf-8')

    dst = REPO / 'tools' / 'build-2026-12'
    dst.mkdir(parents=True, exist_ok=True)
    for f in ['kn_fetch.py', 'kn_wpmedia.py', 'kn_acquire.py', 'kn_ia_merge.py', 'ia_worker.py', 'iaq.py', 'kn_ocr.py',
              'kn_build.py', 'kn_rebuild.py', 'kn_push.py', 'kn_docs.py', 'remeasure_kn.py', 'pymupdf.py']:
        if (HERE / f).exists():
            shutil.copy2(HERE / f, dst / f)

    rp = (REPO / 'REPRODUCE.md').read_text(encoding='utf-8')
    rp = re.sub(r'\n## Build of December 2026.*', '', rp, flags=re.S).rstrip('\n')
    rp += (
        "\n\n## Build of December 2026 (official copies, Internet Archive captures, OCR)\n\n"
        "Scripts in `tools/build-2026-12/` (knfleet). `kn_wpmedia.py` lists the PDF media of the Government's WordPress "
        "sites; `kn_acquire.py` reads the FSRC Law Library's category feeds and the Nevis FSRC pages and fetches the "
        "PDFs (one request in flight per host, a stop on any 403 or challenge page); `ia_worker.py` fetches Internet "
        "Archive captures (one request every 15 s) of official files no longer online and of FAOLEX copies, which "
        "`kn_ia_merge.py` turns into records (`Source-capture` names the capture). `kn_ocr.py` reads page scans, and "
        "text layers too noisy to use, with Tesseract (eng, 300 dpi); such commits carry `Text-source: OCR of the "
        "scanned pages by Lexifina ... not proofread`. `kn_build.py` plans one commit per instrument (dating as in "
        "STRUCTURE.md); `kn_rebuild.py` merges them with the existing history in order of the day each took effect "
        "and checks that every earlier file is unchanged; `kn_push.py` publishes the result in chunks after saving "
        "the previous main under `refs/backup/`.\n\n"
        "Correction: the commit of 27 November 2026 that added the LICENSE paragraph on the official copies also "
        "deleted, by mistake, the 92 instruments added that day (87 from the FSRC Law Library, 4 from the Nevis Island "
        "Administration, 1 from gov.kn). The December rebuild replays that commit with its LICENSE change only, so "
        "those instruments are back on main with their original commits.\n\n"
        "Nothing is taken from lawcommission.gov.kn: its terms of use forbid reproducing or reusing any part of the "
        "site. The Internet Archive's list of its files (names only) is used to measure how much of the law the "
        "repository holds (`remeasure_kn.py`).\n")
    (REPO / 'REPRODUCE.md').write_text(rp, encoding='utf-8')
    print(json.dumps(dict(laws=len(laws), nevis_laws=len(nlaws), acts=len(acts), nevis_ordinances=len(nords),
                          sros=len(sros), held=len(held), official=official, secondary=secondary, ocr=ocr_n)))


if __name__ == '__main__':
    main()
