"""Gather the evidence for a word study: every sentence the Greek corpus holds for a lemma before AD 200
(grouped by author, with references), the dictionaries, the Hebrew words the Septuagint renders with it,
and its New Testament uses.

usage: python3 tools/word_evidence.py G4239 [G4240 ...] [--max 12] [--corpus DIR] [--data site/data]
Prints plain text for reading; nothing is written.
"""
import argparse
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "build"))
import corpus_greek as cg  # noqa: E402
from lexicons import gkey  # noqa: E402


def strip(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def load(data, kind, g):
    p = os.path.join(data, kind, "G", f"{int(g[1:5]) // 100:02d}.json")
    try:
        return json.load(open(p, encoding="utf-8")).get(g)
    except FileNotFoundError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("strong", nargs="+")
    ap.add_argument("--max", type=int, default=12, help="sentences per author")
    ap.add_argument("--corpus", default="/home/claude/src/lagx/texts")
    ap.add_argument("--data", default=os.path.join(HERE, "..", "site", "data"))
    ap.add_argument("--also", default="", help="other spellings of the lemma, comma-separated (e.g. classical forms)")
    a = ap.parse_args()
    gs = [f"G{int(re.sub(r'[^0-9]', '', s)):04d}" for s in a.strong]
    keys = {}
    for g in gs:
        d = load(a.data, "dict", g) or {}
        st = d.get("st") or {}
        print(f"\n######## {g} {st.get('w', '')} ({st.get('x', '')})")
        print("STRONG'S:", strip(st.get("m")), "| KJV:", strip(st.get("u")))
        if d.get("as"):
            print("ABBOTT-SMITH:", strip(d["as"])[:2500])
        for i, body in enumerate(d.get("lsj") or []):
            print(f"LSJ [{i}]:", strip(body)[:6000])
        c = load(a.data, "conc", g) or {}
        eq = c.get("eq") or {}
        if eq.get("heb"):
            print("HEBREW BEHIND IT IN THE SEPTUAGINT:", "; ".join(f"{r[0]} {r[1]} ({r[2]}x, {r[3]})" for r in eq["heb"][:10]))
        if eq.get("lat"):
            print("VULGATE RENDERS IT:", "; ".join(f"{r[0]} ({r[2]}x)" for r in eq["lat"][:8]))
        if c.get("r"):
            print("BSB RENDERINGS:", "; ".join(f"{r[0]} ({r[1]})" for r in c["r"][:10]))
        if c.get("o"):
            print(f"NEW TESTAMENT ({c.get('n')} uses):", "; ".join(f"{o[0]} {o[2]} [{o[3]}]" for o in c["o"][:60]))
        if c.get("lxx"):
            print("SEPTUAGINT VERSES:", ", ".join(c["lxx"]["o"][:60]))
        if st.get("w"):
            keys[gkey(st["w"])] = g
    for extra in filter(None, a.also.split(",")):
        keys[gkey(extra.strip())] = extra.strip()
    if not keys:
        return
    dates = cg.author_dates()
    hits = {}
    for fp in sorted(glob.glob(os.path.join(a.corpus, "*.xml"))):
        raw = open(fp, encoding="utf-8").read()
        h = cg.HEAD.search(raw[:2000])
        if not h:
            continue
        aid, wid, ed, aname, title = h.groups()
        d = dates.get(aid)
        if not d or (d[1] + d[2]) / 2 > cg.CUTOFF:
            continue
        if not any(k[:3] in raw for k in keys) and True:
            pass
        for sm in cg.SENT.finditer(raw):
            toks = []
            for tm in cg.TOK.finditer(sm.group(1)):
                p, o, form, lb = tm.groups()
                pos = (o or "-")[0]
                lem = cg.lemma_of(lb, pos) if pos != "u" else None
                toks.append((p, form, gkey(lem) if lem else None))
            for i, t in enumerate(toks):
                if t[2] in keys:
                    text = " ".join(("**" + o[1] + "**") if j == i else o[1] for j, o in enumerate(toks))
                    hits.setdefault((d[1], aid, d[0]), []).append((cg.clean_title(title), t[0], text, keys[t[2]]))
    print("\n######## THE LITERATURE BEFORE AD 200")
    for (y, aid, name), lst in sorted(hits.items()):
        print(f"\n== {name} ({aid}, c. {y}) — {len(lst)} uses")
        step = max(1, len(lst) // a.max)
        for work, p, text, g in lst[::step][: a.max]:
            print(f"  [{work} {p}] ({g}) {text[:600]}")


if __name__ == "__main__":
    main()
