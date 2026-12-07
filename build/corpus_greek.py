"""How each New Testament word was used in Greek literature, from Homer to AD 200.

Reads Giuseppe Celano's lemmatized edition of the Perseus and First Thousand Years of Greek texts
(https://github.com/gcelano/LemmatizedAncientGreekXML, CC BY-SA 4.0) once, and records for every word the site has a
dictionary entry for:

  - which authors use it and how often, per 10,000 words of each author,
  - real sentences from each author, with the passage reference,
  - the words it most often keeps company with (within five words), ranked by how much more often than chance.

Nothing is written about the words; everything shown is counted or quoted from the texts. Output:
data/corpus/greek_usage.json.gz, read by the site build. Run when the corpus or this script changes:

  python3 build/corpus_greek.py --corpus <LemmatizedAncientGreekXML>/texts --dict site/data/dict/G
"""
import argparse
import glob
import gzip
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chrono  # noqa: E402
from lexicons import gkey  # noqa: E402

OUT = os.path.join(HERE, "..", "data", "corpus", "greek_usage.json.gz")
CUTOFF = 200
SENT = re.compile(r'<s n="[^"]*">(.*?)</s>', re.S)
TOK = re.compile(r'<t p="([^"]*)"(?:[^>]*? o="([^"]*)")?[^>]*>\s*<f>([^<]*)</f>\s*(?:<l\b[^>]*(?<!/)>(.*?)</l>)?', re.S)
LEM = re.compile(r'<l[12](?: o="([^"]*)")?>([^<]+)</l[12]>')
HEAD = re.compile(r'text-cts="urn:cts:greekLit:([a-z0-9]+)\.([a-z0-9]+)\.([^"]+)" author="([^"]*)" title="([^"]*)"')

# authors whose usage the panel shows first when they use the word (the poets, playwrights and philosophers)
CANON = ["tlg0012", "tlg0013", "tlg0020", "tlg0033", "tlg0085", "tlg0011", "tlg0006", "tlg0019", "tlg0016", "tlg0003",
         "tlg0059", "tlg0086", "tlg0032", "tlg0014", "tlg0527", "tlg0543", "tlg0018", "tlg0526", "tlg0031", "tlg0007",
         "tlg0557", "tlg1271", "tlg1443", "tlg1311", "tlg0645", "tlg1447"]
CONTENT_POS = set("nva")


