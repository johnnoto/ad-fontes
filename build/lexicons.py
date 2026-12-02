"""Full public-domain / open dictionaries for Ad Fontes, keyed by Strong's number.

Hebrew: Brown-Driver-Briggs (Open Scriptures HebrewLexicon, CC BY 4.0) and Strong's Hebrew (with KJV usage).
Greek:  Abbott-Smith, Manual Greek Lexicon of the NT (CC BY-SA), Liddell-Scott-Jones (Perseus, CC BY-SA 4.0),
        and Strong's Greek (public domain, with KJV usage).
Output: <out>/dict/H/NN.json and <out>/dict/G/NN.json, sharded by Strong's number // 100.
"""
import glob
import html
import json
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict

import chrono


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ------------------------------------------------------------------ references -> app links
OSIS = {
    "Gen": "Gen", "Exod": "Exo", "Lev": "Lev", "Num": "Num", "Deut": "Deu", "Josh": "Jos", "Judg": "Jdg", "Ruth": "Rut",
    "1Sam": "1Sa", "2Sam": "2Sa", "1Kgs": "1Ki", "2Kgs": "2Ki", "1Chr": "1Ch", "2Chr": "2Ch", "Ezra": "Ezr", "Neh": "Neh",
    "Esth": "Est", "Job": "Job", "Ps": "Psa", "Prov": "Pro", "Eccl": "Ecc", "Song": "Sng", "Isa": "Isa", "Jer": "Jer",
    "Lam": "Lam", "Ezek": "Ezk", "Dan": "Dan", "Hos": "Hos", "Joel": "Jol", "Amos": "Amo", "Obad": "Oba", "Jonah": "Jon",
    "Mic": "Mic", "Nah": "Nam", "Hab": "Hab", "Zeph": "Zep", "Hag": "Hag", "Zech": "Zec", "Mal": "Mal",
    "Matt": "Mat", "Mark": "Mrk", "Luke": "Luk", "John": "Jhn", "Acts": "Act", "Rom": "Rom", "1Cor": "1Co", "2Cor": "2Co",
    "Gal": "Gal", "Eph": "Eph", "Phil": "Php", "Col": "Col", "1Thess": "1Th", "2Thess": "2Th", "1Tim": "1Ti",
    "2Tim": "2Ti", "Titus": "Tit", "Phlm": "Phm", "Heb": "Heb", "Jas": "Jas", "1Pet": "1Pe", "2Pet": "2Pe",
    "1John": "1Jn", "2John": "2Jn", "3John": "3Jn", "Jude": "Jud", "Rev": "Rev",
    "Tob": "Tob", "Jdt": "Jdt", "Wis": "Wis", "Sir": "Sir", "Bar": "Bar", "1Macc": "1Ma", "2Macc": "2Ma",
}


def ref_link(osis, label):
    m = re.match(r"^([1-3]?[A-Za-z]+)\.(\d+)(?:\.(\d+))?", osis or "")
    if not m or m.group(1) not in OSIS:
        return html.escape(label)
    code, c, v = OSIS[m.group(1)], m.group(2), m.group(3)
    href = f"#/{code}/{c}" + (f"/{v}" if v else "")
    return f'<a class="ref" href="{href}">{html.escape(label)}</a>'


# ------------------------------------------------------------------ Beta Code -> Unicode (for LSJ)
BETA_LETTERS = dict(zip("abgdezhqiklmncoprstufxyw", "αβγδεζηθικλμνξοπρστυφχψω"))
BETA_LETTERS.update({"v": "ϝ", "j": "ς"})
COMBINE = {")": "̓", "(": "̔", "/": "́", "\\": "̀", "=": "͂", "|": "ͅ", "+": "̈"}


def beta2uni(s):
    out = []
    i = 0
    s = s.lower()
    while i < len(s):
        ch = s[i]
        if ch == "*":                       # capital: diacritics may precede the letter
            j = i + 1
            marks = ""
            while j < len(s) and s[j] in COMBINE:
                marks += COMBINE[s[j]]
                j += 1
            if j < len(s) and s[j] in BETA_LETTERS:
                out.append(BETA_LETTERS[s[j]].upper() + marks)
                i = j + 1
                continue
            i += 1
            continue
        if ch in BETA_LETTERS:
            out.append(BETA_LETTERS[ch])
        elif ch in COMBINE:
            out.append(COMBINE[ch])
        else:
            out.append(ch)
        i += 1
    t = unicodedata.normalize("NFC", "".join(out))
    # final sigma
    return re.sub(r"σ(?=$|[^\ẁ-ͯ])", "ς", t)


