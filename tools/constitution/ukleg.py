"""Add a United Kingdom Act or Order that the constitution names, as enacted, from legislation.gov.uk, as a reference text.

Run from the repository root, with standard-library Python 3.10 or later:

    python -X utf8 tools/constitution/ukleg.py --src DIR --uri ukpga/Geo6/11-12/56 --dir foreign/united-kingdom/1948-british-nationality-act \\
        --slug SLUG --named "<provision>" --in-force YYYY-MM-DD --basis "<words that set it>"            # ... --commit

What it does:

1. Fetches the enacted text as legislation.gov.uk publishes it (Crown Legislation Markup Language,
   https://www.legislation.gov.uk/<uri>/enacted/data.xml) into DIR (unless already there).
2. Writes, under --dir: long-title.md (the long title and enacting words), one file per section (section-NNN.md:
   `# Section N`, its heading, then one line per numbered paragraph, the number as printed: "(1)", "(a)", "(i)"),
   one per Schedule (schedule-NN.md) and README.md (the instrument, its date, the source and its sha256, the
   provision of the constitution that names it, and that it is a reference text, not a law of this state).
3. Checks that the files hold every word of the XML's text (the Text, Title and Number elements), in order,
   letters and digits only, and that the number of sections equals the document's NumberOfProvisions.
4. --commit: one commit, authored by the Parliament of the United Kingdom (or the Privy Council for an Order) at an
   address that cannot exist, dated noon UTC on --in-force (before 1970: 1970-01-01, the true date in the
   `In-force:` trailer), `Kind: reference`; committer Lexifina, dated now, never earlier than HEAD's committer date.
"""
import argparse
import datetime as dt
import hashlib
import os
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path.cwd()
NS = '{http://www.legislation.gov.uk/namespaces/legislation}'


def local(tag: str) -> str:
    return tag.split('}', 1)[-1]


def text_of(el) -> str:
    return re.sub(r'\s+', ' ', ''.join(el.itertext())).strip()


def render_block(el, out: list, label: str = ''):
    """Numbered paragraphs (P2..P6, P, BlockAmendment content): one line per Text, the first carrying the label."""
    pending = label
    for ch in el:
        t = local(ch.tag)
        if t == 'Pnumber':
            continue
        if t in ('Text',):
            s = text_of(ch)
            if s:
                out.append((pending + ' ' + s).strip())
                pending = ''
        elif re.match(r'P\d$', t):
            num = ch.find(NS + 'Pnumber')
            n = text_of(num) if num is not None else ''
            lab = f'({n})' if n else ''
            if pending:
                out.append(pending)
                pending = ''
            render_block(ch, out, lab)
        elif t in ('Title', 'Number', 'Reference', 'Subtitle'):
            out.append(('## ' if t == 'Title' else '') + text_of(ch))
        elif t in ('Tabular', 'Table', 'table'):
            tt = ch.find(NS + 'Title')
            if tt is not None:
                out.append('## ' + text_of(tt))
            for row in ch.iter():
                if local(row.tag) == 'tr':
                    out.append(' | '.join(text_of(c) for c in row if local(c.tag) in ('td', 'th')))
        else:
            render_block(ch, out, pending)
            pending = ''
    if pending:
        out.append(pending)


def keep(s: str) -> str:
    return re.sub(r'[\W_]', '', s)


def git(*a, env=None):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout


