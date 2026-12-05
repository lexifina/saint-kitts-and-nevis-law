"""List the PDF media of Saint Kitts and Nevis government WordPress sites (WP REST /wp/v2/media) and the site's pages
and posts that link PDFs. One request in flight per host. Writes ~/Documents/knfleet/wpmedia/<host>.json.

    python -X utf8 kn_wpmedia.py [host ...]
"""
from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kn_fetch as F  # noqa: E402

OUT = F.W / 'wpmedia'
HOSTS = ['www.gov.kn', 'nia.gov.kn', 'ciu.gov.kn', 'www.sknis.gov.kn', 'mof.gov.kn', 'www.printery.gov.kn',
         'www.sknird.com', 'www.nevisfsrc.com']


def list_host(h: str) -> None:
    items, page = [], 1
    while not F.stopped():
        st, b, _ = F.get(f'https://{h}/wp-json/wp/v2/media?per_page=100&page={page}&mime_type=application/pdf'
                         '&_fields=id,date,slug,title,source_url,post')
        if st != 200:
            F.log(f'wpmedia {h} page {page}: HTTP {st}')
            break
        try:
            d = json.loads(b)
        except ValueError:
            break
        if not d:
            break
        items += [{'id': x['id'], 'date': x['date'], 'slug': x['slug'], 'title': x['title']['rendered'],
                   'url': x['source_url'], 'post': x.get('post')} for x in d]
        if len(d) < 100:
            break
        page += 1
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f'{h}.json').write_text(json.dumps(items, ensure_ascii=False, indent=0), encoding='utf-8')
    F.log(f'wpmedia {h}: {len(items)} PDFs')
    print(h, len(items), flush=True)


def main() -> None:
    hosts = sys.argv[1:] or HOSTS
    ts = [threading.Thread(target=list_host, args=(h,)) for h in hosts]
    for t in ts:
        t.start()
    for t in ts:
        t.join()


if __name__ == '__main__':
    main()