def gkey(s, accents=True):
    s = unicodedata.normalize("NFD", s.lower())
    s = s.replace("̀", "́")
    if not accents:
        s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^\ẁ-ͯ]", "", s).replace("ς", "σ")
    return unicodedata.normalize("NFC", re.sub(r"\d+$", "", s))


# ------------------------------------------------------------------ generic XML -> HTML
def text_of(el):
    return "".join(el.itertext())


def render(el, rules, depth=0):
    """Render an XML element to HTML using per-tag rules: tag -> callable(el, inner_html) -> html."""
    tag = el.tag.split("}")[-1]
    inner = html.escape(el.text or "") if tag not in ("w",) or True else ""
    inner = html.escape(el.text or "")
    for ch in el:
        inner += render(ch, rules, depth + 1)
        inner += html.escape(ch.tail or "")
    f = rules.get(tag)
    return f(el, inner) if f else inner


def tidy(h):
    h = re.sub(r"\s+", " ", h).strip()
    return re.sub(r"\s+([,.;:)])", r"\1", h)


# ------------------------------------------------------------------ Hebrew: BDB + Strong's
def build_hebrew(src):
    d = os.path.join(src, "HebrewLexicon")
    # BDB entry id -> Strong's numbers
    li = ET.parse(os.path.join(d, "LexicalIndex.xml")).getroot()
    bdb2strong = defaultdict(set)
    for e in li.iter():
        if e.tag.split("}")[-1] == "xref" and e.get("bdb") and e.get("strong"):
            for s in re.findall(r"\d+", e.get("strong")):
                bdb2strong[e.get("bdb")].add(int(s))
    rules_bdb = {
        "w": lambda el, i: f'<span class="heb" lang="he">{i}</span>',
        "def": lambda el, i: f"<b>{i}</b>",
        "pos": lambda el, i: f'<span class="pos">{i}</span>',
        "em": lambda el, i: f"<i>{i}</i>",
        "foreign": lambda el, i: f"<i>{i}</i>",
        "ref": lambda el, i: ref_link(el.get("r"), text_of(el)),
        "sense": lambda el, i: f'<div class="sense"><span class="sn">{html.escape(el.get("n") or "")}</span> {i}</div>',
        "stem": lambda el, i: f'<span class="stem">{i}</span>',
        "asp": lambda el, i: f'<span class="stem">{i}</span>',
        "status": lambda el, i: "",
        "page": lambda el, i: "",
    }
    bdb = ET.parse(os.path.join(d, "BrownDriverBriggs.xml")).getroot()
    out = defaultdict(dict)
    n = 0
    for e in bdb.iter():
        if e.tag.split("}")[-1] != "entry":
            continue
        strongs = bdb2strong.get(e.get("id"))
        if not strongs:
            continue
        body = tidy(render(e, rules_bdb))
        if len(re.sub(r"<[^>]+>", "", body)) < 3:
            continue
        for s in strongs:
            out[f"H{s:04d}"].setdefault("bdb", []).append(body)
            n += 1
    log(f"BDB: {n} entry links")
    # Strong's Hebrew
    rules_st = {
        "w": lambda el, i: f'<span class="heb" lang="he">{i}</span>' if el.get("xml:lang") or not el.get("src") else (
            f'<a class="strongref" data-strong="{el.get("src")}">{i}</a>'),
        "def": lambda el, i: f"<b>{i}</b>",
    }
    hs = ET.parse(os.path.join(d, "HebrewStrong.xml")).getroot()
    for e in hs.iter():
        if e.tag.split("}")[-1] != "entry" or not (e.get("id") or "").startswith("H"):
            continue
        key = "H%04d" % int(re.sub(r"\D", "", e.get("id")))
        rec = {}
        for ch in e:
            t = ch.tag.split("}")[-1]
            if t == "w":
                rec["w"] = text_of(ch)
                rec["x"] = ch.get("xlit") or ""
                rec["p"] = ch.get("pron") or ""
            elif t in ("source", "meaning"):
                rec[t[0]] = tidy(render(ch, rules_st))
            elif t == "usage":
                rec["u"] = tidy(text_of(ch))
        out[key]["st"] = rec
    # Jastrow (collected from Sefaria): rabbinic usage, dated by the sources each sense cites
    import jastrow
    ja = jastrow.build()
    for h, rec in ja.items():
        out[h].update(rec)
    log(f"Jastrow: {len(ja)} Old Testament words")
    return out