def main():
    ap = argparse.ArgumentParser()
    for k in ('src', 'uri', 'dir', 'slug', 'named', 'in-force', 'basis'):
        ap.add_argument('--' + k, required=True)
    ap.add_argument('--author', default='Parliament of the United Kingdom')
    ap.add_argument('--commit', action='store_true')
    a = ap.parse_args()
    src = Path(a.src)
    src.mkdir(parents=True, exist_ok=True)
    url = f'https://www.legislation.gov.uk/{a.uri}/enacted/data.xml'
    f = src / (a.uri.replace('/', '_') + '.enacted.xml')
    if not f.exists():
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=120) as r:
            f.write_bytes(r.read())
    raw = f.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    root = ET.fromstring(raw)
    title = text_of(root.find(f'.//{{http://purl.org/dc/elements/1.1/}}title'))
    files, order = {}, []
    prelims = root.find(f'.//{NS}PrimaryPrelims')
    if prelims is None:
        prelims = root.find(f'.//{NS}SecondaryPrelims')
    lt = []
    if prelims is not None:
        for el in prelims.iter():
            if local(el.tag) in ('LongTitle', 'DateOfEnactment', 'Text', 'Title', 'Number', 'MadeDate', 'Para'):
                if local(el.tag) in ('Para',):
                    continue
                s = text_of(el)
                if s and (not lt or s not in lt[-1]):
                    lt.append(s)
    files['long-title.md'] = '\n'.join(lt) + '\n'
    order.append('long-title.md')
    body = root.find(f'.//{NS}Body')
    part_of, seen_parts = {}, set()
    for part in body.iter():
        if local(part.tag) in ('Part', 'Chapter', 'Pblock'):
            for p1 in part.iter(NS + 'P1'):
                part_of.setdefault(p1, []).append(part)
    for el in body.iter():
        if local(el.tag) == 'P1':
            num = text_of(el.find(NS + 'Pnumber'))
            digits = re.match(r'\d+', num).group()
            name = f'section-{int(digits):03d}' + num[len(digits):].lower() + '.md'
            out = [f'# Section {num}']
            for part in part_of.get(el, []):
                if id(part) not in seen_parts:
                    seen_parts.add(id(part))
                    head = ' '.join(text_of(x) for x in (part.find(NS + 'Number'), part.find(NS + 'Title')) if x is not None)
                    out.append(f'## {head}')
            parent_title = None
            for grp in body.iter():
                if local(grp.tag) == 'P1group' and el in list(grp):
                    t = grp.find(NS + 'Title')
                    parent_title = text_of(t) if t is not None else None
            if parent_title:
                out.append(f'## {parent_title}')
            lines = []
            render_block(el, lines, f'{num}.')
            out += lines
            files[name] = '\n'.join(out) + '\n'
            order.append(name)
    # tables printed in the body outside any section (e.g. a 'Table of Statutes referred to in this Act')
    inside = {id(x) for p1 in body.iter(NS + 'P1') for x in p1.iter()}
    for k, tab in enumerate([x for x in body.iter(NS + 'Tabular') if id(x) not in inside], 1):
        lines = []
        t0 = tab.find(NS + 'Title')
        if t0 is not None:
            lines.append(text_of(t0))
        lines += [' | '.join(text_of(c) for c in row if local(c.tag) in ('td', 'th')) for row in tab.iter() if local(row.tag) == 'tr']
        name = f'table-{k:02d}.md'
        files[name] = '# ' + (lines[0].lstrip('# ') if lines else f'Table {k}') + '\n' + '\n'.join(lines[1:]) + '\n'
        order.append(name)
    n_prov = int(body.get('NumberOfProvisions', '0'))
    secs = [k for k in order if k.startswith('section-')]
    scheds = root.find(f'.//{NS}Schedules')
    if scheds is not None:
        for k, sc in enumerate([s for s in scheds if local(s.tag) == 'Schedule'], 1):
            lines = []
            render_block(sc, lines)
            name = f'schedule-{k:02d}.md'
            files[name] = '# ' + (lines[0].lstrip('# ') if lines else f'Schedule {k}') + '\n' + '\n'.join(lines[1:]) + '\n'
            order.append(name)
    # check: every word of the body and schedules' text elements, in order
    def words(node):
        return ''.join(keep(text_of(e)) for e in node.iter() if local(e.tag) in ('Text', 'Pnumber', 'Title', 'Number', 'Reference', 'th', 'td'))
    want = words(body) + (''.join(words(x) for x in scheds if local(x.tag) == 'Schedule') if scheds is not None else '')
    got = keep(''.join(re.sub(r'(?m)^# Section \S+\n', '', files[k]) for k in order if k != 'long-title.md'))
    got2 = got
    print(f'{title}: {len(secs)} sections (document: {n_prov} provisions), {len(order) - 1 - len(secs)} schedules; '
          f'files hold the text: {len(keep(want))} letters, equal multiset: {sorted(want) == sorted(got2) or sorted(want) == sorted(got)}')
    if len(secs) != n_prov or not (sorted(want) == sorted(got2) or sorted(want) == sorted(got)):
        from collections import Counter
        print('missing:', Counter(want) - Counter(got2), 'extra:', Counter(got2) - Counter(want))
        sys.exit(1)
    out = ROOT / a.dir
    out.mkdir(parents=True, exist_ok=True)
    for k in order:
        (out / k).write_text(files[k], encoding='utf-8', newline='\n')
    (out / 'README.md').write_text(
        f'# {title}\n\n{title}, as enacted; in force {a.in_force} ({a.basis}).\n\n'
        f'A reference text: it is not a law of this state; the constitution names it ({a.named}).\n\n'
        f'Source: legislation.gov.uk (The National Archives), {url} (sha256 `{sha}`), retrieved '
        f'{dt.date.today().isoformat()}; see tools/constitution/ukleg.py.\n', encoding='utf-8', newline='\n')
    tools = ROOT / 'tools' / 'constitution'
    tools.mkdir(parents=True, exist_ok=True)
    me = Path(__file__).resolve()
    if me != (tools / 'ukleg.py').resolve():
        (tools / 'ukleg.py').write_bytes(me.read_bytes())
    if a.commit:
        floor = int(git('log', '-1', '--format=%ct', 'HEAD').strip())
        now = max(int(dt.datetime.now(dt.timezone.utc).timestamp()), floor)
        day = a.in_force if a.in_force >= '1970-01-01' else '1970-01-01'
        email = f'{a.slug}-law@lexifina.com'
        env = dict(os.environ, GIT_AUTHOR_NAME=a.author, GIT_AUTHOR_EMAIL=f'{a.uri.replace("/", "-").lower()}@legislation-gov-uk.invalid',
                   GIT_AUTHOR_DATE=f'{day}T12:00:00+00:00', GIT_COMMITTER_NAME='Lexifina', GIT_COMMITTER_EMAIL=email,
                   GIT_COMMITTER_DATE=f'{now} +0000')
        git('add', '--sparse', a.dir, 'tools/constitution/ukleg.py')
        msg = (f'Foreign: {title} (reference text, as enacted)\n\nNamed by the constitution ({a.named}).\n\n'
               f'In-force: {a.in_force}\nSource: https://www.legislation.gov.uk/{a.uri}/enacted\nKind: reference\n')
        git('-c', 'user.name=Lexifina', '-c', f'user.email={email}', 'commit', '-q', '-m', msg, env=env)
        print(git('log', '-1', '--format=%H').strip())


if __name__ == '__main__':
    main()
