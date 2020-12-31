"""Write Schedules 7 to 10 to the Constitution as the Revised Edition prints them, and the Revised Edition's footnotes.

Run from the repository root, with standard-library Python and pdftotext (poppler-utils) on the PATH, after
`python tools/constitution/append.py --fetch DIR`:

    python tools/constitution/re_schedules.py --src DIR            # write the files, check them
    python tools/constitution/re_schedules.py --src DIR --commit   # ... and two commits on HEAD

What it does:

1. Reads the same source as append.py (DIR/cap-1-01-2020.pdf, Chapter 1.01 of the Revised Edition as at
   31 December 2020, sha256 checked there) with append.py's own reader (running heads dropped) and line joiner.
2. Schedules 7 to 10. The Revised Edition prints, after Schedule 6 and before Schedule 2 to the Constitution Order,
   four instruments the Constitution provides for, headed "SCHEDULE N TO THE CONSTITUTION": 7, the Saint Christopher
   and Nevis Constituency Boundaries Order (S.R.O.s 25/1983 and 21/1988, section 50); 8, the Public Service
   Commission Regulations (section 77(3)); 9, the Public Service Board of Appeal Regulations (section 87(5)); 10, the
   Saint Christopher and Nevis (Revenue Allocation) Rules (section 110(3)). Each becomes constitution/schedule-N.md:
   "# Schedule N: <title>" and everything under its heading, one line per provision as for Schedules 1 to 6.
   The check: every word of the PDF text between the headings is in the files, in order ("N/N words").
3. Footnotes. constitution/notes.json holds the Revised Edition's three footnotes, which append.py leaves out of
   the text: on section 95 ("British Nationality Act 1981 (a)", "(a) 1981 c. 61"; "British Nationality Act 1948 (b)",
   "(b) 1948 c. 56.") and on section 119(12) ("Interpretation Act 1978 (a)", "(a) 1978 c. 30."), each checked to be
   in the PDF text; and one line about the file is added to constitution/README.md.
4. --commit: (a) the four schedules, authored like the Constitution's own commit ("Laws of Saint Christopher and
   Nevis, Revised Edition (law as at 31 December 2020)"), dated noon in Saint Kitts on 31 December 2020,
   Kind: constitution; (b) notes.json and the README line, same author and date, Kind: documentation. Committer
   Lexifina, dated now (never before HEAD's committer date).
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import append as base  # noqa: E402

TITLES = {7: "Saint Christopher and Nevis Constituency Boundaries Order (S.R.O.s 25/1983 and 21/1988)",
          8: "Public Service Commission Regulations",
          9: "Public Service Board of Appeal Regulations",
          10: "Saint Christopher and Nevis (Revenue Allocation) Rules"}
FOOTNOTES = [("Section 95", "British Nationality Act 1981(a)", "(a) 1981 c. 61"),
             ("Section 95", "British Nationality Act 1948(b)", "(b) 1948 c. 56."),
             ("Section 119(12)", "Interpretation Act 1978(a)", "(a) 1978 c. 30.")]
AUTHOR = ("Laws of Saint Christopher and Nevis, Revised Edition (law as at 31 December 2020)",
          "revised-edition-2020-12-31@lawcommission.gov.kn.invalid")
SOURCE = ("https://lawcommission.gov.kn/wp-content/documents/Revised-Acts-of-St-Kitts-and-Nevis/"
          "Revised-Acts-of-St-Kitts-and-Nevis-2020/Ch-01_01-West-Indies-Act.pdf")
README_LINE = ("- `schedule-7.md` to `schedule-10.md`: the four instruments the Revised Edition prints as Schedules 7 "
               "to 10 to the Constitution (Constituency Boundaries Order; Public Service Commission Regulations; Public "
               "Service Board of Appeal Regulations; Revenue Allocation Rules), from the same source. `notes.json`: the "
               "Revised Edition's three footnotes giving UK chapter numbers (sections 95 and 119(12)).")


def words(s):
    return re.findall(r"[^\W_]+", s.lower())


def build(src):
    lines = base.pdf_lines(os.path.join(src, "cap-1-01-2020.pdf"))
    start = next(i for i, l in enumerate(lines) if l.strip().startswith("WHEREAS the People"))
    sch = {}
    for i in range(start, len(lines)):
        m = re.match(r"^\s*SCHEDULE (\d+) TO THE CONSTITUTION\s*$", lines[i])
        if m:
            sch.setdefault(int(m.group(1)), i)
    end = next(i for i in range(sch[10], len(lines)) if re.match(r"^\s*SCHEDULE 2 TO THE CONSTITUTION ORDER", lines[i]))
    files, ok, total = {}, 0, 0
    for n in range(7, 11):
        part = [("" if re.fullmatch(r"_+|\d+", l.strip()) else l.rstrip())
                for l in lines[sch[n] + 1:(sch[n + 1] if n < 10 else end)]]
        text = "\n".join(base.blocks(part))
        files["schedule-%d.md" % n] = "# Schedule %d: %s\n%s\n" % (n, TITLES[n], text)
        want, got = words("\n".join(part)), words(text)
        total += len(want)
        ok += len(want) if want == got else 0
    print("%d/%d words of Schedules 7-10 in the files, in order" % (ok, total))
    if ok != total:
        sys.exit("mismatch")
    flat = re.sub(r"\s+", " ", "\n".join(lines))
    notes = []
    for prov, mark, foot in FOOTNOTES:
        if mark not in flat.replace(" (a)", "(a)") or foot not in flat:
            sys.exit("footnote not found: " + foot)
        notes.append(dict(provision=prov, note="Footnote %s to \"%s\": %s" % (mark[-3:], mark[:-3], foot),
                          source=SOURCE))
    files["notes.json"] = json.dumps(dict(status=[], notes=notes), ensure_ascii=False, indent=2) + "\n"
    return files


def commit(paths, msg):
    head = int(subprocess.run(["git", "log", "-1", "--format=%ct"], capture_output=True, text=True).stdout)
    env = dict(os.environ, GIT_AUTHOR_NAME=AUTHOR[0], GIT_AUTHOR_EMAIL=AUTHOR[1],
               GIT_AUTHOR_DATE="2020-12-31T12:00:00-04:00",
               GIT_COMMITTER_DATE="@%d +0000" % max(int(time.time()), head + 1))
    subprocess.run(["git", "add", "--sparse", "--"] + paths, check=True)
    subprocess.run(["git", "-c", "user.name=Lexifina", "-c", "user.email=saint-kitts-and-nevis-law@lexifina.com",
                    "commit", "-q", "-m", msg], check=True, env=env)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--commit", action="store_true")
    a = ap.parse_args()
    files = build(a.src)
    out = Path("constitution")
    for name, text in files.items():
        if name != "notes.json" or a.commit is False:
            (out / name).write_bytes(text.encode("utf-8"))
    if not a.commit:
        return
    commit(["constitution/schedule-%d.md" % n for n in range(7, 11)] + ["tools/constitution/re_schedules.py"],
           "Constitution: Schedules 7 to 10 as printed in the Revised Edition 2020\n\nThe Constituency Boundaries "
           "Order, the Public Service Commission Regulations, the Public Service Board of Appeal Regulations and the "
           "Revenue Allocation Rules, which the Revised Edition (law as at 31 December 2020) prints as Schedules 7 to "
           "10 to the Constitution; official text from the Law Commission.\n\nIn-force: 2020-12-31\nSource: %s\n"
           "Kind: constitution\n" % SOURCE)
    (out / "notes.json").write_bytes(files["notes.json"].encode("utf-8"))
    readme = out / "README.md"
    body = readme.read_bytes().decode("utf-8")
    if README_LINE not in body:
        readme.write_bytes((body.rstrip("\n") + "\n\n" + README_LINE + "\n").encode("utf-8"))
    commit(["constitution/notes.json", "constitution/README.md"],
           "Constitution: Revised Edition footnotes\n\nThe three footnotes of the Revised Edition (law as at "
           "31 December 2020) giving UK chapter numbers, on sections 95 and 119(12).\n\nIn-force: 2020-12-31\n"
           "Source: %s\nKind: documentation\n" % SOURCE)


if __name__ == "__main__":
    main()
