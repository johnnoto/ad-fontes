"""Compile the Ad Fontes Translation (translation/adf/<Book>/<ch>.adf) into site data.

Runs on its own after build_data.py (python3 build/adf.py [--out site/data]) and is called at the end of it.
Checks that every link points at a real original word and reports what is missing."""
import glob
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TID, NAME = "adf", "Ad Fontes Translation"
VERSE = re.compile(r"^(\d+)\s+(.*)$")
TOKEN = re.compile(r"([^\s\[]*)\[([^\]]+)\]\{([\d,\s]+)\}([^\w\s\[{]*)|([^\s{]+?)\{([\d,\s]+)\}([^\w\s\[{]*)|([^\s{]+?)(?=\s|$|[^\s{]+?\{)|(\S+)")


def parse_line(text):
    """Returns tokens (with trailing spaces) and links (-1, int or [ints])."""
    t, a = [], []
    for m in TOKEN.finditer(text):
        glued = m.end() < len(text) and not text[m.end()].isspace()
        if m.group(2) is not None:
            words = m.group(2).split()
            words[0] = m.group(1) + words[0]
            words[-1] += m.group(4)
            links = _links(m.group(3))
        elif m.group(5) is not None:
            words, links = [m.group(5) + m.group(7)], _links(m.group(6))
        else:
            # bracketed words without a link are supplied words: drop the brackets
            w = (m.group(8) or m.group(9)).replace("[", "").replace("]", "")
            if not w:
                continue
            words, links = [w], -1
        for k, w in enumerate(words):
            t.append(w + ("" if glued and k == len(words) - 1 else " "))
            a.append(links)
    if t:
        t[-1] = t[-1].rstrip()
    return t, a


def _links(s):
    xs = sorted({int(x) for x in s.replace(" ", "").split(",") if x})
    return xs[0] if len(xs) == 1 else xs


def parse_file(path):
    verses, last = {}, None
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        if line.startswith(">"):
            if last is None:
                raise ValueError(f"{path}:{n}: note before any verse")
            verses[last].setdefault("n", []).append(line[1:].strip())
            continue
        m = VERSE.match(line)
        if not m:
            raise ValueError(f"{path}:{n}: expected '<verse> text' or '> note'")
        last = int(m.group(1))
        t, a = parse_line(m.group(2))
        verses[last] = {"t": t, "a": a}
    return verses


def check_books(out, books, chapters=None):
    """Validate translation files without writing anything. Returns a list of problems."""
    problems = []
    for code in books:
        for path in sorted(glob.glob(os.path.join(ROOT, "translation", TID, code, "*.adf")), key=lambda p: int(os.path.splitext(os.path.basename(p))[0])):
            ch = int(os.path.splitext(os.path.basename(path))[0])
            if chapters and ch not in chapters:
                continue
            src = json.load(open(os.path.join(out, code, f"{ch}.json"), encoding="utf-8"))
            try:
                verses = parse_file(path)
            except ValueError as e:
                problems.append(str(e))
                continue
            for v in src["verses"]:
                n = len(v["w"]) if "w" in v else len(v.get("lt", []))
                rec = verses.get(v["v"])
                if rec is None:
                    problems.append(f"{code} {ch}:{v['v']} missing")
                    continue
                used = set()
                for lk in rec["a"]:
                    for i in ([] if lk == -1 else lk if isinstance(lk, list) else [lk]):
                        used.add(i)
                        if i >= n:
                            problems.append(f"{code} {ch}:{v['v']} links to word {i}, but the verse has {n} words (0–{n - 1})")
                if "w" in v:
                    skipped = [f"{i}:{w[2]}" for i, w in enumerate(v["w"]) if i not in used and "obj." not in w[2] and not w[2].startswith("<")]
                else:
                    skipped = [f"{i}:{t[0]}" for i, t in enumerate(v.get("lt", [])) if i not in used]
                if len(skipped) > max(1, n // 6):
                    problems.append(f"{code} {ch}:{v['v']} many original words have no English: {', '.join(skipped)}")
            extra = sorted(set(verses) - {v["v"] for v in src["verses"]})
            if extra:
                problems.append(f"{code} {ch}: verse numbers not in the original: {extra}")
    return problems


def compile_all(out):
    index_path = os.path.join(out, "index.json")
    index = json.load(open(index_path, encoding="utf-8"))
    sections = {b["code"]: b["section"] for b in index["books"]}
    problems, done, nverses = [], set(), 0
    for path in sorted(glob.glob(os.path.join(ROOT, "translation", TID, "*", "*.adf"))):
        code = os.path.basename(os.path.dirname(path))
        ch = os.path.splitext(os.path.basename(path))[0]
        src = json.load(open(os.path.join(out, code, f"{ch}.json"), encoding="utf-8"))
        sizes = {v["v"]: len(v["w"]) if "w" in v else len(v.get("lt", [])) for v in src["verses"]}
        glosses = {v["v"]: [w[2] for w in v["w"]] for v in src["verses"] if "w" in v}
        verses = parse_file(path)
        for v, rec in verses.items():
            if v not in sizes:
                problems.append(f"{code} {ch}:{v} is not a verse in the original")
                continue
            for lk in rec["a"]:
                for i in ([] if lk == -1 else lk if isinstance(lk, list) else [lk]):
                    if i >= sizes[v]:
                        problems.append(f"{code} {ch}:{v} links to word {i}, but the verse has {sizes[v]} words")
            used = set()
            for lk in rec["a"]:
                used |= set([] if lk == -1 else lk if isinstance(lk, list) else [lk])
            skipped = [f"{i}:{g}" for i, g in enumerate(glosses.get(v, [])) if i not in used and "obj." not in g and not g.startswith("<")]
            if skipped:
                problems.append(f"{code} {ch}:{v} original words with no English: {', '.join(skipped)}")
        missing = sorted(set(sizes) - set(verses))
        if missing:
            # an unfinished chapter is not published: the reader falls back to another translation
            problems.append(f"{code} {ch}: unfinished, not published (missing verses {missing[:5]}{'…' if len(missing) > 5 else ''})")
            stale = os.path.join(out, "en", TID, code, f"{ch}.json")
            if os.path.exists(stale):
                os.remove(stale)
            continue
        os.makedirs(os.path.join(out, "en", TID, code), exist_ok=True)
        with open(os.path.join(out, "en", TID, code, f"{ch}.json"), "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in verses.items()}, f, ensure_ascii=False, separators=(",", ":"))
        done.add(sections.get(code))
        nverses += len(verses)
    for sec in ("ot", "nt", "dc"):
        lst = [t for t in index.get("translations", {}).get(sec, []) if t[0] != TID]
        if sec in done:
            lst.insert(0, [TID, NAME, 2])
        index.setdefault("translations", {})[sec] = lst
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Ad Fontes Translation: {nverses} verses compiled")
    for p in problems:
        print("  " + p)
    return not any("links to word" in p or "not a verse" in p for p in problems)


if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else os.path.join(ROOT, "site", "data")
    if "--check" in sys.argv:
        # python3 build/adf.py --check Gen [first_chapter last_chapter]   (checks only, writes nothing)
        args = sys.argv[sys.argv.index("--check") + 1:]
        chs = set(range(int(args[1]), int(args[2]) + 1)) if len(args) >= 3 else None
        probs = check_books(out, args[0].split(","), chs)
        print("\n".join(probs) if probs else "OK: no problems found")
        sys.exit(1 if probs else 0)
    sys.exit(0 if compile_all(out) else 1)
