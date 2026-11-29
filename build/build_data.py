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
from collections import OrderedDict, defaultdict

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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    src, out = args.src, args.out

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
    jps = load_sefaria_jps(src)
    jps_source = "sefaria"
    if len(jps) < 20000:
        log("Sefaria JPS not available -> falling back to CrossWire JPS 1917 with restored divine names")
        raw = load_csv_bible(os.path.join(edir, "JPS.csv"))
        jps = {k: restore_jps(v) for k, v in raw.items()}
        jps_source = "crosswire"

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

    index = {"books": [], "jps_source": jps_source}

    for code, name, orig, section, stem, engname, sefname in BOOKS:
        chapters = defaultdict(list)
        if section == "ot":
            keys = [k for k in tahot if k[0] == code]
            for (_, hc, hv) in keys:
                rec = tahot[(code, hc, hv)]
                engrefs = rec["eng"]
                # Septuagint: TVTMS Greek ref, then English ref, then Hebrew ref
                cands = []
                g = h2g.get((code, hc, hv))
                if g and g[0] == lxx_book_of_tvtms.get(code, code):
                    cands.append((g[1], g[2]))
                cands += [r for r in engrefs if r[1] > 0]
                cands.append((hc, hv))
                lxx, lxxref = lxx_lookup(code, cands)
                # Vulgate: TVTMS Latin ref, then the Greek ref actually used, then English, then Hebrew
                lcands = []
                lm = h2l.get((code, hc, hv))
                if lm and lm[0] == code:
                    lcands.append((lm[1], lm[2]))
                if lxxref:
                    lcands.append(tuple(map(int, lxxref.split(":"))))
                lcands += [r for r in engrefs if r[1] > 0] + [(hc, hv)]
                la = next((vul[(engname, c, v)] for (c, v) in lcands if (engname, c, v) in vul), None)
                en = {}
                j = jps.get((sefname, hc, hv))
                if j:
                    en["jps"] = j
                for tag, bible in (("kjv", kjv), ("ylt", ylt)):
                    parts = [bible.get((engname, c, v)) for (c, v) in engrefs]
                    parts = [p for p in parts if p]
                    if parts:
                        en[tag] = " ".join(parts)
                verse = {"v": hv, "w": [compact_word(w) for w in rec["w"]], "en": en}
                real_eng = [r for r in engrefs if r[1] > 0]
                if real_eng and real_eng != [(hc, hv)]:
                    verse["er"] = ", ".join(f"{c}:{v}" for c, v in real_eng)
                elif not real_eng:
                    verse["er"] = "title"
                if lxx:
                    verse["lxx"] = lxx
                    if lxxref != f"{hc}:{hv}":
                        verse["lr"] = lxxref
                if la:
                    verse["la"] = la
                chapters[hc].append(verse)
        elif section == "dc":
            keys = sorted(k for k in swete if k[0] == stem)
            for (_, c, v) in keys:
                en = {}
                for tag, bible in (("kjv", kjva), ("drc", drc)):
                    t = bible.get((engname, c, v))
                    if t:
                        en[tag] = t
                rec = {"v": v, "lxx": swete[(stem, c, v)], "en": en}
                if (engname, c, v) in vul:
                    rec["la"] = vul[(engname, c, v)]
                chapters[c].append(rec)
        else:  # nt
            keys = [k for k in tagnt if k[0] == code]
            for (_, c, v) in keys:
                en = {}
                for tag, bible in (("kjv", kjv), ("ylt", ylt)):
                    t = bible.get((engname, c, v))
                    if t:
                        en[tag] = t
                rec = {"v": v, "w": [compact_word(w) for w in tagnt[(code, c, v)]], "en": en}
                if (engname, c, v) in vul:
                    rec["la"] = vul[(engname, c, v)]
                chapters[c].append(rec)

        if not chapters:
            log("WARNING: no data for", code)
            continue
        for c, verses in chapters.items():
            verses.sort(key=lambda x: x["v"])
            write_json(os.path.join(out, code, f"{c}.json"), {"b": code, "c": c, "verses": verses})
        index["books"].append({
            "code": code, "name": name, "orig": orig, "section": section,
            "chapters": sorted(chapters.keys()),
        })
        log(f"{code}: {len(chapters)} chapters")

    lexdir = os.path.join(src, "STEPBible-Data", "Lexicons")
    write_lexicon(parse_lexicon(glob.glob(os.path.join(lexdir, "TBESH*.txt"))[0]), "H", out)
    write_lexicon(parse_lexicon(glob.glob(os.path.join(lexdir, "TBESG*.txt"))[0]), "G", out)
    write_json(os.path.join(out, "index.json"), index)
    log("done")


if __name__ == "__main__":
    main()
