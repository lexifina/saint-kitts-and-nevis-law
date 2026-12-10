"""Recreate constitution/ (the Constitution of Saint Christopher and Nevis) from the Revised Edition as at 31 December 2020.

Run from the repository root, with standard-library Python and pdftotext (poppler-utils) on the PATH:

    python tools/constitution/append.py --fetch DIR            # download the two official PDFs into DIR, check sha256
    python tools/constitution/append.py --src DIR --write      # write constitution/*.md from DIR/cap-1-01-2020.pdf
    python tools/constitution/append.py --src DIR --check      # compare constitution/ with what the sources give
    python tools/constitution/append.py --src DIR --commit     # write the files and commit them on HEAD

What it does:

1. Reads Chapter 1.01 of the Laws of Saint Christopher and Nevis (West Indies Act, including the Constitution),
   Revised Edition showing the law as at 31 December 2020, prepared by the Law Commission under the Law Commission
   Act, Cap. 1.03 (SOURCE), with `pdftotext -layout -enc UTF-8`. The Constitution is Schedule 1 to the Saint
   Christopher and Nevis Constitution Order 1983 (SI 1983/881) and runs from the preamble ("WHEREAS the People ...")
   to the end of its Schedule 6. The Revised Edition lists no amending law for it, and the Law Commission's annual
   Acts for 2018 to 2026 hold no Act altering it, so this text is also the text in force today.
2. Drops the running heads ("LAWS OF SAINT CHRISTOPHER", "West Indies Act", "CAP. 1.01", "Revision Date: 31 Dec 2020",
   page numbers), the rules under each schedule, the three footnotes giving UK chapter numbers ("(a) 1981 c. 61",
   "(b) 1948 c. 56.", "(a) 1978 c. 30.") and their markers ("Act 1981(a)" or "Act 1981 (a)" becomes "Act 1981").
3. Splits the body into the preamble (preamble.md), sections 1 to 120 (sec-NNN.md) and Schedules 1 to 6
   (schedule-N.md), the paths of the first build. In the section files the marginal notes (checked one by one
   against the arrangement of sections) and the chapter and part headings are left out, as before; each file is
   "# Section N" and the section's text. A schedule file keeps everything under its title, headings included.
   Wrapped lines are joined; a new line starts at each numbered or lettered provision, heading or marginal note.
   Every other character is the publisher's, curly quotes and dashes included.
   Schedules 7 to 9, printed after the Constitution in the Revised Edition (the Constituency Boundaries Order,
   S.R.O. 25/1983 and 21/1988; the Public Service Commission Regulations; the Public Service Board of Appeal
   Regulations), are subsidiary legislation, not part of the Constitution, and are not written.
4. --commit: commits the 127 text files on HEAD (constitution/README.md and this file are committed separately).
   Author "Laws of Saint Christopher and Nevis, Revised Edition (law as at 31 December 2020)", dated noon in
   Saint Kitts (16:00Z) on 31 December 2020; committer Lexifina, dated now (never before HEAD's committer date).
5. --check: every file equals what step 3 gives, whitespace aside ("N/N match"). It then splits the Law Commission's
   separate print of the Constitution (CROSS, "extracted from Chapter 1.01", the 2017 Revised Edition text) the same
   way and lists every word in which it differs; only "Schedule"/"schedule" capitalisation is expected.
"""
import argparse, hashlib, os, re, subprocess, sys, time, unicodedata, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "constitution"
SOURCE = {
    "file": "cap-1-01-2020.pdf",
    "url": "https://lawcommission.gov.kn/wp-content/documents/Revised-Acts-of-St-Kitts-and-Nevis/"
           "Revised-Acts-of-St-Kitts-and-Nevis-2020/Ch-01_01-West-Indies-Act.pdf",
    "sha256": "792fa00defca5f1da47f5ab4069e461c3b72b6d44e5b4639a73bcd9caa4f8a3e",
    "page": "https://lawcommission.gov.kn/acts-of-st-kitts-nevis/"
            "revised-acts-of-st-kitts-and-nevis-as-at-31st-december-2020-supplement/",
}
CROSS = {
    "file": "constitution-lc.pdf",
    "url": "https://lawcommission.gov.kn/wp-content/documents/Annual-Laws/The-Constitution-of-St-Christopher-and-Nevis.pdf",
    "sha256": "ec177077a3f9c924583459c30fa2280f1de05ec54b07539444de7a8b971c145b",
    "page": "https://lawcommission.gov.kn/annual-laws/annual-laws-of-st-kitts-and-nevis/",
}
AUTHOR = ("Laws of Saint Christopher and Nevis, Revised Edition (law as at 31 December 2020)",
          "revised-edition-2020-12-31@lawcommission.gov.kn.invalid")
