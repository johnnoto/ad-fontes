#!/usr/bin/env python3
"""Build the static data files for Ad Fontes.

Usage:
    python3 build/build_data.py --src sources --out site/data

Expected layout of --src (fetch_sources.sh creates it):
    STEPBible-Data/       github.com/STEPBible/STEPBible-Data   (Hebrew OT, Greek NT, lexicons, versification)
    lxx-swete/            github.com/jtauber/lxx-swete           (Septuagint, Swete)
    english/*.csv         github.com/scrollmapper/bible_databases (KJV, YLT, KJVA, JPS fallback)
    sefaria/<Book>.json   Sefaria export, JPS 1917 (optional; preferred over english/JPS.csv)

Output (all JSON):
    index.json                    book list + chapter counts + source credits
    <Book>/<chapter>.json         one file per chapter
    lex/H/<nn>.json, lex/G/<nn>.json   lexicon shards keyed by extended Strong's number
"""
import argparse
import csv
import glob
import html
import json
import os
import re
import sys
import unicodedata
from collections import Counter, OrderedDict, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from books import BOOKS, BY_CODE  # noqa: E402

REF_RE = re.compile(r"^([1-3]?[A-Za-z]{2,3})\.(\d+)\.(\d+)")


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- Hebrew OT (TAHOT)

def parse_tahot(src):
    """Returns {(book, ch, v): {"eng": [(ch, v), ...], "w": [word, ...]}} in Hebrew versification."""
    files = sorted(glob.glob(os.path.join(src, "STEPBible-Data", "Translators Amalgamated OT+NT", "TAHOT *.txt")))
    verses = OrderedDict()
    line_re = re.compile(r"^([1-3]?[A-Za-z]{2,3})\.(\d+)\.(\d+)(?:\((\d+)\.(\d+)\))?#(\d+)=(\S+)$")
    for path in files:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line or line[0] in "# \t\n" or "=" not in line[:30]:
                    continue
                cols = line.rstrip("\n").split("\t")
                m = line_re.match(cols[0])
                if not m:
                    continue
                book, ech, ev, hch, hv, _wn, wtype = m.groups()
                # L = Leningrad, Q = Qere, R = restored text. Skip X (LXX reconstruction) etc.
                if wtype[0] not in "LQR":
                    continue
                ech, ev = int(ech), int(ev)
                hch, hv = (int(hch), int(hv)) if hch else (ech, ev)
                heb, translit, gloss, strongs, morph = cols[1], cols[2], cols[3], cols[4], cols[5]
                key = (book, hch, hv)
                rec = verses.get(key)
                if rec is None:
                    rec = verses[key] = {"eng": [], "w": []}
                if (ech, ev) not in rec["eng"]:
                    rec["eng"].append((ech, ev))
                # Hebrew: "/" separates morphemes, "\" precedes punctuation (sof pasuq, maqaf, paseq)
                core, _, punct = heb.partition("\\")
                punct = punct.replace("\\", "")
                strong_core = strongs.split("\\")[0]
                word = {
                    "h": core,                      # segmented Hebrew (with "/")
                    "p": punct,                     # trailing punctuation
                    "t": translit,
                    "g": gloss.strip(),             # segmented gloss (with "/")
                    "s": strong_core,               # segmented Strong's, root in {braces}
                    "m": morph,
                }
                if wtype[0] == "Q":
                    word["q"] = 1                   # follows the Qere (marginal reading)
                rec["w"].append(word)
    log(f"TAHOT: {len(verses)} verses")
    return verses


# ---------------------------------------------------------------- Greek NT (TAGNT, Textus Receptus)

VAR_RE = re.compile(
    r"(?P<form>[^;()]+?)\s*\((?P<code>[A-Za-z])=(?P<tr>[^)]*)\)\s*(?P<gloss>.*?)\s+-\s+"
    r"(?P<strong>G\d+[A-Za-z]?)=(?P<morph>\S+)\s+in:\s*(?P<eds>[A-Za-z0-9+]+)"
)


def has_tr(eds):
    return "TR" in eds.split("+")


GREEK_WORD = re.compile(r"[Ͱ-Ͽἀ-῿’᾽']+")


def gnorm(s):
    """Normalize Greek for comparison: no accents/breathings, lowercase, final sigma -> sigma."""
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()
    return re.sub(r"[^α-ω]", "", s.replace("ς", "σ"))


class GreekForms:
    """Corpus-wide knowledge from TAGNT used to accent and gloss Robinson's unaccented TR words."""

    def __init__(self):
        self.accent = defaultdict(lambda: defaultdict(int))   # key -> accented form -> count
        self.gloss = defaultdict(lambda: defaultdict(int))    # (strong, morph) -> gloss -> count
        self.gloss_s = defaultdict(lambda: defaultdict(int))  # strong -> gloss -> count
        self.lemma = {}                                       # strong -> lemma

    def add_form(self, form, strong="", morph="", n=1):
        sb = strong[:5]
        for tok in GREEK_WORD.findall(form):
            k = gnorm(tok)
            if not k:
                continue
            tok = tok.replace("\u2019", "\u1FBD")
            for key in ((k, sb, morph), (k, sb), (k,)):
                self.accent[key][tok] += n

    def best_form(self, norm, strong="", morph=""):
        for key in ((norm, strong[:5], morph), (norm, strong[:5]), (norm,)):
            d = self.accent.get(key)
            if d:
                return max(d.items(), key=lambda x: x[1])[0]
        return None

    def best_gloss(self, strong, morph):
        for d in (self.gloss.get((strong, morph)), self.gloss_s.get(strong), self.gloss_s.get(strong[:5])):
            if d:
                return max(d.items(), key=lambda x: x[1])[0]
        return ""


