"""Check every link in data/essays/*.md.

  scaife:<urn>:<passage>  -> the text must exist in the corpus (and the edition suffix must match)
  bible:<Book>.<c>.<v>    -> the verse must exist in the built site data

    python3 tools/check_essays.py --corpus /home/claude/src/lagx/texts --data /tmp/sd2 [--fix]

With --fix, a wrong edition suffix is replaced by the one the corpus has.
"""
import argparse
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ESSAYS = os.path.join(HERE, "..", "data", "essays")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="/home/claude/src/lagx/texts")
    ap.add_argument("--data", default=os.path.join(HERE, "..", "site", "data"))
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--titles", action="store_true", help="list each link's label beside the corpus title")
    a = ap.parse_args()
    editions = {}
    for f in os.listdir(a.corpus):
        parts = f.split(".")
        if len(parts) >= 4:
            editions.setdefault(".".join(parts[:2]), []).append(parts[2])
    bad = 0
    for path in sorted(glob.glob(os.path.join(ESSAYS, "*.md"))):
        s = open(path, encoding="utf-8").read()
        new = s
        if a.titles:
            for m in re.finditer(r"\[([^\]]+)\]\(scaife:([^)\s]+)\)", s):
                work = ".".join(m.group(2).split(":")[0].split(".")[:2])
                f = next((x for x in os.listdir(a.corpus) if x.startswith(work + ".")), None)
                t = re.search(r'title="([^"]*)"', open(os.path.join(a.corpus, f), encoding="utf-8").read(800)) if f else None
                print(f"  {os.path.basename(path)[:-3]:6} {m.group(1)[:40]:42} {t.group(1)[:45] if t else '?'}")
        for m in re.finditer(r"\]\(scaife:([^)\s]+)\)", s):
            urn, _, passage = m.group(1).rpartition(":")
            work, _, ed = urn.rpartition(".")
            have = editions.get(work)
            if not have:
                print(f"{os.path.basename(path)}: no text {work} ({m.group(1)})")
                bad += 1
            elif ed not in have:
                pick = sorted(have, key=lambda e: ("perseus-grc2" != e, "1st1K-grc1" != e, e))[0]
                print(f"{os.path.basename(path)}: {work}.{ed} -> {pick}")
                new = new.replace(f"scaife:{urn}:", f"scaife:{work}.{pick}:")
                bad += 1
        for m in re.finditer(r"\]\(bible:([^)\s]+)\)", s):
            b, c, v = m.group(1).split(".")
            fp = os.path.join(a.data, b, f"{c}.json")
            ok = False
            if os.path.exists(fp):
                ok = any(x["v"] == int(v) for x in json.load(open(fp))["verses"])
            if not ok:
                print(f"{os.path.basename(path)}: no verse {m.group(1)}")
                bad += 1
        if a.fix and new != s:
            open(path, "w", encoding="utf-8").write(new)
    print("problems:", bad)


if __name__ == "__main__":
    main()