COMMITTER = ("Lexifina", "saint-kitts-and-nevis-law@lexifina.com")
AUTHOR_DATE = "2020-12-31T12:00:00-04:00"
SCHEDULE_TITLES = {
    1: "Provisions referred to in section 38(3)",
    2: "Rules for delimitation of constituencies",
    3: "Alterations if Nevis secedes",
    4: "Forms of oath",
    5: "Legislative powers",
    6: "Text of provisions applied with modifications",
}
MESSAGE = """\
Constitution: Revised Edition text as at 2020-12-31 (Cap. 1.01), with the preamble and Schedule 6

The Constitution of Saint Christopher and Nevis (Schedule 1 to the Saint Christopher and Nevis Constitution Order
1983, SI 1983/881), as printed in Chapter 1.01 of the Laws of Saint Christopher and Nevis (West Indies Act, including
the Constitution), Revised Edition showing the law as at 31 December 2020, prepared by the Law Commission under the
Law Commission Act, Cap. 1.03, as published by the Law Commission (lawcommission.gov.kn), an official copy.
The text is the PDF's own text layer; running heads, page numbers and the footnotes giving UK chapter numbers are
removed.

The Constitution has not been amended since 1983. The Revised Edition gives no amending law for it (its only notes,
"Substituted by S.R.O. 21/1988", are in the Constituency Boundaries Order printed after it), and none of the Acts
the Law Commission publishes for 2018 to 2026 alters it; the one attempt, the Tenure of Office of Prime Minister
(Amendment) Bill (2018 and 2019), was not passed. The text is therefore also the text in force on 2026-12-10.

It replaces the 1983 text taken from the WIPO Lex copy (d5933a8). The words differ where the Revised Edition revised
the text editorially ("his or her", "he or she", "chairperson") and where that copy departed from the 1983 print
(American spellings such as "authorized"; slips such as "disciplinary force" for "disciplined force" in section
20(1) and "section 104 of 108" for "section 104 or 108" in section 120(1)).
127 files: preamble.md and schedule-6.md (the provisions applied with modifications by sections 104 and 108) are
new; sec-001.md to sec-120.md and schedule-1.md to schedule-5.md keep their paths. Marginal notes and chapter
headings stay out of the section files, as before. Schedules 7 to 9 of the Revised Edition (the Constituency
Boundaries Order, S.R.O. 25/1983 and 21/1988, and the Public Service Commission and Public Service Board of Appeal
Regulations) are subsidiary legislation, not part of the Constitution, and are not included.

Kind: constitution
Law: SI 1983/881
In-force: 2020-12-31
In-force-basis: the Revised Edition states the law as at 2020-12-31 (title page and running head 'Revision Date'); the Constitution has not been amended since, so this text is in force unchanged on 2026-12-10
Source-status: official copy (Law Commission of Saint Christopher and Nevis, https://lawcommission.gov.kn/)
Text-source: PDF text layer (the publisher's own; no OCR run)
Source: {url}
Source-sha256: {sha256}
Source-page: {page}
Retrieved: 2026-12-10
"""
HEAD_MARKS = ("LAWS OF SAINT CHRISTOPHER", "Revision Date:", "(Including the Constitution,", "Supreme Court Order, etc.)")
HEAD_PIECES = [r"LAWS OF SAINT CHRISTOPHER", r"\bAND NEVIS\b", r"\(Including the Constitution,",
               r"Supreme Court Order, etc\.\)", r"Revision Date: \d+ \w+ \d{4}", r"West Indies Act", r"CAP\. 1\.01",
               r"^\s*\d+\s", r"\s\d+\s*$"]
LABEL = re.compile(r'^[“"]?(\((\d+[A-Z]?|[a-z]{1,2}|[ivxlc]+)\)|\d+[A-Z]?\.)(\s|$)')
SECTION_START = re.compile(r"^(\d+)\.\s")
FOOTNOTE_LINE = re.compile(r"^\([a-z]\)\s+1\d{3} c\. \d+\.?$")
FOOTNOTE_MARK = re.compile(r"(?<=Act 1\d{3}) ?\([a-z]\)")