def parse_tagnt(src, forms):
    """Returns {(book, ch, v): [word, ...]} containing only words of the Textus Receptus."""
    files = sorted(glob.glob(os.path.join(src, "STEPBible-Data", "Translators Amalgamated OT+NT", "TAGNT *.txt")))
    verses = OrderedDict()
    # "[c.v]" gives the KJV/TR verse number where it differs from the critical-edition number
    line_re = re.compile(r"^([1-3]?[A-Za-z]{2,3})\.(\d+)\.(\d+)(?:\{[^}]*\}|\([^)]*\)|\[(\d+)\.(\d+)\])?#(\d+)=(\S+)$")
    substituted = dropped = 0
    for path in files:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                cols = line.rstrip("\n").split("\t")
                if line_re.match(cols[0]) and len(cols) > 7:
                    strong, _, morph = cols[3].partition("=")
                    forms.add_form(cols[1].partition(" (")[0], strong, morph, 3)
                    for vm in VAR_RE.finditer(cols[6]):
                        forms.add_form(vm.group("form"), vm.group("strong"), vm.group("morph"))
                    for sp in cols[7].split(";"):
                        forms.add_form(sp.partition(":")[2] or sp, strong, morph)
                    eng = re.sub(r"^\{\d+\.\d+\}\s*", "", cols[2]).strip()
                    if eng:
                        forms.gloss[(strong, morph)][eng] += 1
                        forms.gloss_s[strong][eng] += 1
                        forms.gloss_s[strong[:5]][eng] += 1
                    lem = cols[4].partition("=")[0]
                    if lem:
                        forms.lemma.setdefault(strong, lem)
                        forms.lemma.setdefault(strong[:5], lem)
    for path in files:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                cols = line.rstrip("\n").split("\t")
                m = line_re.match(cols[0])
                if not m or len(cols) < 6:
                    continue
                book, ch, v = m.group(1), int(m.group(2)), int(m.group(3))
                if m.group(4):
                    ch, v = int(m.group(4)), int(m.group(5))
                greek, english, sg, lemgloss, eds = cols[1], cols[2], cols[3], cols[4], cols[5]
                variants = (cols[6] if len(cols) > 6 else "")
                form, _, tr = greek.partition(" (")
                tr = tr.rstrip(")")
                strong, _, morph = sg.partition("=")
                lemma, _, lgloss = lemgloss.partition("=")
                if not has_tr(eds):
                    # The TR may still have this word in a different form (a variant reading)
                    hit = None
                    for vm in VAR_RE.finditer(variants):
                        if has_tr(vm.group("eds")):
                            hit = vm
                            break
                    if not hit:
                        dropped += 1
                        continue
                    substituted += 1
                    form = hit.group("form").strip()
                    tr = hit.group("tr")
                    english = hit.group("gloss")
                    strong, morph = hit.group("strong"), hit.group("morph")
                    lemma = ""  # lemma differs; the lexicon supplies it from the Strong's number
                else:
                    # TR may spell the same word differently (e.g. Δαβίδ for Δαυίδ)
                    spell = cols[7] if len(cols) > 7 else ""
                    for entry in spell.split(";"):
                        eds_s, _, alt = entry.partition(":")
                        if alt.strip() and has_tr(eds_s.strip().lstrip("+")):
                            punct = re.sub(r"^[^\s,.;·:!?]*", "", form)
                            form = alt.strip() + punct
                            break
                # Strip editorial double brackets used by critical editions (e.g. Jhn 7:53-8:11)
                form = form.replace("[[", "").replace("]]", "").replace("[", "").replace("]", "").strip()
                english = re.sub(r"^\{\d+\.\d+\}\s*", "", english).strip()
                para = "¶" in form
                form = form.replace("¶", "").strip()
                eds_l = eds.split("+")
                tr_only = not ("NA28" in eds_l or "NA27" in eds_l) or not has_tr(eds)
                for i, part in enumerate(form.split()):
                    w = {"h": part, "t": tr if i == 0 else "", "g": english if i == 0 else "", "s": strong, "m": morph}
                    if tr_only:
                        w["x"] = 1  # less-proofed TR-only reading: eligible for accent correction
                    if lemma:
                        w["l"] = lemma
                    if para and i == len(form.split()) - 1:
                        w["para"] = 1
                    verses.setdefault((book, ch, v), []).append(w)
    log(f"TAGNT/TR: {len(verses)} verses, {substituted} TR variant forms substituted, {dropped} non-TR words dropped")
    return verses


BETA = dict(zip("abgdezhqiklmnxoprsvtufcyw", "αβγδεζηθικλμνξοπρσςτυφχψω"))
ROBINSON_FILES = {
    "Mat": "MT", "Mrk": "MR", "Luk": "LU", "Jhn": "JOH", "Act": "AC", "Rom": "RO", "1Co": "1CO", "2Co": "2CO",
    "Gal": "GA", "Eph": "EPH", "Php": "PHP", "Col": "COL", "1Th": "1TH", "2Th": "2TH", "1Ti": "1TI", "2Ti": "2TI",
    "Tit": "TIT", "Phm": "PHM", "Heb": "HEB", "Jas": "JAS", "1Pe": "1PE", "2Pe": "2PE", "1Jn": "1JO", "2Jn": "2JO",
    "3Jn": "3JO", "Jud": "JUDE", "Rev": "RE",
}


