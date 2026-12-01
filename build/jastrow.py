"""Jastrow's Dictionary (1903, public domain), collected from Sefaria by build/harvest_sefaria.py.

For each Old Testament word: Jastrow's entries rendered for the study panel, and a chronology of the senses by the
sources each sense cites (the definitions are Jastrow's own words):

  B  Bible
  T  Targum Onkelos and Targum Jonathan to the Prophets (c. 1st–3rd c. AD)
  M  Mishnah, Tosefta, Tannaitic midrash (Mekhilta, Sifra, Sifre): the sages to c. AD 250
  L  later: the Talmuds, the great midrashim, later Targums
"""
import gzip
import html
import json
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data", "sefaria", "jastrow.json.gz")

TANAKH = {
    "Genesis": "Gen", "Exodus": "Exo", "Leviticus": "Lev", "Numbers": "Num", "Deuteronomy": "Deu", "Joshua": "Jos",
    "Judges": "Jdg", "Ruth": "Rut", "I Samuel": "1Sa", "II Samuel": "2Sa", "I Kings": "1Ki", "II Kings": "2Ki",
    "I Chronicles": "1Ch", "II Chronicles": "2Ch", "Ezra": "Ezr", "Nehemiah": "Neh", "Esther": "Est", "Job": "Job",
    "Psalms": "Psa", "Proverbs": "Pro", "Ecclesiastes": "Ecc", "Song of Songs": "Sng", "Isaiah": "Isa",
    "Jeremiah": "Jer", "Lamentations": "Lam", "Ezekiel": "Ezk", "Daniel": "Dan", "Hosea": "Hos", "Joel": "Jol",
    "Amos": "Amo", "Obadiah": "Oba", "Jonah": "Jon", "Micah": "Mic", "Nahum": "Nam", "Habakkuk": "Hab",
    "Zephaniah": "Zep", "Haggai": "Hag", "Zechariah": "Zec", "Malachi": "Mal",
}
TANNAITIC = ("Mishnah ", "Tosefta ", "Sifra", "Sifrei", "Mekhilta", "Pirkei Avot", "Seder Olam")
STRATA = [  # (prefix, code, label, approximate year)
    ("Onkelos ", "T", "Targum Onkelos", 150),
    ("Targum Jonathan on ", "T", "Targum Jonathan", 250),
    ("Mishnah ", "M", "Mishnah", 200),
    ("Pirkei Avot", "M", "Mishnah (Avot)", 200),
    ("Tosefta ", "M", "Tosefta", 230),
    ("Sifra", "M", "Sifra", 250),
    ("Sifrei", "M", "Sifre", 250),
    ("Mekhilta", "M", "Mekhilta", 250),
    ("Seder Olam", "M", "Seder Olam", 200),
    ("Jerusalem Talmud ", "L", "Jerusalem Talmud", 400),
    ("Aramaic Targum to ", "L", "Targum to the Writings", 500),
    ("Targum Jerusalem", "L", "Targum Yerushalmi", 700),
    ("Targum of Jonathan ben Uzziel", "L", "Targum Pseudo-Jonathan", 700),
]
BAVLI = re.compile(r"^[A-Z][A-Za-z' ]+ \d+[ab](?::\d+)?$")


def stratum(ref):
    """(code, label, year) for a Sefaria reference."""
    for name in sorted(TANAKH, key=len, reverse=True):
        if ref.startswith(name + " ") and re.match(r"^\d", ref[len(name) + 1:]):
            return ("B", "Bible", -500)
    for prefix, code, label, year in STRATA:
        if ref.startswith(prefix):
            return (code, label, year)
    if BAVLI.match(ref):
        return ("L", "Babylonian Talmud", 500)
    name = re.sub(r"[\s,]+[\d:.;ab\-–]+$", "", ref).strip() if ref else ""
    return ("L", name or "later works", 600)


def app_link(ref):
    for name, code in TANAKH.items():
        m = re.match(re.escape(name) + r" (\d+):(\d+)", ref)
        if m:
            return f"#/{code}/{m.group(1)}/{m.group(2)}"
    return None