def pdf_lines(pdf):
    """The PDF's text layer, line by line, without running heads."""
    text = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", pdf, "-"], check=True,
                          capture_output=True).stdout.decode("utf-8")
    out = []
    for page in text.split("\f"):
        lines = page.split("\n")
        seen = 0
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            seen += 1
            if seen <= 4 and any(m in line for m in HEAD_MARKS):
                rest = line
                for p in HEAD_PIECES:
                    rest = re.sub(p, " ", rest)
                lines[i] = rest if rest.strip() else ""
        out.extend(lines)
        out.append("")
    return out


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def key(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def is_heading(s):
    return bool(re.search(r"[A-Z]", s)) and not re.search(r"[a-z]", s)


def arrangement(lines, start):
    """{section number: title} from the arrangement of sections that precedes the preamble."""
    begin = max(i for i in range(start) if "ARRANGEMENT OF SECTIONS" in lines[i])
    titles, last = {}, None
    for line in lines[begin + 1:start]:
        s = line.strip()
        m = re.match(r"^(\d+)\.?\s+([A-Z].*)$", s)
        if m:
            last = int(m.group(1))
            titles[last] = m.group(2)
        elif s and last and not is_heading(s) and not s.startswith("SCHEDULE") and not re.fullmatch(r"\d+", s):
            titles[last] += " " + s
        elif s.startswith("SCHEDULE"):
            last = None
    return titles


def blocks(lines, sections=False):
    """Join wrapped lines; a new line starts at each provision label, heading or marginal note."""
    nonblank = [(l.strip(), i) for i, l in enumerate(lines) if l.strip()]
    out, prev, prev_note = [], "", False
    for k, (s, i) in enumerate(nonblank):
        nxt = nonblank[k + 1][0] if k + 1 < len(nonblank) else ""
        gap = k > 0 and i - nonblank[k - 1][1] > 1
        boundary = bool(re.search(r"[.;:,\-—–]$|\b(and|or)$", prev)) or prev.endswith(("”", '"'))
        note = (s.endswith(".") and not LABEL.match(s) and SECTION_START.match(nxt) is not None
                and (prev.endswith((".", ":", "”", '"')) or is_heading(prev) or not prev))
        entry = re.compile(r"^\d+[A-Z]?\.\s+[A-Z]")  # a line of an arrangement of provisions
        new = (not out or is_heading(s) or is_heading(prev) or note or prev_note
               or (LABEL.match(s) and boundary) or (gap and re.search(r"[.;:—]$", prev))
               or (sections and SECTION_START.match(s))
               or (s.startswith(("“", '"')) and re.search(r"[.;:—]$", prev))
               or (entry.match(s) and out and entry.match(out[-1]) and not re.search(r"[.;:,]$", prev)))
        if new:
            out.append(s)
        else:
            out[-1] += " " + s
        prev, prev_note = s, note
    return out


def parse(pdf):
    """{file name: text} for the preamble, sections 1 to 120 and Schedules 1 to 6."""
    lines = pdf_lines(pdf)
    start = next(i for i, l in enumerate(lines) if l.strip().startswith("WHEREAS the People"))
    sch = {}
    for i in range(start, len(lines)):
        m = re.match(r"^\s*SCHEDULE (\d+) TO THE CONSTITUTION\s*$", lines[i])
        if m:
            sch.setdefault(int(m.group(1)), i)
    titles = arrangement(lines, start)
    clean = []
    for l in lines[start:sch[7]]:
        s = l.strip()
        if re.fullmatch(r"_+|\d+", s) or FOOTNOTE_LINE.match(s):
            clean.append("")
            continue
        clean.append(FOOTNOTE_MARK.sub("", l.rstrip()))
    body_end = sch[1] - start
    units, cur, buf, want, problems = {}, "preamble", [], 1, []

    def close(next_no):
        # take off the next section's marginal note, then the chapter/part headings before it
        if next_no in titles:
            nonblank = [j for j, x in enumerate(buf) if x.strip()]
            for n in (1, 2, 3):
                tail = " ".join(buf[j].strip() for j in nonblank[-n:])
                if key(tail) in (key(titles[next_no]), key(titles[next_no]).replace(" his ", " his or her ")):
                    del buf[nonblank[-n]:]
                    break
            else:
                problems.append(f"marginal note of section {next_no} not found")
        while True:
            nonblank = [j for j, x in enumerate(buf) if x.strip()]
            if nonblank and is_heading(buf[nonblank[-1]].strip()):
                del buf[nonblank[-1]:]
            else:
                break
        units[cur] = blocks(buf, sections=True)

    for l in clean[:body_end]:
        m = SECTION_START.match(l)
        if m and int(m.group(1)) == want:
            close(want)
            cur, buf, want = f"sec-{want:03d}", [l], want + 1
        else:
            buf.append(l)
    close(None)
    if want != 121:
        problems.append(f"sections found: {want - 1}")
    for n in range(1, 7):
        end = sch[n + 1] - start
        units[f"schedule-{n}"] = blocks(clean[sch[n] - start + 1:end])
    files = {}
    for name, bl in units.items():
        if name == "preamble":
            head = "# Preamble"
        elif name.startswith("sec-"):
            head = f"# Section {int(name[4:])}"
        else:
            n = int(name.split("-")[1])
            head = f"# Schedule {n}: {SCHEDULE_TITLES[n]}"
        files[f"{name}.md"] = head + "\n" + "\n".join(bl) + "\n"
    return files, problems


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(dir_):
    os.makedirs(dir_, exist_ok=True)
    for s in (SOURCE, CROSS):
        path = os.path.join(dir_, s["file"])
        if not os.path.exists(path):
            req = urllib.request.Request(s["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as f:
                f.write(r.read())
        got = sha256(path)
        print(f"{s['file']}: sha256 {got} {'ok' if got == s['sha256'] else 'DIFFERS from ' + s['sha256']}")


def write(files):
    os.makedirs(os.path.join(ROOT, OUT), exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(ROOT, OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def words(text):
    return re.findall(r"\w+", re.sub(r"^# .*\n", "", text))


def check(files, cross):
    held = sorted(f for f in os.listdir(os.path.join(ROOT, OUT)) if f.endswith(".md") and f != "README.md")
    ok = 0
    for name in held:
        text = open(os.path.join(ROOT, OUT, name), encoding="utf-8").read()
        if name in files and norm(text) == norm(files[name]):
            ok += 1
        else:
            print(f"  differs: {name}")
    print(f"{ok}/{len(files)} files match the Revised Edition 2020 text ({len(held)} held)")
    import difflib
    diffs = []
    for name in sorted(files):
        a, b = words(files[name]), words(cross.get(name, ""))
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if tag != "equal":
                diffs.append((name, " ".join(a[i1:i2]), " ".join(b[j1:j2])))
    same = len(files) - len({d[0] for d in diffs})
    print(f"cross-check against the Law Commission's separate print: {same}/{len(files)} files equal word for word;"
          f" {len(diffs)} differing words:")
    for d in diffs:
        print("  %s: %r -> %r" % d)


def commit(files):
    write(files)
    head_ct = int(subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%ct"], capture_output=True,
                                 text=True, check=True).stdout)
    now = max(int(time.time()), head_ct + 1)
    msg = MESSAGE.format(**SOURCE)
    env = dict(os.environ, GIT_AUTHOR_NAME=AUTHOR[0], GIT_AUTHOR_EMAIL=AUTHOR[1], GIT_AUTHOR_DATE=AUTHOR_DATE,
               GIT_COMMITTER_NAME=COMMITTER[0], GIT_COMMITTER_EMAIL=COMMITTER[1],
               GIT_COMMITTER_DATE=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)))
    paths = [f"{OUT}/{n}" for n in sorted(files)]
    subprocess.run(["git", "-C", ROOT, "add", "--", *paths], check=True)
    subprocess.run(["git", "-C", ROOT, "-c", f"user.name={COMMITTER[0]}", "-c", f"user.email={COMMITTER[1]}",
                    "commit", "-q", "-F", "-", "--", *paths], input=msg.encode("utf-8"), env=env, check=True)
    print(subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%H %an | %ad | %cd"], capture_output=True,
                         text=True).stdout.strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fetch", metavar="DIR")
    ap.add_argument("--src", metavar="DIR")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--commit", action="store_true")
    a = ap.parse_args()
    if a.fetch:
        fetch(a.fetch)
        a.src = a.src or a.fetch
    if not (a.write or a.check or a.commit):
        return
    files, problems = parse(os.path.join(a.src, SOURCE["file"]))
    for p in problems:
        print("problem:", p)
    if problems:
        sys.exit(1)
    if a.write:
        write(files)
        print(f"wrote {len(files)} files to {OUT}/")
    if a.check:
        cross, cproblems = parse(os.path.join(a.src, CROSS["file"]))
        for p in cproblems:
            print("cross-check problem:", p)
        check(files, cross)
    if a.commit:
        commit(files)


if __name__ == "__main__":
    main()