def parse_robinson_tr(src):
    """Robinson's parsed TR (unaccented beta code). Where Stephanus 1550 and Scrivener 1894 differ
    ('| A | B |') we keep B = Scrivener. Returns {(book, ch, v): [(greek, strong, morph), ...]}."""
    out = {}
    d = os.path.join(src, "greektext-textus-receptus", "parsed")
    if not os.path.isdir(d):
        return out
    for code, stem in ROBINSON_FILES.items():
        p = os.path.join(d, stem + ".UTR")
        if not os.path.exists(p):
            continue
        text = open(p, encoding="ascii", errors="replace").read().replace("\r", "")
        text = re.sub(r"\(\d+:\d+\)", " ", text)  # alternative verse numbers in parentheses
        toks = re.findall(r"\d+:\d+|\{[^}]*\}|\||[a-z]+|\d+", text)
        # resolve variants: keep the second branch of | A | B |
        kept, i, state = [], 0, 0
        for t in toks:
            if t == "|":
                state = (state + 1) % 3
                continue
            if state == 1:
                continue
            kept.append(t)
        cur, words = None, None
        for t in kept:
            if re.match(r"^\d+:\d+$", t):
                c, v = map(int, t.split(":"))
                cur = (code, c, v)
                words = out.setdefault(cur, [])
            elif t[0] == "{":
                if words:
                    words[-1][2] = t[1:-1]
            elif t.isdigit():
                if words and words[-1][1] is None:
                    words[-1][1] = "G%04d" % int(t)
            elif words is not None:
                words.append(["".join(BETA.get(ch, ch) for ch in t), None, ""])
    log(f"Robinson TR: {len(out)} verses")
    return out


def conform_to_scrivener(tagnt, robinson, forms):
    """Make each verse's word list follow Scrivener 1894 exactly (Robinson), reusing TAGNT's accented
    words, glosses and parsing wherever the words agree."""
    import difflib
    fixed = 0
    for key, rwords in robinson.items():
        twords = tagnt.get(key, [])
        a = [gnorm(w["h"]) for w in twords]
        b = [gnorm(w[0]) for w in rwords]
        if a == b:
            continue
        sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
        new = []
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                new.extend(twords[i1:i2])
                continue
            for j in range(j1, j2):
                g, strong, morph = rwords[j]
                strong = strong or ""
                form = forms.best_form(b[j], strong, morph) or g
                # carry punctuation from the TAGNT word this replaces, if any
                k = i1 + (j - j1)
                if op == "replace" and k < i2:
                    punct = re.sub(r"^[^\s,.;·:!?]*", "", twords[k]["h"])
                    form += punct
                w = {"h": form, "t": "", "g": forms.best_gloss(strong, morph), "s": strong, "m": morph, "x": 1}
                if strong in forms.lemma:
                    w["l"] = forms.lemma[strong]
                new.append(w)
            fixed += 1
        tagnt[key] = new
    log(f"Scrivener conformance: {fixed} edits")


GRAVE_TO_ACUTE = {"\u0300": "\u0301"}


def acute(s):
    return unicodedata.normalize("NFC", "".join(GRAVE_TO_ACUTE.get(c, c) for c in unicodedata.normalize("NFD", s)))


def fix_rare_accents(tagnt, forms):
    """TR-only words in TAGNT are less proofed (e.g. ἕν for ἐν at 1Jn 5:7). If a word's accentuation
    (ignoring grave/acute alternation) is used in <1% of that word's occurrences, use the usual form."""
    fixed = []
    for key, words in tagnt.items():
        for w in words:
            if not w.pop("x", None):
                continue
            toks = GREEK_WORD.findall(w["h"])
            if len(toks) != 1:
                continue
            tok = toks[0]
            d = forms.accent.get((gnorm(tok), w["s"][:5], w["m"])) or forms.accent.get((gnorm(tok), w["s"][:5]))
            if not d:
                continue
            total = sum(d.values())
            same = sum(n for f, n in d.items() if acute(f).lower() == acute(tok).lower())
            if total >= 50 and same / total < 0.01:
                best = max(d.items(), key=lambda x: x[1])[0]
                if tok[0].isupper():
                    best = best[0].upper() + best[1:]
                fixed.append((key, tok, best))
                w["h"] = w["h"].replace(tok, best)
    log(f"accent corrections: {len(fixed)} e.g. {fixed[:6]}")


# ---------------------------------------------------------------- Septuagint (Swete)

def parse_swete(src):
    """Returns {(swete_stem, ch, v): "text"}."""
    out = {}
    for b in BOOKS:
        stem = b[4]
        if not stem:
            continue
        path = os.path.join(src, "lxx-swete", stem + ".txt")
        if not os.path.exists(path):
            log("missing Swete file", path)
            continue
        words = defaultdict(list)
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) < 2:
                    continue
                ref = parts[0]
                words[(int(ref[2:5]), int(ref[5:8]))].append(parts[1])
        for (ch, v), ws in words.items():
            out[(stem, ch, v)] = " ".join(ws)
    log(f"Swete LXX: {len(out)} verses")
    return out


# ---------------------------------------------------------------- Versification Hebrew -> Greek (TVTMS)

SIMPLE_REF = re.compile(r"^([1-3]?[A-Za-z]{2,3})\.(\d+):(\d+)(?:-(\d+))?$")


def parse_tvtms(src, tradition="Greek"):
    """Map (book, hch, hv) -> (book, ch, v) in another tradition ("Greek" or "Latin") using the
    condensed TVTMS table."""
    path = glob.glob(os.path.join(src, "STEPBible-Data", "Versification", "TVTMS*.txt"))[0]
    mapping = {}
    in_data = False
    heb_i = oth_i = None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            cols = [c.strip() for c in line.rstrip("\n").split("\t")]
            first = cols[0]
            if first.startswith("#DataStart(Condensed)"):
                in_data = True
                continue
            if first.startswith("#DataEnd(Condensed)"):
                break
            if not in_data:
                continue
            if (first.startswith("$") and len([c for c in cols if c]) >= 4) or first == "BIBLES":
                heb_i = oth_i = None
                for i, c in enumerate(cols):
                    if heb_i is None and c.startswith("Hebrew"):
                        heb_i = i
                    if oth_i is None and c.startswith(tradition):
                        oth_i = i
                continue
            if first.startswith("$"):
                heb_i = oth_i = None
                continue
            if heb_i is None or oth_i is None or first.startswith("TEST") or not first or first.startswith("'"):
                continue
            if max(heb_i, oth_i) >= len(cols):
                continue
            hm, gm = SIMPLE_REF.match(cols[heb_i]), SIMPLE_REF.match(cols[oth_i])
            if not hm or not gm:
                continue
            hb, hc, hv1, hv2 = hm.group(1), int(hm.group(2)), int(hm.group(3)), int(hm.group(4) or hm.group(3))
            gb, gc, gv1, gv2 = gm.group(1), int(gm.group(2)), int(gm.group(3)), int(gm.group(4) or gm.group(3))
            if hv2 - hv1 != gv2 - gv1:
                continue
            for k in range(hv2 - hv1 + 1):
                key = (hb, hc, hv1 + k)
                if key not in mapping:
                    mapping[key] = (gb, gc, gv1 + k)
    log(f"TVTMS: {len(mapping)} Hebrew->{tradition} verse mappings")
    return mapping


