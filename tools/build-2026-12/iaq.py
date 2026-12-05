"""Queue Internet Archive captures from a CDX listing: python -X utf8 iaq.py <cdx name> <regex on url> [prio] [--html]
Each matching row becomes a 'get' job saving to ia/files/<cdx name>/<sha1(url)[:16]>.<pdf|html>; ia/files/index.jsonl
maps the file to its url and capture timestamp."""
import hashlib
import json
import re
import sys
from pathlib import Path

W = Path.home() / 'Documents' / 'knfleet'


def main():
    name, rx = sys.argv[1], re.compile(sys.argv[2], re.I)
    prio = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 5
    jobs = W / 'ia' / 'jobs.jsonl'
    have = set()
    if jobs.exists():
        for l in jobs.read_text(encoding='utf-8').splitlines():
            try:
                have.add(json.loads(l)['id'])
            except ValueError:
                pass
    idx = W / 'ia' / 'files' / 'index.jsonl'
    idx.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    seen = set()
    with jobs.open('a', encoding='utf-8') as jf, idx.open('a', encoding='utf-8') as xf:
        for line in (W / 'ia' / 'cdx' / f'{name}.txt').read_text(encoding='utf-8', errors='replace').splitlines():
            p = line.split(' ')
            if len(p) < 4 or not rx.search(p[0]):
                continue
            url, ts, mime = p[0], p[1], p[3]
            norm = re.sub(r'^https?://(www\.)?|:80(?=/)', '', url).lower()
            if norm in seen:
                continue
            seen.add(norm)
            ext = 'pdf' if (url.lower().split('?')[0].endswith('.pdf') or 'pdf' in mime) else (
                'doc' if re.search(r'\.docx?$', url, re.I) else 'html')
            h = hashlib.sha1(url.encode()).hexdigest()[:16]
            jid = f'get-{name}-{h}'
            if jid in have:
                continue
            out = f'ia/files/{name}/{h}.{ext}'
            jf.write(json.dumps({'id': jid, 'get': url, 'ts': ts, 'out': out, 'prio': prio}) + '\n')
            xf.write(json.dumps({'file': out, 'url': url, 'ts': ts, 'src': name}) + '\n')
            n += 1
    print(name, n, 'queued')


if __name__ == '__main__':
    main()