def author_dates():
    """{tlg id: (name, from, to)} from the explicit table and from LSJ's abbreviations."""
    ids = {}
    authors, _ = chrono.load_dates("greek_authors.tsv")
    lsj = sorted(glob.glob(os.path.join(HERE, "..", "..", "sources", "LSJLogeion", "greatscott*.xml")))
    if lsj:
        d = chrono.learn_ids_from_files(chrono.Dater("greek_authors.tsv", chrono.GREEK_PERIODS), lsj,
                                        r'<bibl n="Perseus:abo:tlg,(\d{4})[^"]*"[^>]*>\s*<author>([^<]+)</author>')
        for k, abbr in d.ids.items():
            rec = authors.get(abbr)
            if rec:
                ids["tlg" + k] = (rec[0], rec[1], rec[2])
    for line in open(os.path.join(HERE, "data", "greek_tlg_ids.tsv"), encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        k, name, a, b = line.rstrip("\n").split("\t")
        ids[k] = (name, int(a), int(b))
    ids.setdefault("tlg0527", ("Septuagint", -280, -50))
    return ids


def lemma_of(lblock, pos):
    """The token's lemma, or None when the lemmatizer is unsure: keep only readings that agree with the tagger's
    part of speech, and give up if they still disagree with each other."""
    if not lblock:
        return None
    cands = [(o or "", re.sub(r"\d+$", "", l.strip())) for o, l in LEM.findall(lblock)]
    if not cands:
        return None
    agree = {l for o, l in cands if o[:1] == pos} or ({l for o, l in cands} if pos not in "nva" else set())
    if len({gkey(l) for l in agree}) != 1:
        return None
    return next(iter(agree))


def clean_example(t):
    """Return a readable sentence, or None if the line is a critical apparatus, not text."""
    if '|' in t and re.search(r'[A-Za-z]',t): return None
    t=t.replace('|',' ')
    toks=t.split()
    latin=[w for w in toks if re.search(r'[A-Za-z]',w.lstrip('*'))]
    if latin and not all(re.fullmatch(r'\(?\*?[A-Z][a-z]{0,4}\.?\)?',w) for w in latin): return None
    t=re.sub(r'&lt;|&gt;|[\[\]{}⟨⟩<>]','',t)
    t=re.sub(r'\(\s*[A-Z][a-z]{0,4}\s*\.?\s*\)','',t)       # (Mon .) source sigla
    t=re.sub(r'(^|\s)\d+(?=\s|$)',' ',t)                     # section numbers
    t=re.sub(r'(?<=[^\W\d_])\d+|\d+(?=[^\W\d_])','',t)         # numbers glued to words
    t=t.replace('ϲ','σ').replace('Ϲ','Σ')
    t=re.sub(r'\s+',' ',t).strip()
    if '*' not in t or re.search(r'[A-Za-z\d]',t): return None
    return t


# Works whose title in the corpus is wrong or unhelpful, by URN prefix.
TITLE_FIX = {
    "tlg0527.tlg012.": "Regnorum ii (Samuelis ii in textu Masoretico)",
    "tlg0527.tlg030.": "Sirach (Ecclesiasticus)",
}


def clean_title(t, urn=""):
    for k, v in TITLE_FIX.items():
        if k in urn:
            return v
    t = re.sub(r"^\s*Machine readable text\s*", "", t)
    t = re.sub(r"\s*\((Greek|greek)\).*$", "", t)
    t = re.sub(r"\s*Machine readable text\s*$", "", t)
    return t.strip(" .") or t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--dict", required=True, help="site/data/dict/G (for the words to profile)")
    ap.add_argument("--only", default="", help="comma-separated file name prefixes, for testing")
    ap.add_argument("--per-author", type=int, default=3)
    a = ap.parse_args()
    random.seed(7)

    # the words to profile: every Greek dictionary entry's lemma
    want = defaultdict(set)
    for f in glob.glob(os.path.join(a.dict, "*.json")):
        for g, e in json.load(open(f, encoding="utf-8")).items():
            w = (e.get("st") or {}).get("w")
            if w:
                want[gkey(w)].add(g)
    print(f"{len(want)} lemmas to profile", flush=True)

    dates = author_dates()
    files = sorted(glob.glob(os.path.join(a.corpus, "*.xml")))
    if a.only:
        files = [f for f in files if any(os.path.basename(f).startswith(p) for p in a.only.split(","))]

    words_by_author = Counter()
    freq = Counter()                       # lemma frequencies in texts to AD 200 (for the companion ranking)
    total = 0
    count = defaultdict(Counter)           # lemma -> author -> occurrences
    seen = defaultdict(Counter)            # lemma -> author -> qualifying sentences seen (for reservoir sampling)
    examples = defaultdict(dict)           # lemma -> author -> [example, ...]
    comp = defaultdict(Counter)            # lemma -> companion lemma -> co-occurrences
    window_hits = Counter()                # lemma -> occurrences in window texts
    works = {}
    shown = defaultdict(Counter)           # lemma key -> spelling as written in the lemmatizer
    for n, fp in enumerate(files, 1):
        raw = open(fp, encoding="utf-8").read()
        h = HEAD.search(raw[:2000])
        if not h:
            continue
        aid, wid, ed, aname, title = h.groups()
        d = dates.get(aid)
        mid = (d[1] + d[2]) // 2 if d else None
        in_window = mid is not None and mid <= CUTOFF
        urn = f"urn:cts:greekLit:{aid}.{wid}.{ed}"
        works[urn] = clean_title(title, urn)
        for sm in SENT.finditer(raw):
            toks = []
            for tm in TOK.finditer(sm.group(1)):
                p, o, form, lb = tm.groups()
                pos = (o or "-")[0]
                if pos == "u":
                    toks.append((p, form, None, pos))
                    continue
                lem = lemma_of(lb, pos)
                k = gkey(lem) if lem else None
                if k:
                    shown[k][lem] += 1
                toks.append((p, form, k, pos))
            words = [t for t in toks if t[3] != "u"]
            words_by_author[aid] += len(words)
            if not in_window:
                for t in words:
                    if t[2] in want:
                        count[t[2]][aid] += 1
                continue
            total += len(words)
            for t in words:
                if t[2]:
                    freq[t[2]] += 1
            for i, t in enumerate(toks):
                k = t[2]
                if not k or k not in want:
                    continue
                count[k][aid] += 1
                window_hits[k] += 1
                lo, hi = max(0, i - 5), min(len(toks), i + 6)
                for j in range(lo, hi):
                    o = toks[j]
                    if j != i and o[2] and o[3] in CONTENT_POS and o[2] != k:
                        comp[k][o[2]] += 1
                if 6 <= len(words) <= 40:
                    seen[k][aid] += 1
                    s = seen[k][aid]
                    bucket = examples[k].setdefault(aid, [])
                    ex = None
                    if len(bucket) < a.per_author:
                        ex = len(bucket)
                        bucket.append(None)
                    else:
                        r = random.randrange(s)
                        if r < a.per_author:
                            ex = r
                    if ex is not None:
                        text = []
                        for j, o in enumerate(toks):
                            text.append(("*" if j == i else "") + o[1])
                        sent = clean_example(" ".join(text))
                        bucket[ex] = [urn, t[0], sent] if sent else None
        if n % 50 == 0:
            print(f"{n}/{len(files)} files, {total:,} words to AD 200", flush=True)

    # companions ranked by t-score against chance co-occurrence in a ten-word window
    out = {}
    for k, gs in want.items():
        if not count.get(k):
            continue
        by_author = []
        for aid, c in count[k].items():
            d = dates.get(aid)
            if not d:
                continue
            per = round(10000 * c / max(1, words_by_author[aid]), 2)
            by_author.append([aid, d[0], d[1], d[2], c, per])
        by_author.sort(key=lambda r: (r[2] + r[3]) / 2)
        comps = []
        hits = window_hits[k]
        for o, c in comp[k].items():
            if c < 3:
                continue
            expected = hits * 10 * freq[o] / max(1, total)
            t = (c - expected) / math.sqrt(c)
            if t > 2:
                comps.append((t, o, c))
        comps.sort(reverse=True)
        ex = {}
        for aid, lst in examples.get(k, {}).items():
            good = [e for e in lst if e]
            if good:
                ex[aid] = good
        rec = {"a": by_author, "c": [[shown[o].most_common(1)[0][0] if shown[o] else o, c] for t, o, c in comps[:16]], "x": ex}
        for g in gs:
            out[g] = rec
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump({"works": works, "canon": CANON, "total": total, "words": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"done: {len(out)} words profiled from {total:,} words of Greek to AD 200", flush=True)


if __name__ == "__main__":
    main()