# ---------------------------------------------------------------- English

def load_csv_bible(path):
    """scrollmapper CSV -> {(book_name, ch, v): text}"""
    out = {}
    if not os.path.exists(path):
        log("missing", path)
        return out
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            t = (r.get("Text") or "").strip()
            if t:
                out[(r["Book"], int(r["Chapter"]), int(r["Verse"]))] = t
    return out


def restore_jps(text):
    """The CrossWire JPS 1917 module substitutes 'G-d', 'L-rd' and 'HaShem'. Restore the 1917 wording."""
    t = text.replace("G-d", "God").replace("L-rd", "Lord")
    t = re.sub(r"\bLord HaShem\b", "Lord GOD", t)
    t = re.sub(r"\bHaShem HaShem\b", "LORD, LORD", t)

    def repl(m):
        before = t[: m.start()]
        after = t[m.end():]
        prev = before.rstrip()
        at_start = (not prev) or prev[-1] in ".;:!?'\"(‘“"
        if prev.endswith(" O") or prev == "O":
            return "LORD"
        if at_start:
            nxt = after.lstrip()
            if nxt.startswith(",") and not re.match(r",\s*(the|thy|my|our|your|his|who|which|that)\b", nxt):
                return "LORD"
            return "The LORD"
        return "the LORD"

    t = re.sub(r"HaShem", repl, t)
    t = t.replace("the LORD's", "the LORD's")
    return t


class TagStripper:
    """Strip HTML, dropping Sefaria footnotes (<sup class="footnote-marker"> and <i class="footnote">)."""

    TAG = re.compile(r"<(/?)([a-zA-Z0-9]+)([^>]*)>")

    @classmethod
    def strip(cls, s):
        out, pos, skip_depth, stack = [], 0, 0, []
        for m in cls.TAG.finditer(s):
            if skip_depth == 0:
                out.append(s[pos:m.start()])
            pos = m.end()
            closing, tag, attrs = m.group(1), m.group(2).lower(), m.group(3)
            if tag == "br":
                if skip_depth == 0:
                    out.append(" ")
                continue
            if not closing:
                is_note = "footnote" in attrs
                if skip_depth or is_note:
                    skip_depth += 1
                stack.append(tag)
            else:
                if stack:
                    stack.pop()
                if skip_depth:
                    skip_depth -= 1
        if skip_depth == 0:
            out.append(s[pos:])
        return re.sub(r"\s+", " ", html.unescape("".join(out))).strip()


