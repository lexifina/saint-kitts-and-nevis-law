"""knfleet live fetcher: one request in flight per host, at least 1.5 s apart; back off on 429/5xx; a 403 or a
challenge page (Cloudflare, CAPTCHA) stops that host for the run and is logged. Standard library only.

    import kn_fetch; st, body, final_url = kn_fetch.get(url)
"""
from __future__ import annotations

import hashlib
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

W = Path.home() / 'Documents' / 'knfleet'
LOG = W / 'logs' / 'fetch.log'
UA = 'Mozilla/5.0 (compatible; lexifina-law-archive; non-commercial public law archive)'
PACE = 1.5
STOPPED: set[str] = set()
_last: dict[str, float] = {}
_locks: dict[str, threading.Lock] = {}
_glock = threading.Lock()
CHALLENGE = re.compile(rb'(?i)just a moment\.\.\.|cf-chl|cf-challenge|captcha|attention required! \| cloudflare')
_ctx = ssl.create_default_context()
_lax = ssl._create_unverified_context()


def log(m: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open('a', encoding='utf-8') as f:
        f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + m + '\n')


def stopped() -> bool:
    return (W / 'STOP').exists()


def get(url: str, timeout: int = 120, tries: int = 4, verify: bool = True) -> tuple[int, bytes, str]:
    host = urllib.parse.urlparse(url).netloc.lower()
    if host in STOPPED:
        return 403, b'', url
    with _glock:
        lk = _locks.setdefault(host, threading.Lock())
    q = urllib.parse.quote(url, safe=':/%?=&~+#,;@!$\'()*')
    delay = PACE
    with lk:
        for attempt in range(tries):
            wait = PACE - (time.time() - _last.get(host, 0))
            if wait > 0:
                time.sleep(wait)
            _last[host] = time.time()
            try:
                r = urllib.request.urlopen(urllib.request.Request(q, headers={'User-Agent': UA}), timeout=timeout,
                                           context=_ctx if verify else _lax)
                b, st, fu = r.read(), r.status, r.geturl()
            except urllib.error.HTTPError as e:
                st, fu = e.code, url
                try:
                    b = e.read()
                except Exception:
                    b = b''
            except ssl.SSLError as e:
                if verify:
                    verify = False
                    continue
                st, b, fu = -1, str(e).encode(), url
            except Exception as e:  # noqa: BLE001
                st, b, fu = -1, str(e).encode(), url
            if st == 403 or (st in (200, 503) and CHALLENGE.search(b[:6000])):
                log(f'STOP host {host}: HTTP {st} or challenge at {url}')
                STOPPED.add(host)
                return 403, b'', url
            if st == 429 or st >= 500 or st == -1:
                delay = min(300, delay * 3)
                log(f'backoff {delay:.0f}s HTTP {st} {url[:150]} {b[:80]!r}')
                time.sleep(delay)
                continue
            return st, b, fu
    log(f'give up {url[:150]}')
    return st, b'', url


def save(url: str, out: Path, **kw) -> dict:
    """Fetch url to out (if not there) and return a meta dict {status, file, sha256, bytes}."""
    if out.exists() and out.stat().st_size:
        b = out.read_bytes()
        return {'status': 200, 'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b)}
    st, b, fu = get(url, **kw)
    if st != 200 or not b:
        return {'status': st}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + '.part')
    tmp.write_bytes(b)
    tmp.replace(out)
    return {'status': 200, 'sha256': hashlib.sha256(b).hexdigest(), 'bytes': len(b), 'final': fu}


def jload(p: Path, default):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return default


def jsave(p: Path, d) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + '.tmp')
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    tmp.replace(p)
