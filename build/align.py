"""Word alignments between the original texts and English translations (Clear Bible, CC BY 4.0).

Each English token is linked to the Hebrew/Greek words it translates. Clear's alignments are keyed to
their own source tokenizations (WLC/WLCM for Hebrew, SBLGNT for Greek), so we map those word positions
onto the words Ad Fontes displays (STEPBible TAHOT, and our Textus Receptus) verse by verse.
"""
import csv
import difflib
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict

csv.field_size_limit(10**9)

BOOK_NUM = [
    "Gen", "Exo", "Lev", "Num", "Deu", "Jos", "Jdg", "Rut", "1Sa", "2Sa", "1Ki", "2Ki", "1Ch", "2Ch", "Ezr", "Neh",
    "Est", "Job", "Psa", "Pro", "Ecc", "Sng", "Isa", "Jer", "Lam", "Ezk", "Dan", "Hos", "Jol", "Amo", "Oba", "Jon",
    "Mic", "Nam", "Hab", "Zep", "Hag", "Zec", "Mal",
    "Mat", "Mrk", "Luk", "Jhn", "Act", "Rom", "1Co", "2Co", "Gal", "Eph", "Php", "Col", "1Th", "2Th", "1Ti", "2Ti",
    "Tit", "Phm", "Heb", "Jas", "1Pe", "2Pe", "1Jn", "2Jn", "3Jn", "Jud", "Rev",
]
CODE = {i + 1: c for i, c in enumerate(BOOK_NUM)}

NO_SPACE_BEFORE = set(".,;:!?)]’”»…'")
NO_SPACE_AFTER = set("([‘“«")


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def heb_skeleton(s):
    """Hebrew consonants only (no points, accents, maqaf, punctuation), final forms normalized."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if "א" <= c <= "ת")
    return s.translate(str.maketrans("ךםןףץ", "כמנפצ"))


def grk_skeleton(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()
    return re.sub(r"[^α-ω]", "", s.replace("ς", "σ"))


def parse_vref(s):
    """'01001001' (BBCCCVVV) -> (code, ch, v)"""
    return CODE.get(int(s[0:2])), int(s[2:5]), int(s[5:8])


def load_source_words(path, testament):
    """Clear source tokens -> {(code,ch,v): [(wordnum, skeleton), ...]} grouped by word (parts joined)."""
    words = defaultdict(lambda: defaultdict(str))
    with open(path, encoding="utf-8") as fh:
        rd = csv.reader(fh, delimiter="\t")
        next(rd)
        for row in rd:
            tid, text = row[0], row[2]
            if testament == "ot":   # o BB CCC VVV WWW P
                ref, wnum = tid[1:9], int(tid[9:12])
            else:                   # n BB CCC VVV WWW
                ref, wnum = tid[1:9], int(tid[9:12])
            key = parse_vref(ref)
            if key[0] is None:
                continue
            words[key][wnum] += text
    out = {}
    skel = heb_skeleton if testament == "ot" else grk_skeleton
    for key, d in words.items():
        out[key] = [(n, skel(t)) for n, t in sorted(d.items())]
    return out


def map_words(src_words, our_words, skel):
    """Map Clear word numbers -> our word indices for one verse, by aligning skeleton sequences."""
    a = [s for _, s in src_words]
    b = [skel(w) for w in our_words]
    m = {}
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                m[src_words[i1 + k][0]] = j1 + k
    return m


def load_targets(path):
    """Target tokens in order: [(id, text, source_verse or None, nospace_after or None, is_punct)]"""
    out = []
    with open(path, encoding="utf-8") as fh:
        rd = csv.reader(fh, delimiter="\t")
        header = next(rd)
        has_sv = "source_verse" in header
        for row in rd:
            row += [""] * (len(header) - len(row))
            if has_sv:
                out.append((row[0], row[2], row[1] or None, row[3] == "y", row[4] == "y"))
            else:
                out.append((row[0], row[2], None, None, row[4] == "True"))
    return out


def build_translation(align_json, target_tsv, source_tsv, testament, our_verses, by_target_verse=False):
    """Returns {(code,ch,v): {"t": [token strings with spacing], "a": [link]}} where link is -1, an int
    (our word index) or a list of ints. our_verses: {(code,ch,v): [display word strings]}."""
    skel = heb_skeleton if testament == "ot" else grk_skeleton
    src_words = load_source_words(source_tsv, testament)
    # Clear word number -> our word index, per verse
    wmap = {}
    for key, sw in src_words.items():
        if key in our_verses:
            wmap[key] = map_words(sw, our_verses[key], skel)
    recs = json.load(open(align_json, encoding="utf-8"))["records"]
    tgt_links = defaultdict(set)   # target id -> {(verse key, our index)}
    for r in recs:
        for s in r["source"]:
            key = parse_vref(s[1:9])
            idx = wmap.get(key, {}).get(int(s[9:12]))
            for t in r["target"]:
                tgt_links[t].add((key, idx))
    targets = load_targets(target_tsv)
    out = defaultdict(lambda: {"t": [], "a": []})
    cur_key = None
    pending = []   # tokens before the first linked token of a verse without source_verse info
    for i, (tid, text, sv, nospace, punct) in enumerate(targets):
        links = tgt_links.get(tid, set())
        if by_target_verse:   # the translation's own verse numbers already match ours (NT, KJV numbering)
            key = parse_vref(tid[:8])
        elif sv:
            key = parse_vref(sv)
        else:
            keys = {k for k, _ in links if k[0]}
            key = min(keys) if keys else None
            if key is None:
                # unaligned: stay with the current verse unless an English verse boundary starts a new one
                if cur_key is None or (i and tid[:8] != targets[i - 1][0][:8] and not punct):
                    pending.append(i)
                    continue
                key = cur_key
        if key[0] is None:
            continue
        for j in pending:
            _append(out[key], targets, j, set())
        pending = []
        cur_key = key
        _append(out[key], targets, i, {idx for k, idx in links if k == key and idx is not None})
    for k, v in out.items():
        v["t"] = _space(v["t"], v.pop("_ns"))
    log(f"{os.path.basename(align_json)}: {len(out)} verses, {sum(len(v['t']) for v in out.values())} tokens")
    return dict(out)


def _append(rec, targets, i, idxs):
    tid, text, sv, nospace, punct = targets[i]
    rec.setdefault("_ns", []).append(nospace)
    rec["t"].append(text)
    idxs = sorted(idxs)
    rec["a"].append(-1 if not idxs else idxs[0] if len(idxs) == 1 else idxs)


def _space(tokens, nospace):
    out = []
    for i, t in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if i + 1 == len(tokens):
            sep = ""
        elif nospace[i] is not None:
            sep = "" if nospace[i] or (nxt and nxt[0] in NO_SPACE_BEFORE) else " "
        else:
            sep = "" if (nxt and nxt[0] in NO_SPACE_BEFORE) or (t and t[-1] in NO_SPACE_AFTER) else " "
        out.append(t + sep)
    return out