def load_sefaria_jps(src):
    """Optional: {(sefaria_title, ch, v): text} from Sefaria's JPS 1917 export files."""
    out = {}
    d = os.path.join(src, "sefaria")
    if not os.path.isdir(d):
        return out
    for b in BOOKS:
        title = b[6]
        if not title:
            continue
        p = os.path.join(d, title + ".json")
        if not os.path.exists(p):
            continue
        try:
            data = json.load(open(p, encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            log("bad sefaria file", p, e)
            continue
        for ci, chap in enumerate(data.get("text", []), 1):
            if isinstance(chap, str):
                chap = [chap]
            for vi, verse in enumerate(chap, 1):
                if isinstance(verse, list):
                    verse = " ".join(x for x in verse if isinstance(x, str))
                t = TagStripper.strip(verse or "")
                if t:
                    out[(title, ci, vi)] = t
    log(f"Sefaria JPS 1917: {len(out)} verses")
    return out


# ---------------------------------------------------------------- Lexicons

def parse_lexicon(path):
    """TBESH/TBESG -> {dStrong: [lemma, translit, morph, gloss, meaning_html]}"""
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8 or not re.match(r"^[HG]\d{4}", cols[0]):
                continue
            dstrong = cols[1].split()[0] if cols[1].strip() else cols[0]
            if not re.match(r"^[HG]\d{4}[A-Za-z]?$", dstrong):
                continue
            meaning = cols[7].strip()
            meaning = re.sub(r"<ref='[^']*'>(.*?)</ref>", r"\1", meaning)
            meaning = re.sub(r"<BR\s*/?>", "<br>", meaning, flags=re.I)
            entry = [cols[3].strip(), cols[4].strip(), cols[5].strip(), cols[6].strip(), meaning]
            out.setdefault(dstrong, entry)
            base = dstrong[:5]
            out.setdefault(base, entry)  # plain Strong's fallback (first sense)
    return out


def write_lexicon(lex, letter, outdir):
    shards = defaultdict(dict)
    for k, v in lex.items():
        n = int(k[1:5])
        shards[n // 100][k] = v
    d = os.path.join(outdir, "lex", letter)
    os.makedirs(d, exist_ok=True)
    for sh, entries in shards.items():
        with open(os.path.join(d, f"{sh:02d}.json"), "w", encoding="utf-8") as fh:
            json.dump(entries, fh, ensure_ascii=False, separators=(",", ":"))
    log(f"lexicon {letter}: {len(lex)} entries in {len(shards)} shards")


# ---------------------------------------------------------------- Helpers

def strip_marks(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()


def compact_word(w):
    w.pop("x", None)
    """Word -> array [text, translit, gloss, strongs, morph, flags] to keep files small."""
    flags = ""
    if w.get("q"):
        flags += "q"
    if w.get("para"):
        flags += "P"
    arr = [w["h"], w.get("t", ""), w.get("g", ""), w.get("s", ""), w.get("m", ""), w.get("p", ""), flags]
    if w.get("l"):
        arr.append(w["l"])
    while arr and arr[-1] == "":
        arr.pop()
    return arr


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------- Main build

POSSESSIVE = {"his", "her", "your", "my", "our", "their", "its", "thy", "thine", "him", "them", "me", "us", "you"}
HEB_FUNCTION = {"and", "the", "in", "to", "for", "from", "with", "of", "like", "as", "when", "on", "by", "a", "an",
                "at", "into", "upon", "so", "but", "then", "that", "how", "is", "are", "be", "was", "o"}


def root_strong(w, testament):
    """Base Strong's number of a word's root (H1234 / G1234), skipping Hebrew prefix codes (H9xxx)."""
    segs = (w.get("s") or "").split("/")
    if testament == "ot":
        main = next((x for x in segs if "{" in x), None) or next((x for x in segs if re.match(r"H\d", x) and not x.startswith("H9")), "")
    else:
        main = segs[0]
    m = re.search(r"([HG])(\d+)", main)
    return f"{m.group(1)}{int(m.group(2)):04d}" if m else None


def aligned_renderings(aligned):
    """{(verse key): {"t","a"}} -> {(verse key, word index): english phrase}"""
    out = {}
    for key, rec in aligned.items():
        if not isinstance(rec, dict):
            continue
        per = defaultdict(list)
        for ti, a in enumerate(rec["a"]):
            for wi in ([a] if isinstance(a, int) else a):
                if wi is not None and wi >= 0:
                    per[wi].append(ti)
        for wi, tis in per.items():
            words = [re.sub(r"[^\w’'-]", "", rec["t"][ti]).strip() for ti in tis]
            out[(key, wi)] = " ".join(x for x in words if x)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    src, out = args.src, args.out
    import align
    import lexicons
    import xalign

    tahot = parse_tahot(src)
    forms = GreekForms()
    tagnt = parse_tagnt(src, forms)
    conform_to_scrivener(tagnt, parse_robinson_tr(src), forms)
    fix_rare_accents(tagnt, forms)
    swete = parse_swete(src)
    h2g = parse_tvtms(src, "Greek")
    h2l = parse_tvtms(src, "Latin")

    edir = os.path.join(src, "english")
    kjv = load_csv_bible(os.path.join(edir, "KJV.csv"))
    ylt = load_csv_bible(os.path.join(edir, "YLT.csv"))
    kjva = load_csv_bible(os.path.join(edir, "KJVA.csv"))
    drc = load_csv_bible(os.path.join(edir, "DRC.csv"))
    vul = load_csv_bible(os.path.join(edir, "VulgClementine.csv"))
    cpdv = load_csv_bible(os.path.join(edir, "CPDV.csv"))
    # the Vulgate (and the Catholic versions that follow it) number some NT verses differently
    import versify
    nt_vmap = versify.nt_map(kjv, drc, {b[5] for b in BOOKS if b[3] == "nt"})
    log("NT verses numbered differently in the Vulgate:", len(nt_vmap))
    dc_vmap = versify.book_map(kjva, drc, {b[5] for b in BOOKS if b[3] == "dc"})
    log("Deuterocanonical verses numbered differently in the Vulgate:", len(dc_vmap))
    jps = load_sefaria_jps(src)
    jps_source = "sefaria"
    if len(jps) < 20000:
        log("Sefaria JPS not available -> falling back to CrossWire JPS 1917 with restored divine names")
        raw = load_csv_bible(os.path.join(edir, "JPS.csv"))
        jps = {k: restore_jps(v) for k, v in raw.items()}
        jps_source = "crosswire"

    # ---- word alignments (Clear Bible): English tokens linked to the words we display
    adir = os.path.join(src, "alignments", "data")
    aligned = {}
    if os.path.isdir(adir):
        heb_words = {k: [w["h"].replace("/", "") for w in v["w"]] for k, v in tahot.items()}
        grk_words = {k: [w["h"] for w in v] for k, v in tagnt.items()}
        A = lambda *p: os.path.join(adir, *p)  # noqa: E731
        aligned["bsb_ot"] = align.build_translation(A("eng/alignments/BSB/WLCM-BSB-manual.json"), A("eng/targets/BSB/ot_BSB.tsv"), A("sources/WLCM.tsv"), "ot", heb_words)
        aligned["ylt_ot"] = align.build_translation(A("eng/alignments/YLT/WLC-YLT-manual.json"), A("eng/targets/YLT/ot_YLT.tsv"), A("sources/WLC.tsv"), "ot", heb_words)
        aligned["bsb_nt"] = align.build_translation(A("eng/alignments/BSB/SBLGNT-BSB-manual.json"), A("eng/targets/BSB/nt_BSB.tsv"), A("sources/SBLGNT.tsv"), "nt", grk_words, True)
        aligned["ylt_nt"] = align.build_translation(A("eng/alignments/YLT/SBLGNT-YLT-manual.json"), A("eng/targets/YLT/nt_YLT.tsv"), A("sources/SBLGNT.tsv"), "nt", grk_words, True)
    else:
        log("No alignment data: English will not be word-linked")

    stem_of = {b[0]: b[4] for b in BOOKS}
    lxx_book_of_tvtms = {"Ezk": "Ezk", "Jol": "Jol", "Nam": "Nam", "Sng": "Sng"}

    def lxx_lookup(code, refs):
        stem = stem_of.get(code)
        if not stem:
            return None, None
        for (c, v) in refs:
            t = swete.get((stem, c, v))
            if t:
                return t, f"{c}:{v}"
        return None, None

    # Swete numbers some books like the English Bible (Joel 2:28-32, Zechariah 2, Nehemiah 4, ...),
    # others like the Hebrew. For each book, try both orders of candidates and keep the one under
    # which no Greek verse is claimed by two Hebrew verses.
    def lxx_cands(code, key, eng_first):
        hc, hv = key[1], key[2]
        g = h2g.get(key)
        tv = [(g[1], g[2])] if g and g[0] == lxx_book_of_tvtms.get(code, code) else []
        en = [r for r in tahot[key]["eng"] if r[1] > 0]
        return (en + tv if eng_first else tv + en) + [(hc, hv)]

    lxx_order = {}
    for code, _n, _o, section, stem, _e, _s in BOOKS:
        if section != "ot":
            continue
        keys = [k for k in tahot if k[0] == code]
        scores = []
        for eng_first in (False, True):
            used = Counter()
            for key in keys:
                for (c, v) in lxx_cands(code, key, eng_first):
                    if (stem, c, v) in swete:
                        used[(c, v)] += 1
                        break
            scores.append(sum(n - 1 for n in used.values() if n > 1))
        lxx_order[code] = scores[1] < scores[0]
        if scores[1] < scores[0]:
            log(f"LXX {code}: English-style numbering ({scores[0]} -> {scores[1]} double claims)")

    english = defaultdict(dict)       # translation id -> {(code, c, v): text or {"t","a"}}
    all_chapters = {}                 # code -> {c: [verses]}
    ot_items, nt_items, dc_items = [], [], []
    lxx_used = {}                     # (swete stem, c, v) -> (code, c, v) where it is shown
    index = {"books": [], "jps_source": jps_source}

    for code, name, orig, section, stem, engname, sefname in BOOKS:
        chapters = defaultdict(list)
        if section == "ot":
            for (_, hc, hv) in [k for k in tahot if k[0] == code]:
                key = (code, hc, hv)
                rec = tahot[key]
                engrefs = rec["eng"]
                cands = lxx_cands(code, key, lxx_order.get(code, False))
                lxx, lxxref = lxx_lookup(code, cands)
                lcands = []
                lm = h2l.get(key)
                if lm and lm[0] == code:
                    lcands.append((lm[1], lm[2]))
                if lxxref:
                    lcands.append(tuple(map(int, lxxref.split(":"))))
                lcands += [r for r in engrefs if r[1] > 0] + [(hc, hv)]
                la = next((vul[(engname, c, v)] for (c, v) in lcands if (engname, c, v) in vul), None)
                cp = next((cpdv[(engname, c, v)] for (c, v) in lcands if (engname, c, v) in cpdv), None)
                if cp:
                    english["cpdv"][key] = cp
                if key in aligned.get("bsb_ot", {}):
                    english["bsb"][key] = aligned["bsb_ot"][key]
                if key in aligned.get("ylt_ot", {}):
                    english["ylt"][key] = aligned["ylt_ot"][key]
                if jps.get((sefname, hc, hv)):
                    english["jps"][key] = jps[(sefname, hc, hv)]
                for tag, bible in (("kjv", kjv), ("ylt", ylt)):
                    if tag in english and key in english[tag]:
                        continue
                    parts = [bible.get((engname, c, v)) for (c, v) in engrefs]
                    parts = [p for p in parts if p]
                    if parts:
                        english[tag][key] = " ".join(parts)
                verse = {"v": hv, "w": [compact_word(w) for w in rec["w"]]}
                real_eng = [r for r in engrefs if r[1] > 0]
                if real_eng and real_eng != [(hc, hv)]:
                    verse["er"] = ", ".join(f"{c}:{v}" for c, v in real_eng)
                elif not real_eng:
                    verse["er"] = "title"
                if lxx:
                    verse["lxx"] = lxx
                    lc, lv = map(int, lxxref.split(":"))
                    lxx_used.setdefault((stem, lc, lv), key)
                    if lxxref != f"{hc}:{hv}":
                        verse["lr"] = lxxref
                if la:
                    verse["la"] = la
                ot_items.append((key, rec["w"], lxx, la))
                chapters[hc].append(verse)
        elif section == "dc":
            for (_, c, v) in sorted(k for k in swete if k[0] == stem):
                key = (code, c, v)
                if kjva.get((engname, c, v)):
                    english["kjv"][key] = kjva[(engname, c, v)]
                for tag, bible in (("drc", drc), ("cpdv", cpdv)):
                    t = versify.lookup(bible, dc_vmap, engname, c, v)
                    if t:
                        english[tag][key] = t
                rec = {"v": v, "lxx": swete[(stem, c, v)]}
                lxx_used.setdefault((stem, c, v), key)
                la = versify.lookup(vul, dc_vmap, engname, c, v)
                if la:
                    rec["la"] = la
                dc_items.append((key, rec["lxx"], rec.get("la")))
                chapters[c].append(rec)
        else:  # nt
            for (_, c, v) in [k for k in tagnt if k[0] == code]:
                key = (code, c, v)
                for tag in ("ylt", "bsb"):
                    if key in aligned.get(tag + "_nt", {}):
                        english[tag][key] = aligned[tag + "_nt"][key]
                for tag, bible in (("kjv", kjv), ("ylt", ylt)):
                    if key not in english[tag] and bible.get((engname, c, v)):
                        english[tag][key] = bible[(engname, c, v)]
                cp = versify.lookup(cpdv, nt_vmap, engname, c, v)
                if key not in english["cpdv"] and cp:
                    english["cpdv"][key] = cp
                rec = {"v": v, "w": [compact_word(w) for w in tagnt[key]]}
                la = versify.lookup(vul, nt_vmap, engname, c, v)
                if la:
                    rec["la"] = la
                nt_items.append((key, tagnt[key], rec.get("la")))
                chapters[c].append(rec)

        if not chapters:
            log("WARNING: no data for", code)
            continue
        all_chapters[code] = chapters
        index["books"].append({"code": code, "name": name, "orig": orig, "section": section, "chapters": sorted(chapters.keys())})

    # ---- Septuagint and Vulgate linked word by word to the original (statistical alignment)
    lemmas = {k: v for k, v in forms.lemma.items() if len(k) == 5}
    per_verse, equivalents, eq_forms = xalign.align_versions(ot_items, nt_items, dc_items, tagnt, lemmas)
    latin_lemmas = set()
    for code, chapters in all_chapters.items():
        for c, verses in chapters.items():
            verses.sort(key=lambda x: x["v"])
            for verse in verses:
                pv = per_verse.get((code, c, verse["v"]), {})
                if "lt" in pv:
                    verse["lt"] = pv["lt"]
                    verse.pop("lxx", None)
                if "la" in pv:
                    verse["lat"] = pv["la"]
                    verse.pop("la", None)
                    latin_lemmas.update(t[2] for t in pv["la"] if len(t) > 2 and t[2])
            write_json(os.path.join(out, code, f"{c}.json"), {"b": code, "c": c, "verses": verses})

    lexdir = os.path.join(src, "STEPBible-Data", "Lexicons")
    brief_H = parse_lexicon(glob.glob(os.path.join(lexdir, "TBESH*.txt"))[0])
    brief_G = parse_lexicon(glob.glob(os.path.join(lexdir, "TBESG*.txt"))[0])
    latin = {}
    if os.path.isdir(os.path.join(src, "lexica", "CTS_XML_TEI", "perseus", "pdllex", "lat")):
        latin = lexicons.build_latin(src, latin_lemmas)

    def short(g):
        return re.sub(r"\s+", " ", (g or "")).strip()[:60]

    def eq_display(rec):
        out = {}
        for kind, items in rec.items():
            if kind.endswith("_n"):
                out[kind] = items
                continue
            rows = []
            for key, n in items:
                if kind == "lxx":
                    if key.startswith("G"):
                        b = brief_G.get(key) or brief_G.get(key[:5]) or []
                        rows.append([lemmas.get(key) or (b[0] if b else key), key, n, short(b[3] if len(b) > 3 else "")])
                    else:
                        rows.append([eq_forms.get(key, key[2:]), "", n, ""])
                elif kind == "heb":
                    b = brief_H.get(key) or []
                    rows.append([(b[0] if b else key).lstrip("/"), key, n, short(b[3] if len(b) > 3 else "")])
                elif kind == "lat":
                    rows.append([key, "", n, short((latin.get(key) or {}).get("g", ""))])
            out[kind] = rows
        return out
    equivalents = {k: eq_display(v) for k, v in equivalents.items()}

    # ---- every other English translation linked to the original by statistical alignment
    ot_words = {k: v["w"] for k, v in tahot.items()}
    dc_text = {k: lxx_text for k, lxx_text, _ in dc_items}
    gl = xalign.GreekLexicon(tagnt, lemmas)

    def gkey_dc(t):
        st = gl.strong(t)
        if st:
            return st
        b = xalign.gnorm_bare(t)
        return ("g:" + b[:6]) if b else None
    src_cache = {}

    def src_for(key):
        if key not in src_cache:
            sec = sec_of.get(key[0])
            if sec == "ot" and key in ot_words:
                src_cache[key] = xalign.source_units("ot", ot_words[key])
            elif sec == "nt" and key in tagnt:
                src_cache[key] = xalign.source_units("nt", tagnt[key])
            elif sec == "dc" and key in dc_text:
                src_cache[key] = xalign.source_units("dc", dc_text[key].split(), gkey_dc)
            else:
                src_cache[key] = ([], [])
        return src_cache[key]
    sec_of = {b[0]: b[3] for b in BOOKS}
    for tr in sorted(english):
        plain = {k: v for k, v in english[tr].items() if isinstance(v, str)}
        for sec in ("ot", "nt", "dc"):
            items = []
            for k, text in plain.items():
                if sec_of.get(k[0]) != sec:
                    continue
                st, ow = src_for(k)
                items.append((k, st, ow, text))
            if items:
                english[tr].update(xalign.align_english(items, f"{tr.upper()} {sec.upper()} (statistical)"))

    # third field: 2 = linked by hand-made alignment, 1 = linked by statistical alignment
    index["translations"] = {
        "ot": [["bsb", "Berean Standard Bible", 2], ["cpdv", "Catholic Public Domain Version", 1], ["jps", "JPS 1917", 1],
               ["ylt", "Young’s Literal", 2], ["kjv", "King James", 1]],
        "nt": [["bsb", "Berean Standard Bible", 2], ["cpdv", "Catholic Public Domain Version", 1], ["ylt", "Young’s Literal (from the TR)", 2],
               ["kjv", "King James (from the TR)", 1]],
        "dc": [["kjv", "KJV Apocrypha (from the Greek)", 1], ["cpdv", "Catholic Public Domain Version (from the Latin)", 1],
               ["drc", "Douay-Rheims (from the Latin)", 1]],
    }
    # A licensed translation (e.g. the NRSVCE) can be added privately: put <id>.csv (Book,Chapter,Verse,Text with
    # the KJV book names) in <src>/licensed/ and it is aligned and listed first. Never commit licensed text.
    lic_dir = os.path.join(src, "licensed")
    if os.path.isdir(lic_dir):
        for fp in sorted(glob.glob(os.path.join(lic_dir, "*.csv"))):
            tid = os.path.splitext(os.path.basename(fp))[0].lower()
            bible = load_csv_bible(fp)
            for code, name, orig, section, stem, engname, sefname in BOOKS:
                for key in [k for k in (list(tahot) if section == "ot" else list(tagnt) if section == "nt" else list(dc_text)) if k[0] == code]:
                    refs = [r for r in tahot[key]["eng"] if r[1] > 0] if section == "ot" else [(key[1], key[2])]
                    parts = [bible.get((engname, c, v)) for (c, v) in refs]
                    t = " ".join(p for p in parts if p)
                    if t:
                        english[tid][key] = t
            for sec in ("ot", "nt", "dc"):
                items = [(k, *src_for(k), t) for k, t in english[tid].items() if sec_of.get(k[0]) == sec and isinstance(t, str)]
                if items:
                    english[tid].update(xalign.align_english(items, f"{tid.upper()} {sec.upper()} (licensed, statistical)"))
                    index["translations"][sec].insert(0, [tid, tid.upper(), 1])

    # ---- English translations, one file per chapter
    for tr, verses in english.items():
        by_ch = defaultdict(dict)
        for (code, c, v), val in verses.items():
            by_ch[(code, c)][str(v)] = val
        for (code, c), d in by_ch.items():
            write_json(os.path.join(out, "en", tr, code, f"{c}.json"), d)
        log(f"English {tr}: {len(verses)} verses")

    # ---- concordance: every occurrence of each word, with how the BSB renders it
    conc = defaultdict(lambda: {"o": [], "r": defaultdict(int)})
    for testament, verses, ren in (("ot", tahot, aligned_renderings(aligned.get("bsb_ot", {}))),
                                   ("nt", tagnt, aligned_renderings(aligned.get("bsb_nt", {})))):
        for key, rec in verses.items():
            words = rec["w"] if testament == "ot" else rec
            ref = f"{key[0]}.{key[1]}.{key[2]}"
            for wi, w in enumerate(words):
                st = root_strong(w, testament)
                if not st:
                    continue
                eng = ren.get((key, wi), "")
                if eng and testament == "ot" and "/" in w["h"]:
                    toks = eng.split()
                    while len(toks) > 1 and toks[0].lower() in HEB_FUNCTION:
                        toks.pop(0)
                    eng = " ".join(toks)
                form = re.sub(r"[֑-ֽ֯]", "", w["h"].replace("/", "")) if testament == "ot" else re.sub(r"[,.;·:!?]+$", "", w["h"])
                c = conc[st]
                c["o"].append([ref, wi, form, eng])
                if eng:
                    proper = (w.get("m") or "").replace("/", "").find("Np") >= 0 or "N-PRI" in (w.get("m") or "") or "-P" in (w.get("m") or "")[-2:]
                    toks = (eng if proper else eng.lower()).split()
                    while len(toks) > 1 and toks[0].lower() in HEB_FUNCTION | POSSESSIVE:
                        toks.pop(0)
                    c["r"][" ".join(toks)] += 1

    # Septuagint occurrences of Greek words, matched by the inflected forms seen in the NT
    form_strongs = defaultdict(set)
    for key, ws in tagnt.items():
        for w in ws:
            st = root_strong(w, "nt")
            if st:
                form_strongs[acute(re.sub(r"[^\ẁ-ͯ]", "", unicodedata.normalize("NFD", w["h"]))).lower()].add(st)
    lxx_hits = defaultdict(list)
    for (stem, c, v), text in swete.items():
        ref = lxx_used.get((stem, c, v))
        if not ref:
            continue
        seen = set()
        for tok in text.split():
            k = acute(re.sub(r"[^\ẁ-ͯ]", "", unicodedata.normalize("NFD", tok))).lower()
            for st in form_strongs.get(k, ()):
                if st not in seen:
                    seen.add(st)
                    lxx_hits[st].append(f"{ref[0]}.{ref[1]}.{ref[2]}")
    order = {b[0]: i for i, b in enumerate(BOOKS)}

    def canon(ref):
        b, c, v = ref.split(".")
        return (order.get(b, 99), int(c), int(v))

    shards = defaultdict(dict)
    for st, c in conc.items():
        c["o"].sort(key=lambda o: (canon(o[0]), o[1]))
        rec = {"n": len(c["o"]), "o": c["o"],
               "r": sorted(([k, n] for k, n in c["r"].items()), key=lambda x: -x[1])[:16]}
        if equivalents.get(st):
            rec["eq"] = equivalents[st]
        if st[0] == "G" and lxx_hits.get(st):
            hits = lxx_hits[st]
            hits = sorted(set(hits), key=canon)
            rec["lxx"] = {"n": len(hits), "o": hits[:600]}
        shards[(st[0], int(st[1:]) // 100)][st] = rec
    total = 0
    for (letter, sh), d in shards.items():
        p = os.path.join(out, "conc", letter, f"{sh:02d}.json")
        write_json(p, d)
        total += os.path.getsize(p)
    log(f"concordance: {len(conc)} words, {total / 1e6:.1f} MB")

    # ---- dictionaries
    write_lexicon(brief_H, "H", out)
    write_lexicon(brief_G, "G", out)
    if os.path.isdir(os.path.join(src, "HebrewLexicon")):
        import chrono
        chrono.write_authors(out)
        lexicons.write_dict(lexicons.build_hebrew(src), "H", out)
    if os.path.isdir(os.path.join(src, "Abbott-Smith")):
        lemmas = {k: v for k, v in forms.lemma.items() if len(k) == 5}
        lexicons.write_dict(lexicons.build_greek(src, lemmas), "G", out)
        lexicons.write_usage(out, src)
    if latin:
        lexicons.write_latin(latin, out)
    import essays
    log("word studies:", essays.write(out))
    write_json(os.path.join(out, "index.json"), index)
    # the Ad Fontes Translation, from translation/adf/
    import adf
    adf.compile_all(out)
    log("done")


if __name__ == "__main__":
    main()
