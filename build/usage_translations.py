"""Attach contextual English translations to corpus examples without modifying the Greek data."""
import argparse
import gzip
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data/corpus/greek_usage.json.gz"
TRANSLATIONS = ROOT / "translation/usage"


def greek_key(value):
    # Ignore display punctuation and whitespace, but retain the target marker,
    # accents and the entire sequence of Greek words.
    return tuple(re.findall(r"\*|[^\W_]+", unicodedata.normalize("NFC", value)))


def key(record):
    return (record.get("urn") or record["title"],
            str(record["ref"]), greek_key(record["greek"]))


DROP = object()


def load_translations(directory=TRANSLATIONS):
    entries = {}
    for path in sorted(Path(directory).glob("*.jsonl")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("drop"):
                # A corpus line that is not a usable example of the word
                # (mis-lemmatized, garbled, or missing the word itself).
                entries[key(r)] = DROP
                continue
            parts = r["english"].split("**")
            if (len(parts) < 3 or len(parts) % 2 != 1
                    or not all(p.strip() for p in parts[1::2])
                    or r["greek"].count("*") != 1
                    or not r["english"].strip()):
                raise ValueError(f"{path}:{n}: invalid target alignment")
            k = key(r)
            if k in entries and entries[k] != r["english"]:
                raise ValueError(f"{path}:{n}: conflicting translation")
            entries[k] = r["english"]
    return entries


def lookup_translation(entries, urn, title, ref, greek):
    # Exact source identifiers are preferred; title-based entries are only
    # permitted with the same reference, full sentence and marked occurrence.
    tokens = greek_key(greek)
    return entries.get((urn, str(ref), tokens)) or entries.get((title, str(ref), tokens))


def attach_translations(data, directory=TRANSLATIONS):
    entries = load_translations(directory)
    translated = total = 0
    for record in data["words"].values():
        x = record.get("x", {})
        for aid in list(x):
            kept = []
            for example in x[aid]:
                urn, ref, greek = example[:3]
                english = lookup_translation(entries, urn, data["works"].get(urn, ""), ref, greek)
                if english is DROP:
                    continue
                total += 1
                if english:
                    example = [urn, ref, greek, english]
                    translated += 1
                kept.append(example)
            if kept:
                x[aid] = kept
            else:
                del x[aid]
    return translated, total


def missing_examples(data, directory=TRANSLATIONS, strong=None):
    entries = load_translations(directory)
    seen = set()
    for code, record in sorted(data["words"].items()):
        if strong and code not in strong:
            continue
        for examples in record.get("x", {}).values():
            for urn, ref, greek, *_ in examples:
                title = data["works"].get(urn, "")
                r = {"strong": code, "urn": urn, "title": title,
                     "ref": ref, "greek": greek}
                k = key(r)
                if k in seen or lookup_translation(entries, urn, title, ref, greek):
                    continue
                seen.add(k)
                yield r


def main():
    ap = argparse.ArgumentParser(description="Export exact, untranslated Greek examples as JSONL.")
    ap.add_argument("--strong", action="append", help="Restrict to one Strong's ID; repeat as needed")
    ap.add_argument("--limit", type=int, default=100)
    args = ap.parse_args()
    if args.limit < 1:
        ap.error("--limit must be positive")
    with gzip.open(CORPUS, "rt", encoding="utf-8") as f:
        data = json.load(f)
    for i, r in enumerate(missing_examples(data, strong=set(args.strong or []))):
        if i >= args.limit:
            break
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
