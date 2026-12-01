"""Collect Jastrow's Dictionary entries (public domain, 1903) for every Hebrew and Aramaic word of the Old Testament,
through Sefaria's open lexicon API, one word at a time and politely paced.

Run by .github/workflows/harvest.yml, which commits the result to data/sefaria/jastrow.json.gz so the site build never
needs to call Sefaria. Resumable: words already collected are skipped.

usage: python3 build/harvest_sefaria.py --src <sources dir> [--limit N]
"""
import argparse
import gzip
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "data", "sefaria", "jastrow.json.gz")
API = "https://www.sefaria.org/api/words/{}?never_split=1"
UA = "AdFontes/1.0 (study Bible; https://github.com/johnnoto/ad-fontes)"
KEEP = {"Jastrow Dictionary"}


def consonants(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if "א" <= c <= "ת")
    return s.translate(str.maketrans("ךםןףץ", "כמנפצ"))


def lemmas(src):
    """{H-number: pointed lemma} from Strong's Hebrew (Open Scriptures)."""
    p = os.path.join(src, "HebrewLexicon", "HebrewStrong.xml")
    raw = open(p, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r'<entry id="H(\d+)[a-z]?"[^>]*>\s*<w[^>]*>([^<]+)</w>', raw):
        out.setdefault(f"H{int(m.group(1)):04d}", m.group(2).strip())
    return out


def fetch(word, tries=4):
    url = API.format(urllib.parse.quote(word))
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001 - network errors are retried
            if getattr(e, "code", None) == 404:
                return []
            time.sleep(5 * (k + 1))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pause", type=float, default=0.35)
    a = ap.parse_args()
    data = {}
    if os.path.exists(OUT):
        data = json.load(gzip.open(OUT, "rt", encoding="utf-8"))
    todo = [(k, w) for k, w in sorted(lemmas(a.src).items()) if k not in data]
    if a.limit:
        todo = todo[: a.limit]
    print(f"{len(data)} words already collected, {len(todo)} to go", flush=True)
    failures = 0
    for i, (k, w) in enumerate(todo, 1):
        res = fetch(w)
        if res is None:
            failures += 1
            if failures > 50:
                print("too many failures; stopping early", flush=True)
                break
            continue
        target = consonants(w)
        keep = []
        for e in res if isinstance(res, list) else []:
            if e.get("parent_lexicon") not in KEEP:
                continue
            if consonants(e.get("headword", "")) != target:
                continue
            keep.append({f: e.get(f) for f in ("headword", "parent_lexicon", "rid", "language_code", "morphology",
                                               "content", "refs", "alt_headwords", "prev_hw", "next_hw") if e.get(f)})
        data[k] = keep
        if i % 250 == 0:
            print(f"{i}/{len(todo)}", flush=True)
            save(data)
        time.sleep(a.pause)
    save(data)
    print(f"done: {sum(1 for v in data.values() if v)} of {len(data)} words have a Jastrow entry", flush=True)


def save(data):
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


if __name__ == "__main__":
    sys.exit(main())
