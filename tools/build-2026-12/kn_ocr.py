"""knfleet OCR: every fetched PDF (leg/fetched.json, kind 'text') whose text layer is under 300 characters a page goes
through the shared local Tesseract (ocrlib.OcrPool(3), lang eng, 300 dpi). Output ~/Documents/knfleet/ocr/<sha16>.txt,
pages separated by form feeds. Loops until leg/fetched.json stops growing and the queue is empty; STOP or STOP-OCR in
the work dir ends it. Core law first (constitution, Cap., Act), smaller files first within a tier.
    python -X utf8 vc_ocr.py"""
import json, os, re, sys, time
sys.path.insert(0, "C:/Users/alany/Documents/ocr")
from ocrlib import OcrPool, below_normal_self

W = os.path.join(os.path.expanduser("~"), "Documents", "knfleet")
OUT = os.path.join(W, "ocr")
LOG = os.path.join(W, "logs", "ocr-progress.log")


def log(m):
    with open(LOG, "a", encoding="utf8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + m + "\n")


def queue():
    try:
        got = json.load(open(os.path.join(W, "leg", "fetched.json"), encoding="utf8"))
    except Exception:
        return []
    import glob
    for fp in glob.glob(os.path.join(W, "leg", "fetched-*.json")):
        try:
            got.update(json.load(open(fp, encoding="utf8")))
        except Exception:
            pass
    try:
        wanted = set(json.load(open(os.path.join(W, "leg", "ocr-wanted.json"), encoding="utf8")))
    except Exception:
        wanted = set()
    q = []
    for r in got.values():
        if r.get("kind") not in (None, "text", "gazette") or r.get("status") != 200 or not r.get("file"):
            continue
        if "lawcommission.gov.kn" in r.get("url", ""):
            continue
        pages = r.get("pages") or 0
        noisy = r.get("sha256", "")[:16] in wanted   # publisher text layer too noisy (kn_build.py)
        if pages < 1 or pages > 600 or ((r.get("chars") or 0) >= 300 * pages and not noisy):
            continue
        sha = r["sha256"][:16]
        if os.path.exists(os.path.join(OUT, sha + ".txt")):
            continue
        t = r.get("title", "")
        tier = 0 if re.search(r"(?i)constitution|\bcap\b|cap\.?\s*\d|chapter|\bact\b|_act", t + r["url"]) else 1
        if r.get("kind") == "gazette":
            tier = 2
        q.append((tier, pages, r))
    q.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in q]


def main():
    below_normal_self()
    os.makedirs(OUT, exist_ok=True)
    pool = OcrPool(3)
    idle = 0
    while not any(os.path.exists(os.path.join(W, s)) for s in ("STOP", "STOP-OCR")):
        q = queue()
        if not q:
            idle += 1
            if idle > 30:
                break
            time.sleep(120); continue
        idle = 0
        r = q[0]
        sha = r["sha256"][:16]
        t0 = time.time()
        try:
            pages = pool.ocr_pdf(os.path.join(W, r["file"]), lang="eng")
        except Exception as e:
            log(f"fail {sha} {type(e).__name__} {str(e)[:120]}")
            open(os.path.join(OUT, sha + ".txt"), "w", encoding="utf8").write("")
            continue
        tmp = os.path.join(OUT, sha + ".tmp")
        open(tmp, "w", encoding="utf8").write("\f".join(pages))
        os.replace(tmp, os.path.join(OUT, sha + ".txt"))
        log(f"ok {sha} {len(pages)}p {sum(len(p) for p in pages)}ch {time.time() - t0:.0f}s {r.get('title', '')[:60]}")
    log("ocr exit")


if __name__ == "__main__":
    main()
