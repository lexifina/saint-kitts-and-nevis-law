"""Date-ordered rebuild of saint-kitts-and-nevis-law: the existing history on main (every commit replayed with its own
author, committer, dates, message and file changes) merged with the rows kn_build.py plans, all in order of author
date. Written by git fast-import to refs/heads/rebuild in the local clone; main is not touched.

    python -X utf8 kn_rebuild.py [--dry]

Existing instruments win: a planned Act or S.R.O. whose number and year are already on main, or a Revised Edition
chapter already held as at the same day, is held as a duplicate. A Revised Edition chapter already held as at another
day keeps the existing folder, so its versions form one file history. Checks after the import: every old file at the
old tip is identical in the rebuilt tip; author dates never go backwards; none is in the future; no merges.
Writes ~/Documents/knfleet/rebuild.json (counts, tip) and leg/held.json (what kn_build held, with reasons)."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kn_build as B  # noqa: E402

W = Path.home() / 'Documents' / 'knfleet'
REPO = W / 'repo'
EMAIL = 'saint-kitts-and-nevis-law@lexifina.com'
# bec55b2 (27 Nov 2026) was meant to add the LICENSE paragraph on the official copies, but was committed from a stale
# index and also deleted the 1,707 files of the 92 instruments added that day (87 FSRC Law Library, 4 Nevis Island
# Administration, 1 gov.kn). The rebuild replays it with its LICENSE change only, restoring those instruments.
ACCIDENTAL_DELETES = {'bec55b28202110370fb9a2f568a3237b338413ce'}


def git(*a: str, inp: bytes | None = None) -> str:
    r = subprocess.run(['git', '-C', str(REPO), *a], input=inp, capture_output=True)
    if r.returncode:
        raise RuntimeError(f'git {a[0]}: {r.stderr.decode()[-400:]}')
    return r.stdout.decode('utf-8', 'replace')


def existing(base: str) -> list[dict]:
    out = []
    for sha in git('rev-list', '--reverse', base).split():
        meta = git('log', '-1', '--format=%an%x00%ae%x00%ad%x00%cn%x00%ce%x00%cd', '--date=raw', sha).rstrip('\n').split('\x00')
        msg = git('log', '-1', '--format=%B', sha).rstrip('\n') + '\n'
        raw = subprocess.run(['git', '-C', str(REPO), 'diff-tree', '--root', '-r', '--no-renames', '-z', '--no-commit-id', sha],
                             capture_output=True).stdout.decode('utf-8', 'replace').split('\x00')
        ch, i = [], 0
        while i < len(raw) - 1:
            head = raw[i]
            if not head.startswith(':'):
                i += 1
                continue
            _, mode_new, _, blob_new, status = head[1:].split(' ')
            path = raw[i + 1]
            if status.startswith('D') and sha in ACCIDENTAL_DELETES:
                pass   # replayed without its accidental deletions (see ACCIDENTAL_DELETES)
            else:
                ch.append(('D', path) if status.startswith('D') else ('M', mode_new, blob_new, path))
            i += 2
        out.append(dict(sha=sha, an=meta[0], ae=meta[1], ad=meta[2], cn=meta[3], ce=meta[4], cd=meta[5], msg=msg,
                        changes=ch, ts=int(meta[2].split()[0])))
    return out


def keys_on_main(base: str) -> tuple[dict, dict]:
    """(enactment key -> folder) and (cap -> folder, set of as-at days) for instruments already on main."""
    files = git('ls-tree', '-r', '--name-only', base).split('\n')
    for sha in ACCIDENTAL_DELETES:
        try:
            git('merge-base', '--is-ancestor', sha, base)
        except RuntimeError:
            continue
        files += git('ls-tree', '-r', '--name-only', sha + '^').split('\n')
    acts, caps = {}, {}
    for f in files:
        m = re.match(r'(acts|statutory-rules-and-orders|nevis/ordinances)/(\d{4})/(\d{3})-[^/]+', f)
        if m:
            kind = {'acts': 'act', 'statutory-rules-and-orders': 'sro', 'nevis/ordinances': 'ordinance'}[m.group(1)]
            acts[(kind, int(m.group(3)), int(m.group(2)))] = m.group(0)
        m = re.match(r'(nevis/laws|laws)/cap-(\d+)-(\d{2})-[^/]+', f)
        if m:
            caps[(m.group(1) == 'nevis/laws', f'{int(m.group(2))}.{m.group(3)}')] = m.group(0)
    days = {}
    for line in git('log', '--format=%x00%(trailers:key=In-force,valueonly,separator=)', '--name-only', base).split('\x00'):
        ls = [x for x in line.split('\n') if x.strip()]
        if not ls:
            continue
        for f in ls[1:]:
            m = re.match(r'(nevis/laws|laws)/cap-(\d+)-(\d{2})-[^/]+', f)
            if m:
                days.setdefault((m.group(1) == 'nevis/laws', f'{int(m.group(2))}.{m.group(3)}'), set()).add(ls[0].strip())
    return acts, {k: (v, days.get(k, set())) for k, v in caps.items()}


def row_key(r: dict):
    f = r['folder']
    m = re.match(r'(acts|statutory-rules-and-orders|nevis/ordinances)/(\d{4})/(\d{3})-', f)
    if m:
        return ('enact', ({'acts': 'act', 'statutory-rules-and-orders': 'sro', 'nevis/ordinances': 'ordinance'}[m.group(1)],
                          int(m.group(3)), int(m.group(2))))
    m = re.match(r'(nevis/laws|laws)/cap-(\d+)-(\d{2})-', f)
    if m:
        return ('cap', (m.group(1) == 'nevis/laws', f'{int(m.group(2))}.{m.group(3)}'))
    return ('other', f)


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    base = git('rev-parse', 'main').strip()
    have = B.done_sources(str(REPO))
    idx = B.load_index()
    rows = B.plan(have, idx)
    acts, caps = keys_on_main(base)
    keep = []
    for r in rows:
        kind, k = row_key(r)
        src = dict(r['trailers']).get('Source', '')
        if kind == 'enact' and k in acts:
            B.HELD.append((src, r['subject'], f'already in the record ({acts[k]}, from another copy): duplicate'))
            continue
        if kind == 'cap' and k in caps:
            folder, days = caps[k]
            if r['date'].isoformat() in days:
                B.HELD.append((src, r['subject'], f'already in the record as at {r["date"]} ({folder}): duplicate'))
                continue
            r['folder'] = folder
        keep.append(r)
    rows = keep
    B.json.dump(sorted(B.OCR_WANTED), open(W / 'leg' / 'ocr-wanted.json', 'w', encoding='utf-8'))
    B.json.dump([dict(source=h[0], title=h[1], reason=h[2]) for h in B.HELD],
                open(W / 'leg' / 'held.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    old = existing(base)
    items = [(c['ts'], 0, i, c) for i, c in enumerate(old)]
    for i, r in enumerate(sorted(rows, key=lambda r: (r['date'], r['folder']))):
        ts = int(B.git_when(r['date'], i).split()[0])
        items.append((ts, 1, i, r))
    # existing commits keep their relative order; a new row goes after existing commits of the same second
    items.sort(key=lambda x: (x[0], x[1], x[2]))
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    print(f'old {len(old)} new {len(rows)} held {len(B.HELD)}')
    if '--dry' in sys.argv:
        for r in sorted(rows, key=lambda r: r['date']):
            print(r['date'], r['folder'], len(r['files']), r['subject'][:80])
        return
    p = subprocess.Popen(['git', '-C', str(REPO), 'fast-import', '--quiet', '--done', '--force'], stdin=subprocess.PIPE)
    w = p.stdin

    def data(b: bytes) -> None:
        w.write(f'data {len(b)}\n'.encode())
        w.write(b)
        w.write(b'\n')
    w.write(b'reset refs/heads/rebuild\n\n')
    last = 0
    dirty = set()   # instrument folders a new row has written: an old commit touching one rewrites it whole
    for n, (ts, new, i, x) in enumerate(items):
        if ts > now:
            raise SystemExit(f'future date in {x}')
        if ts < last:
            raise SystemExit('dates go backwards')
        last = ts
        w.write(b'commit refs/heads/rebuild\n')
        if not new:
            w.write(f"author {x['an']} <{x['ae']}> {x['ad']}\ncommitter {x['cn']} <{x['ce']}> {x['cd']}\n".encode('utf-8'))
            data(x['msg'].encode('utf-8'))
            redo = sorted({d for d in dirty for c in x['changes'] if c[-1].startswith(d + '/')})
            for d in redo:
                w.write(f'D {d}\n'.encode('utf-8'))
                for l in git('ls-tree', '-r', x['sha'], '--', d).splitlines():
                    meta, path = l.split('\t', 1)
                    mode, _, blob = meta.split(' ')
                    w.write(f'M {mode} {blob} {path}\n'.encode('utf-8'))
            for c in x['changes']:
                if any(c[-1].startswith(d + '/') for d in redo):
                    continue
                if c[0] == 'D':
                    w.write(f'D {c[1]}\n'.encode('utf-8'))
                else:
                    w.write(f'M {c[1]} {c[2]} {c[3]}\n'.encode('utf-8'))
        else:
            when = B.git_when(x['date'], i)
            msg = x['subject'] + '\n\n' + '\n'.join(x['lines']) + '\n\n' + f"Kind: {x['kind']}\n" + \
                ''.join(f'{k}: {v}\n' for k, v in x['trailers'])
            w.write(f"author {x['author']} <{x['email']}> {when}\ncommitter Lexifina <{EMAIL}> {when}\n".encode('utf-8'))
            data(msg.encode('utf-8'))
            w.write(f"D {x['folder']}\n".encode('utf-8'))
            dirty.add(x['folder'])
            for name, txt in x['files']:
                w.write(f"M 100644 inline {x['folder']}/{name}\n".encode('utf-8'))
                data((txt.strip() + '\n').encode('utf-8'))
        w.write(b'\n')
    w.write(b'done\n')
    w.close()
    rc = p.wait()
    if rc:
        raise SystemExit(f'fast-import rc {rc}')
    tip = git('rev-parse', 'rebuild').strip()
    # checks: old files identical at the tip (unless a new row rewrote that folder on purpose: never, by construction)
    old_tree = dict(l.split('\t', 1)[::-1] for l in git('ls-tree', '-r', base).splitlines())
    new_tree = dict(l.split('\t', 1)[::-1] for l in git('ls-tree', '-r', tip).splitlines())
    newer = {r['folder'] for r in rows}
    changed = [f for f, v in old_tree.items() if new_tree.get(f) != v and not any(f.startswith(d + '/') for d in newer)]
    count = int(git('rev-list', '--count', tip).strip())
    merges = git('rev-list', '--merges', tip).split()
    res = dict(base=base, tip=tip, old=len(old), new=len(rows), commits=count, held=len(B.HELD),
               old_files_changed=changed[:20], n_old_files_changed=len(changed), merges=len(merges))
    (W / 'rebuild.json').write_text(json.dumps(res, indent=1), encoding='utf-8')
    print(json.dumps(res))
    if changed or merges or count != len(old) + len(rows):
        raise SystemExit('CHECK FAILED')


if __name__ == '__main__':
    main()