# ------------------------------------------------------------------ Greek: Strong's, Abbott-Smith, LSJ
def build_greek(src, lemmas):
    """lemmas: {G-number: lemma} for the Greek words used in the app (from TAGNT)."""
    out = defaultdict(dict)
    # Strong's Greek
    p = os.path.join(src, "strongs", "greek", "StrongsGreekDictionaryXML_1.4", "strongsgreek.xml")
    raw = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'<entry strongs="(\d+)">(.*?)</entry>', raw, re.S):
        num, body = int(m.group(1)), m.group(2)
        g = re.search(r'<greek[^>]*unicode="([^"]*)"[^>]*translit="([^"]*)"', body)
        pron = re.search(r'<pronunciation strongs="([^"]*)"', body)
        deriv = re.search(r"<strongs_derivation>(.*?)</strongs_derivation>", body, re.S)
        sdef = re.search(r"<strongs_def>(.*?)</strongs_def>", body, re.S)
        kjv = re.search(r"<kjv_def>(.*?)</kjv_def>", body, re.S)

        def clean(x):
            if not x:
                return ""
            x = re.sub(r'<strongsref language="GREEK" strongs="0*(\d+)"/>', r'<a class="strongref" data-strong="G\1">G\1</a>', x)
            x = re.sub(r'<strongsref language="HEBREW" strongs="0*(\d+)"/>', r'<a class="strongref" data-strong="H\1">H\1</a>', x)
            x = re.sub(r"<(?!/?a\b)[^>]+>", "", x)
            return tidy(x)

        out[f"G{num:04d}"]["st"] = {
            "w": g.group(1) if g else "", "x": g.group(2) if g else "", "p": pron.group(1) if pron else "",
            "s": clean(deriv.group(1)) if deriv else "", "m": clean(sdef.group(1)) if sdef else "",
            "u": clean(kjv.group(1)).lstrip(":-– ") if kjv else "",
        }
    # Abbott-Smith
    rules_as = {
        "orth": lambda el, i: f'<b class="grk" lang="grc">{i}</b>',
        "foreign": lambda el, i: (f'<span class="heb" lang="he">{i}</span>' if el.get("{http://www.w3.org/XML/1998/namespace}lang") == "heb"
                                  else f'<span class="grk" lang="grc">{i}</span>'),
        "gloss": lambda el, i: f"<b>{i}</b>",
        "emph": lambda el, i: f"<i>{i}</i>",
        "ref": lambda el, i: ref_link(el.get("osisRef"), text_of(el)) if el.get("osisRef") else i,
        "sense": lambda el, i: f'<div class="sense"><span class="sn">{html.escape(el.get("n") or "")}</span> {i}</div>',
        "note": lambda el, i: "",
        "seg": lambda el, i: f'<div class="seg">{i}</div>',
        "hi": lambda el, i: f"<sup>{i}</sup>" if el.get("rend") == "superscript" else i,
    }
    p = os.path.join(src, "Abbott-Smith", "abbott-smith.tei.xml")
    root = ET.parse(p).getroot()
    n = 0
    for e in root.iter():
        if e.tag.split("}")[-1] != "entry":
            continue
        lemma, _, num = (e.get("n") or "").partition("|")
        for g in re.findall(r"G(\d+)", num):
            out[f"G{int(g):04d}"]["as"] = tidy(render(e, rules_as))
            n += 1
    log(f"Abbott-Smith: {n} entries")
    # LSJ, only for the lemmas the app uses
    want = defaultdict(set)
    for g, lem in lemmas.items():
        want[gkey(lem)].add(g)
    want_loose = defaultdict(set)
    for g, lem in lemmas.items():
        want_loose[gkey(lem, False)].add(g)
    rules_lsj = {
        "orth": lambda el, i: f'<b class="grk" lang="grc">{beta2uni(text_of(el))}</b>',
        "foreign": lambda el, i: f'<span class="grk" lang="grc">{beta2uni(text_of(el))}</span>' if el.get("lang") == "greek" else f"<i>{i}</i>",
        "quote": lambda el, i: f'<span class="grk" lang="grc">{beta2uni(text_of(el))}</span>' if el.get("lang") == "greek" else f"<i>{i}</i>",
        "gen": lambda el, i: f'<span class="grk" lang="grc">{beta2uni(text_of(el))}</span>',
        "itype": lambda el, i: f'<span class="grk" lang="grc">{beta2uni(text_of(el))}</span>',
        "tr": lambda el, i: f"<b>{i}</b>",
        "bibl": lambda el, i: f'<span class="bibl">{tidy(i)}</span>',
        "author": lambda el, i: f"{i} ",
        "title": lambda el, i: f"<i>{i}</i> ",
        "biblScope": lambda el, i: i,
        "sense": lambda el, i: f'<div class="sense l{el.get("level") or 1}"><span class="sn">{html.escape(el.get("n") or "")}</span> {i}</div>',
        "etym": lambda el, i: i,
        "pos": lambda el, i: f'<span class="pos">{i}</span>',
    }
    found = {}
    chron = {}
    logeion = sorted(glob.glob(os.path.join(src, "LSJLogeion", "greatscott*.xml")))
    if logeion:
        # Helma Dik's corrected Logeion edition (Unicode Greek, CC BY-SA 4.0): the text is already Unicode
        rules_lsj.update({
            "head": lambda el, i: f'<b class="grk" lang="grc">{i}</b>',
            "foreign": lambda el, i: f'<span class="grk" lang="grc">{i}</span>' if el.get("lang") == "grc" else f"<i>{i}</i>",
            "quote": lambda el, i: f'<span class="grk" lang="grc">{i}</span>' if el.get("lang") == "grc" else f"<i>{i}</i>",
            "gen": lambda el, i: f'<span class="grk" lang="grc">{i}</span>',
            "itype": lambda el, i: f'<span class="grk" lang="grc">{i}</span>',
            "i": lambda el, i: f"<b>{i}</b>",
        })
        files, entry_tag = logeion, "div2"
        dater = chrono.learn_ids_from_files(chrono.Dater("greek_authors.tsv", chrono.GREEK_PERIODS), files,
                                            r'<bibl n="Perseus:abo:tlg,(\d{4})[^"]*"[^>]*>\s*<author>([^<]+)</author>')
        dater.ids = {"tlg" + k: v for k, v in dater.ids.items()}
        dater.ids.setdefault("tlg0527", "LXX")
    else:
        files, entry_tag, dater = sorted(glob.glob(os.path.join(src, "lexica", "CTS_XML_TEI", "perseus", "pdllex", "grc", "lsj", "*.xml"))), "entryFree", None
    for fp in files:
        for ev, el in ET.iterparse(fp, events=("end",)):
            if el.tag.split("}")[-1] != entry_tag:
                continue
            if entry_tag == "div2":
                h = el.find("head")
                key = (h.text or "").strip() if h is not None else ""
            else:
                key = beta2uni(re.sub(r"\d+$", "", el.get("key") or ""))
            gs = want.get(gkey(key))
            exact = True
            if not gs:
                gs = want_loose.get(gkey(key, False))
                exact = False
            if gs:
                body = tidy(render(el, rules_lsj))
                summary = chrono.summarize(el, dater) if dater else None
                for g in gs:
                    if summary and (g not in chron or (exact and not chron[g][0])):
                        chron[g] = (exact, summary)
                    # prefer accent-exact matches; keep homographs (e.g. two entries for one word) together
                    prev = found.get(g)
                    if prev is None or (exact and not prev[0]):
                        found[g] = (exact, [body])
                    elif prev[0] == exact and len(prev[1]) < 3:
                        prev[1].append(body)
            el.clear()
    for g, (_, bodies) in found.items():
        out[g]["lsj"] = bodies
    for g, (_, summary) in chron.items():
        out[g]["chr"] = summary
    log(f"LSJ chronology: {len(chron)} words dated")
    log(f"LSJ: {len(found)} of {len(lemmas)} NT lemmas found")
    return out