def render(defn):
    """Jastrow's HTML from Sefaria, with Bible references linked into the app and the rest linked to Sefaria."""
    def link(m):
        attrs, inner = m.group(1), m.group(2)
        ref = re.search(r'data-ref="([^"]+)"', attrs)
        ref = html.unescape(ref.group(1)) if ref else ""
        if ref.startswith("Jastrow,"):
            return f'<span class="xref">{inner}</span>'
        own = app_link(ref)
        if own:
            return f'<a class="ref" href="{own}">{inner}</a>'
        href = re.search(r'href="/?([^"]+)"', attrs)
        url = "https://www.sefaria.org/" + href.group(1) if href else ""
        return f'<a class="ref ext" href="{html.escape(url)}" target="_blank" rel="noopener" title="{html.escape(ref)}">{inner}</a>'
    s = re.sub(r"<a\b([^>]*)>(.*?)</a>", link, defn or "", flags=re.S)
    s = re.sub(r'<span dir="rtl">', '<span class="heb" lang="he" dir="rtl">', s)
    return s.strip()


def senses_of(content):
    out = []

    def walk(items, depth):
        for it in items or []:
            if not isinstance(it, dict):
                continue
            if it.get("definition"):
                out.append((depth, (it.get("number") or "").strip(), it.get("definition"), it.get("grammar") or {}))
            walk(it.get("senses"), depth + 1)
    walk((content or {}).get("senses"), 1)
    return out


GLOSS_SKIP = re.compile(r"^(a\. e\.|ib\.|v\.|cmp\.|ed\.|Ms\.|Ar\.|pl\.|sing\.|c\. pr\. n\.|a\. fr\.|l\. c\.)$", re.I)


def build():
    """{H-number: {"ja": [{"hw","lc","m","h"}], "jchr": summary}} for the words Jastrow covers."""
    if not os.path.exists(DATA):
        return {}
    raw = json.load(gzip.open(DATA, "rt", encoding="utf-8"))
    out = {}
    for hnum, entries in raw.items():
        if not entries:
            continue
        rendered, all_senses, counts = [], [], {}
        first = None
        for e in entries:
            parts = []
            content = e.get("content") or {}
            for depth, num, defn, gram in senses_of(content):
                parts.append(f'<div class="sense l{depth}"><span class="sn">{html.escape(num)}</span> {render(defn)}</div>')
                glosses = []
                for gm in re.finditer(r"<i>(.*?)</i>", defn or "", re.S):
                    g = re.sub(r"<[^>]+>", "", gm.group(1)).strip(" ,;:.")
                    if len(g) > 2 and not GLOSS_SKIP.match(g) and g not in glosses and len(glosses) < 4:
                        glosses.append(g)
                cites, seen = [], set()
                y = None
                for rm in re.finditer(r'data-ref="([^"]+)"', defn or ""):
                    ref = html.unescape(rm.group(1))
                    if ref.startswith("Jastrow,"):
                        continue
                    code, label, year = stratum(ref)
                    counts[code] = counts.get(code, 0) + 1
                    if first is None or year < first[2]:
                        first = [label, ref, year]
                    if y is None or year < y:
                        y = year
                    if label not in seen:
                        seen.add(label)
                        cites.append([label, year, ref])
                if glosses or cites:
                    rec = {"n": num, "l": depth, "g": "; ".join(glosses), "a": cites[:8]}
                    if y is not None:
                        rec["y"] = y
                        if y > 250:
                            rec["late"] = 1
                    all_senses.append(rec)
            rendered.append({"hw": e.get("headword", ""), "lc": (e.get("language_code") or "").strip(),
                             "m": (content.get("morphology") or "").strip(), "h": "".join(parts)})
        early = [s for s in all_senses if s.get("g") and not s.get("late")]
        heads = []
        for s in early or [s for s in all_senses if s.get("g")]:
            g = s["g"].split("; ")[0]
            if g not in heads:
                heads.append(g)
            if len(heads) >= 5:
                break
        out[hnum] = {"ja": rendered, "jchr": {"g": "; ".join(heads), "f": first, "p": counts,
                                               "n": sum(counts.values()), "s": all_senses}}
    return out
