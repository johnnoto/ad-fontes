"""Attach contextual English translations to corpus examples without modifying the Greek data."""
import argparse
import gzip
import hashlib
from functools import lru_cache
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
REPAIRS = CORPUS.parent / "quote_repairs"


@lru_cache(maxsize=16)
def repair_shard(prefix):
    with gzip.open(REPAIRS / (prefix + ".json.gz"), "rt", encoding="utf-8") as f:
        return json.load(f)


def restored_quote(urn, ref, greek):
    """Restore lost XML tokens only when the edition, reference and marked text all match."""
    digest = hashlib.sha256("\0".join((urn, str(ref), greek)).encode()).hexdigest()[:32]
    repair = repair_shard(digest[0]).get(digest)
    if repair is None:
        return ref, greek
    new_ref, edits = repair
    words = greek.split()
    for start, end, replacement in reversed(edits):
        words[start:end] = replacement.split()
    return new_ref or ref, " ".join(words)


def load_translations(directory=TRANSLATIONS):
    entries = {}
    directory = Path(directory)
    published = directory / "published"
    edition_file = published / "editions.json"
    credits = json.loads(edition_file.read_text(encoding="utf-8")) if edition_file.exists() else {}
    # A fresh study translation takes precedence over an older published rendering.
    for path in [*sorted(published.glob("*.jsonl")), *sorted(directory.glob("*.jsonl"))]:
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
            # Isolated runs such as "* * *" are genuine critical lacunae, not target markers.
            marked_greek = re.sub(r"(?<!\\S)\\*(?:\\s+\\*)+(?!\\S)", "", r["greek"])
            if (len(parts) < 3 or len(parts) % 2 != 1
                    or not all(p.strip() for p in parts[1::2])
                    or marked_greek.count("*") != 1
                    or not r["english"].strip()):
                raise ValueError(f"{path}:{n}: invalid target alignment")
            k = key(r)
            credit = None
            if path.parent == published:
                ed = r["edition"]
                work = r["urn"].split(":")[-1].rsplit(".", 1)[0]
                if (ed != path.stem or ed not in credits or not re.fullmatch(
                        re.escape(work) + r"\.perseus-eng[0-9]+", ed)):
                    raise ValueError(f"{path}:{n}: wrong English edition")
                credit = (ed, credits[ed])
            value = (r["english"], credit)
            previous = entries.get(k)
            if previous is not None and previous != value and (
                    previous is DROP or previous[1] is None or credit is not None):
                raise ValueError(f"{path}:{n}: conflicting translation")
            entries[k] = value
    return entries


def lookup_translation(entries, urn, title, ref, greek):
    # Exact source identifiers are preferred; title-based entries are only
    # permitted with the same reference, full sentence and marked occurrence.
    tokens = greek_key(greek)
    return entries.get((urn, str(ref), tokens)) or entries.get((title, str(ref), tokens))


def resolve_example(entries, urn, title, ref, greek):
    new_ref, new_greek = restored_quote(urn, ref, greek)
    current = lookup_translation(entries, urn, title, new_ref, new_greek)
    if (new_ref, new_greek) != (ref, greek) and (
            current is None or (current is not DROP and current[1] is not None)):
        # A study translation submitted against the archived text still belongs
        # with that exact Greek until a translator reviews the restored sentence.
        prior = lookup_translation(entries, urn, title, ref, greek)
        if prior is DROP or (prior and prior[1] is None):
            return ref, greek, prior
    return new_ref, new_greek, current


def attach_translations(data, directory=TRANSLATIONS):
    entries = load_translations(directory)
    translated = total = 0
    for record in data["words"].values():
        x = record.get("x", {})
        for aid in list(x):
            kept = []
            for example in x[aid]:
                urn, ref, greek = example[:3]
                ref, greek, english = resolve_example(entries, urn, data["works"].get(urn, ""), ref, greek)
                example = [urn, ref, greek]
                if english is DROP:
                    continue
                total += 1
                if english:
                    line, credit = english
                    example.append(line)
                    if credit:
                        example.append(credit)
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
                ref, greek, english = resolve_example(entries, urn, title, ref, greek)
                r = {"strong": code, "urn": urn, "title": title,
                     "ref": ref, "greek": greek}
                k = key(r)
                if k in seen or english:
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