def write_dict(entries, letter, outdir):
    shards = defaultdict(dict)
    for k, v in entries.items():
        shards[int(k[1:5]) // 100][k] = v
    d = os.path.join(outdir, "dict", letter)
    os.makedirs(d, exist_ok=True)
    total = 0
    for sh, ent in shards.items():
        p = os.path.join(d, f"{sh:02d}.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(ent, fh, ensure_ascii=False, separators=(",", ":"))
        total += os.path.getsize(p)
    log(f"dict {letter}: {len(entries)} entries, {total / 1e6:.1f} MB")


# ------------------------------------------------------------------ Latin: Lewis & Short
def build_latin(src, lemmas, max_chars=6000):
    """Lewis & Short entries for the lemmas that occur in the Vulgate. Returns {lemma: {"g": short gloss, "h": html}}."""
    def norm(s):
        s = unicodedata.normalize("NFD", s.lower())
        s = "".join(c for c in s if not unicodedata.combining(c))
        return re.sub(r"[^a-z]", "", s.replace("j", "i").replace("æ", "ae").replace("œ", "oe"))

    want = {norm(l): l for l in lemmas if l}
    rules = {
        "orth": lambda el, i: f'<b class="lat" lang="la">{i}</b>',
        "hi": lambda el, i: f"<b>{i}</b>" if el.get("rend") == "ital" else i,
        "quote": lambda el, i: f'<i lang="la">{i}</i>',
        "bibl": lambda el, i: f'<span class="bibl">{tidy(i)}</span>',
        "author": lambda el, i: f"{i} ",
        "sense": lambda el, i: f'<div class="sense l{el.get("level") or 1}"><span class="sn">{html.escape(el.get("n") or "")}</span> {i}</div>',
        "pb": lambda el, i: "", "cb": lambda el, i: "",
        "etym": lambda el, i: f'<span class="pos">({i})</span>',
        "gen": lambda el, i: f'<span class="pos">{i}</span>',
        "itype": lambda el, i: i,
        "usg": lambda el, i: f"<i>{i}</i>",
    }
    out = {}
    files = sorted(glob.glob(os.path.join(src, "lexica", "CTS_XML_TEI", "perseus", "pdllex", "lat", "ls", "*.xml")))
    dater = chrono.learn_ids_from_files(chrono.Dater("latin_authors.tsv", chrono.LATIN_PERIODS), files,
                                        r'<bibl n="urn:cts:latinLit:((?:phi|stoa)\d{4})[^"]*"[^>]*>\s*<author>([^<]+)</author>')
    for fp in files:
        for ev, el in ET.iterparse(fp, events=("end",)):
            if el.tag.split("}")[-1] != "entryFree":
                continue
            k = norm(re.sub(r"\d+$", "", el.get("key") or ""))
            if k in want:
                gloss = ""
                GRAM = re.compile(r"^(gen|abl|acc|dat|nom|voc|plur|sing|sc|cf|v|lit|fig|trop|absol|act|pass|dep|perf|sup|part|adv|comp|i\.|e\.|q\.|id|ib)\b", re.I)
                for h in el.iter():
                    if h.tag.split("}")[-1] == "hi" and h.get("rend") == "ital":
                        g = text_of(h).strip().rstrip(".,;:")
                        if len(g) >= 3 and not GRAM.match(g):
                            gloss = g
                            break
                body = tidy(render(el, rules))
                if len(body) > max_chars:
                    cut = body.rfind("</div>", 0, max_chars)
                    body = (body[:cut + 6] if cut > 0 else body[:max_chars]) + '<p class="src-note">Abridged; see the full entry at the Perseus Digital Library.</p>'
                lem = want[k]
                summary = chrono.summarize(el, dater, gloss_tags=("hi",), gloss_attr=("rend", "ital"), skip=chrono.GRAM_LA)
                if lem in out:
                    if len(out[lem]["h"]) < 12000:
                        out[lem]["h"] += '<hr>' + body
                else:
                    out[lem] = {"g": gloss, "h": body}
                    if summary:
                        out[lem]["chr"] = summary
            el.clear()
    log(f"Lewis & Short: {len(out)} of {len(want)} Vulgate lemmas found")
    return out


def write_latin(entries, outdir):
    shards = defaultdict(dict)
    for k, v in entries.items():
        shards[(k[:2] or "_")][k] = v
    d = os.path.join(outdir, "latin")
    os.makedirs(d, exist_ok=True)
    total = 0
    for sh, ent in shards.items():
        p = os.path.join(d, f"{sh}.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(ent, fh, ensure_ascii=False, separators=(",", ":"))
        total += os.path.getsize(p)
    log(f"Latin dictionary: {len(entries)} entries, {total / 1e6:.1f} MB")


# ------------------------------------------------------------------ Greek usage from the literature (build/corpus_greek.py)
def middle_liddell(src):
    """{gkey(lemma): "first glosses"} from Liddell and Scott's Intermediate Greek-English Lexicon (Perseus, CC BY-SA)."""
    fp = os.path.join(src, "middle-liddell", "Perseus_text_1999.04.0058.xml")
    if not os.path.exists(fp):
        return {}
    out = {}
    raw = open(fp, encoding="utf-8").read()
    for m in re.finditer(r'<entry key="([^"]+)"[^>]*>(.*?)</entry>', raw, re.S):
        key = gkey(beta2uni(re.sub(r"\d+$", "", m.group(1))))
        if key in out:
            continue
        trs = []
        for t in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(2), re.S):
            t = re.sub(r"<[^>]+>", "", t).strip(" ,;:.")
            if t and t not in trs:
                trs.append(t)
            if len(trs) >= 3:
                break
        if trs:
            out[key] = "; ".join(trs)
    return out


def write_usage(outdir, src=None):
    """Shard data/corpus/greek_usage.json.gz into <out>/usage/G/NN.json plus usage/works.json.
    Adds Middle Liddell glosses for each word and for the words it keeps company with."""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "corpus", "greek_usage.json.gz")
    if not os.path.exists(p):
        log("Greek usage: no corpus profile yet (run build/corpus_greek.py)")
        return
    import gzip
    data = json.load(gzip.open(p, "rt", encoding="utf-8"))
    from usage_translations import attach_translations
    translated, total_examples = attach_translations(data)
    log(f"Greek usage translations: {translated:,}/{total_examples:,} examples")
    ml = middle_liddell(src) if src else {}
    shards = defaultdict(dict)
    for g, rec in data["words"].items():
        rec["c"] = [[w, n, ml.get(gkey(w), "")] for w, n, *_ in rec.get("c", [])]
        shards[int(g[1:5]) // 100][g] = rec
    if ml:
        # the word's own brief definition, keyed by Strong's lemma
        for f in glob.glob(os.path.join(outdir, "dict", "G", "*.json")):
            for g, e in json.load(open(f, encoding="utf-8")).items():
                w = (e.get("st") or {}).get("w")
                brief = ml.get(gkey(w)) if w else None
                sh = int(g[1:5]) // 100
                if brief and g in shards[sh]:
                    shards[sh][g]["m"] = brief
    d = os.path.join(outdir, "usage", "G")
    os.makedirs(d, exist_ok=True)
    total = 0
    for ent in shards.values():
        for g, rec in ent.items():  # one small file per word: the panel loads only the word it shows
            fp = os.path.join(d, f"{g}.json")
            with open(fp, "w", encoding="utf-8") as fh:
                json.dump(rec, fh, ensure_ascii=False, separators=(",", ":"))
            total += os.path.getsize(fp)
    with open(os.path.join(outdir, "usage", "works.json"), "w", encoding="utf-8") as fh:
        json.dump({"works": data["works"], "canon": data["canon"], "total": data["total"]}, fh, ensure_ascii=False, separators=(",", ":"))
    log(f"Greek usage: {len(data['words'])} words, {total / 1e6:.1f} MB; Middle Liddell glosses: {len(ml)}")
