"""knfleet Internet Archive worker: one request in flight, at least 15 s apart (the IA pace shared with other fleets).

Jobs are lines appended to ~/Documents/knfleet/ia/jobs.jsonl; each is done once (ia/done.txt keyed by 'id'):
  {"id": "...", "cdx": {cdx query params}, "out": "ia/cdx/<name>.txt"}       CDX listing (text lines)
  {"id": "...", "get": "<original url>", "ts": "<timestamp>", "out": "ia/files/<name>"}   an id_ capture (raw bytes)
Idle: re-reads the queue every 60 s. STOP or ia/STOP file ends it. 429/connection refusals back off 5 min.

    python -X utf8 ia_worker.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

W = Path.home() / 'Documents' / 'knfleet'
IA = W / 'ia'
JOBS, DONE, LOG = IA / 'jobs.jsonl', IA / 'done.txt', IA / 'worker.log'
UA = 'lexifina-law-archive/1.0 (non-commercial public law archive; one request every 15 s)'
PACE = 15.0
_last = [0.0]


def log(m: str) -> None:
    with LOG.open('a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')


def fetch(url: str, timeout: int = 300, tries: int = 5) -> tuple[int, bytes]:
    for attempt in range(tries):
        wait = PACE - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410):
                return e.code, b''
            log(f'http {e.code} {url[:160]}; backoff')
            time.sleep(300 if e.code == 429 else 60 * (attempt + 1))
        except Exception as e:  # noqa: BLE001
            log(f'err {type(e).__name__} {str(e)[:100]} {url[:160]}; backoff')
            time.sleep(300 if ('10061' in str(e) or 'refused' in str(e).lower()) else 45 * (attempt + 1))
    return 0, b''


def stopped() -> bool:
    return (W / 'STOP').exists() or (IA / 'STOP').exists()


def run_job(j: dict) -> bool:
    out = W / j['out']
    out.parent.mkdir(parents=True, exist_ok=True)
    if 'cdx' in j:
        q = dict(j['cdx'])
        q.setdefault('fl', 'original,timestamp,statuscode,mimetype,length')
        filters = q.pop('filter', [])
        url = 'https://web.archive.org/cdx/search/cdx?' + urllib.parse.urlencode(q)
        for f in (filters if isinstance(filters, list) else [filters]):
            url += '&' + urllib.parse.urlencode({'filter': f})
        code, b = fetch(url, timeout=600, tries=2)
        if code != 200:
            log(f'cdx fail {code} {j["id"]}')
            return True   # marked done; knfleet re-queues failed listings by hand (cdx fail lines in worker.log)
        out.write_bytes(b)
        log(f'cdx ok {j["id"]} {len(b.splitlines())} rows')
        return True
    if 'raw' in j:   # an archive.org URL as is (advancedsearch, metadata, download)
        code, b = fetch(j['raw'], timeout=600)
        if code != 200:
            log(f'raw fail {code} {j["id"]}')
            return code in (404, 403, 410)
        out.write_bytes(b)
        log(f'raw ok {j["id"]} {len(b)}')
        return True
    url = f'https://web.archive.org/web/{j["ts"]}id_/{j["get"]}'
    code, b = fetch(url)
    if code != 200 or not b:
        out.with_suffix(out.suffix + '.miss').write_text(f'{code} {url}\n')
        log(f'get miss {code} {j["id"]}')
        return code in (404, 403, 410) or code == 200
    if b[:2] == b'\x1f\x8b':
        import gzip
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    out.write_bytes(b)
    log(f'get ok {j["id"]} {len(b)}')
    return True


def main() -> None:
    IA.mkdir(parents=True, exist_ok=True)
    log('worker start')
    while not stopped():
        done = set(DONE.read_text(encoding='utf-8').split('\n')) if DONE.exists() else set()
        jobs = []
        if JOBS.exists():
            for line in JOBS.read_text(encoding='utf-8').splitlines():
                try:
                    j = json.loads(line)
                except ValueError:
                    continue
                if j['id'] not in done:
                    jobs.append(j)
        # CDX listings first, then captures in queue order (priority field lower first)
        jobs.sort(key=lambda j: (j.get('prio', 5), 0 if 'cdx' in j else 1))
        if not jobs:
            if '--exit-when-empty' in sys.argv:
                break
            time.sleep(60)
            continue
        for j in jobs[:3]:
            if stopped():
                break
            ok = run_job(j)
            if ok:
                with DONE.open('a', encoding='utf-8') as f:
                    f.write(j['id'] + '\n')
    log('worker stop')


if __name__ == '__main__':
    main()
