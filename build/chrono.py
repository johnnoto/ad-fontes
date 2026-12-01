"""Place dictionary senses in time from the authors each sense cites.

Nothing here writes a definition. Every gloss is the dictionary's own wording; this module only reads which
authors a sense cites, looks up when they wrote (build/data/*_authors.tsv) and summarizes:

  {"g":  headline gloss: the dictionary's first glosses from senses attested by AD 200,
   "f":  [abbrev, name, year] of the earliest dated citation,
   "p":  {period: number of citations},
   "n":  number of dated citations,
   "s":  [{"n": sense number, "l": level, "g": gloss, "a": [[abbrev, year], ...], "y": earliest year, "late": 1?}]}

Periods (Greek):  A archaic (to 480 BC), C classical (to 323 BC), H Hellenistic (to 31 BC), R Roman (to AD 200),
                  L later (after AD 200).
Periods (Latin):  O old Latin (to 100 BC), C classical (to AD 14), R early imperial (to AD 200), L later.
"""
import os
import re

STOP = set("""about above across after against along among around because before behind below beside between
beyond during except from into like near onto over since than that them then there these they this those through
till toward towards under until upon what when where which while whom whose with within without also only even
thus very much more most some such each both either neither other another same self itself oneself one""".split())
HERE = os.path.dirname(os.path.abspath(__file__))
CUTOFF = 200


def load_dates(name):
    authors, titles = {}, {}
    for line in open(os.path.join(HERE, "data", name), encoding="utf-8"):
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.rstrip("\n").split("\t")
        if len(parts) < 4:
            continue
        key, full, a, b = parts[0].strip(), parts[1].strip(), int(parts[2]), int(parts[3])
        rec = (full, a, b, (a + b) // 2)
        if key.startswith("title:"):
            titles[key[6:]] = rec
        else:
            authors[key] = rec
    return authors, titles


GREEK_PERIODS = [("A", -480), ("C", -323), ("H", -31), ("R", CUTOFF), ("L", 10 ** 6)]
LATIN_PERIODS = [("O", -100), ("C", 14), ("R", CUTOFF), ("L", 10 ** 6)]


def period(year, table):
    for code, upto in table:
        if year <= upto:
            return code
    return table[-1][0]


def _text(el):
    return "".join(el.itertext())


def _tag(el):
    return el.tag.split("}")[-1]


class Dater:
    """Resolves a dictionary's citations to (abbrev, name, year), carrying "Id."/bare titles over from the last author."""

    def __init__(self, table_file, periods, same=("Id.", "id.", "ib.", "Ib.", "ibid.")):
        self.authors, self.titles = load_dates(table_file)
        self.periods = periods
        self.same = set(same)

    def learn_ids(self, pairs):
        """pairs: (work id, author abbreviation) seen together; lets a citation by title alone find its author."""
        self.ids = {}
        votes = {}
        for wid, abbr in pairs:
            votes.setdefault(wid, {}).setdefault(abbr, 0)
            votes[wid][abbr] += 1
        for wid, v in votes.items():
            abbr = max(v, key=v.get)
            if abbr in self.authors:
                self.ids[wid] = abbr

    def resolve(self, author, title, last, wid=None):
        if not author and wid and getattr(self, "ids", None) and wid in self.ids and not (title and title.strip() in self.titles):
            author = self.ids[wid]
        if author:
            author = author.strip()
            if author in self.same:
                return last
            rec = self.authors.get(author) or self.authors.get(author.rstrip(".") + ".")
            return (author, rec) if rec else (author, None)
        if title:
            title = title.strip()
            rec = self.titles.get(title)
            if rec:
                return (title, rec)
        return last


GRAM_LA = re.compile(r"^(gen|abl|acc|dat|nom|voc|plur|sing|sc|cf|v|lit|fig|trop|absol|act|pass|dep|perf|sup|part|adv|comp|"
                     r"pron|gerund|subst|adj|neutr|masc|fem|esp|poet|i\. ?e|e\. ?g|q\. ?v|id|ib|al|freq|rare|class|"
                     r"post-class|ante-class|eccl|late lat|in gen|in sing|in plur|with|without|by|of|to)\b\.?", re.I)


def summarize(entry, dater, gloss_tags=("i",), gloss_attr=None, sense_tag="sense", max_cites=8, gloss_len=110,
              skip=None, max_glosses=4):
    """entry: an ElementTree element for one dictionary entry. Returns the summary dict (or None if no senses)."""
    last = None
    senses = []
    counts = {}
    first = None
    dated = 0
    current = {"n": "", "l": 0, "g": [], "a": [], "y": None, "seen": set()}

    def is_gloss(el):
        if _tag(el) not in gloss_tags:
            return False
        if gloss_attr:
            k, v = gloss_attr
            return el.get(k) == v
        return True

    def walk(el, sense, in_cite=False):
        nonlocal last, first, dated
        for ch in el:
            t = _tag(ch)
            if t == sense_tag:
                continue  # senses are handled at top level
            if t == "bibl":
                author = title = None
                for b in ch.iter():
                    bt = _tag(b)
                    if bt == "author" and author is None:
                        author = _text(b)
                    elif bt == "title" and title is None:
                        title = _text(b)
                m = re.search(r"(tlg|phi|stoa)[,:]?(\d{4})", ch.get("n") or "")
                res = dater.resolve(author, title, last, (m.group(1) + m.group(2)) if m else None)
                if res:
                    last = res
                    abbr, rec = res
                    if rec:
                        year = rec[3]
                        dated += 1
                        p = period(year, dater.periods)
                        counts[p] = counts.get(p, 0) + 1
                        if first is None or year < first[2]:
                            first = [abbr, rec[0], year]
                        if abbr not in sense["seen"]:
                            sense["seen"].add(abbr)
                            sense["a"].append([abbr, year])
                        if sense["y"] is None or year < sense["y"]:
                            sense["y"] = year
                continue
            if t == "author":
                res = dater.resolve(_text(ch), None, last)
                if res and res[1]:
                    last = res
                continue
            if t in ("cit", "quote", "foreign"):
                walk(ch, sense, True)
                continue
            if not in_cite and is_gloss(ch):
                g = re.sub(r"\s+", " ", _text(ch)).strip(" ,;:.()")
                if (g and len(g) > 3 and g.lower() not in STOP and not (skip and skip.match(g))
                        and g.lower() not in (x.lower() for x in sense["g"])
                        and len(sense["g"]) < max_glosses and len("; ".join(sense["g"])) < gloss_len):
                    sense["g"].append(g)
            walk(ch, sense, in_cite)

    numbers = {}
    head = current
    for ch in list(entry):
        if _tag(ch) == sense_tag:
            lv = int(ch.get("level") or 1)
            n = (ch.get("n") or "").strip()
            numbers[lv] = n
            for deeper in [k for k in numbers if k > lv]:
                del numbers[deeper]
            path = ".".join(numbers[k] for k in sorted(numbers) if numbers[k])
            s = {"n": path, "l": lv, "g": [], "a": [], "y": None, "seen": set()}
            walk(ch, s)
            senses.append(s)
        else:
            # citations in the head of the entry count for the word as a whole
            walk(_Wrap(ch), head)
    out_senses = []
    for s in senses:
        if not s["g"] and not s["a"]:
            continue
        rec = {"n": s["n"], "l": s["l"], "g": "; ".join(s["g"])[: gloss_len + 40], "a": s["a"][:max_cites]}
        if s["y"] is not None:
            rec["y"] = s["y"]
            if s["y"] > CUTOFF:
                rec["late"] = 1
        out_senses.append(rec)
    if not out_senses and not head["a"]:
        return None
    early = [s for s in out_senses if s.get("g") and not s.get("late")]
    heads = []
    if early:
        min_level = min(s["l"] for s in early)
        for depth in (0, 1):
            for s in early:
                if s["l"] == min_level + depth:
                    g = s["g"].split("; ")[0]
                    if g and g not in heads:
                        heads.append(g)
                if len(heads) >= 6:
                    break
            if len(heads) >= 3:
                break
    return {"g": "; ".join(heads[:6]), "f": first, "p": counts, "n": dated, "s": out_senses,
            "h": head["a"][:max_cites]}


class _Wrap:
    """Lets the walker treat one non-sense child (and its tail-less subtree) as a container."""

    def __init__(self, el):
        self.el = el
        self.tag = "wrap"

    def __iter__(self):
        return iter([self.el])


def learn_ids_from_files(dater, files, pattern):
    """Teach the dater which author abbreviation goes with each work id cited in these files."""
    pairs = []
    rx = re.compile(pattern)
    for f in files:
        for m in rx.finditer(open(f, encoding="utf-8").read()):
            pairs.append((m.group(1), m.group(2).strip()))
    dater.learn_ids(pairs)
    return dater


def write_authors(outdir):
    """authors.json for the site: {"grc": {abbrev: [name, from, to]}, "la": {...}} (titles included)."""
    import json
    res = {}
    for lang, fname in (("grc", "greek_authors.tsv"), ("la", "latin_authors.tsv")):
        authors, titles = load_dates(fname)
        res[lang] = {k: [v[0], v[1], v[2]] for k, v in {**titles, **authors}.items()}
    with open(os.path.join(outdir, "authors.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
