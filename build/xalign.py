"""Statistical word alignment between the original texts and the Septuagint / Vulgate.

There are no hand-made word alignments for the Septuagint or the Vulgate, so we learn them from the
whole Bible with eflomal (a Bayesian IBM-model aligner), run in both directions and symmetrized with
grow-diag-final. Hebrew is aligned morpheme by morpheme (using Strong's numbers), Greek and Latin by
dictionary form where we can find it (TAGNT forms for Greek, simplemma for Latin), else by a stem.

Results:
  * per verse: for each Septuagint / Vulgate token, the indices of the original words it translates
  * per word (Strong's): how the Septuagint and the Vulgate usually render it across the Bible
"""
import re
import sys
import unicodedata
from collections import Counter, defaultdict


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ------------------------------------------------------------------ normalization
def gnorm_acc(s):
    """Greek: keep accents (grave -> acute), lowercase, letters only."""
    s = unicodedata.normalize("NFD", s.lower()).replace("̀", "́")
    s = "".join(c for c in s if unicodedata.category(c)[0] == "L" or unicodedata.combining(c))
    return unicodedata.normalize("NFC", s).replace("ς", "σ")


def gnorm_bare(s):
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^α-ω]", "", s.replace("ς", "σ"))


def lnorm(s):
    s = s.lower().replace("æ", "ae").replace("œ", "oe").replace("ë", "e").replace("j", "i")
    return re.sub(r"[^a-z]", "", s)


class GreekLexicon:
    """Map an inflected Greek form to (Strong's, lemma) using every form attested in the tagged NT."""

    def __init__(self, tagnt, lemmas):
        acc, bare = defaultdict(Counter), defaultdict(Counter)
        for ws in tagnt.values():
            for w in ws:
                m = re.search(r"G(\d+)", w.get("s") or "")
                if not m:
                    continue
                st = "G%04d" % int(m.group(1))
                acc[gnorm_acc(w["h"])][st] += 1
                bare[gnorm_bare(w["h"])][st] += 1
        self.acc = {k: c.most_common(1)[0][0] for k, c in acc.items()}
        self.bare = {k: c.most_common(1)[0][0] for k, c in bare.items() if len(c) == 1 or c.most_common(1)[0][1] > 3 * sum(c.values()) / 4}
        # dictionary (lemma) forms are forms too
        for st, lem in lemmas.items():
            self.acc.setdefault(gnorm_acc(lem), st)
            self.bare.setdefault(gnorm_bare(lem), st)

    def strong(self, tok):
        a = gnorm_acc(tok)
        if not a:
            return None
        return self.acc.get(a) or self.bare.get(gnorm_bare(tok))


class LatinLemmatizer:
    def __init__(self):
        import simplemma
        self.sm = simplemma
        self.cache = {}

    def lemma(self, tok):
        k = lnorm(tok)
        if not k:
            return ""
        if k not in self.cache:
            try:
                self.cache[k] = lnorm(self.sm.lemmatize(k, lang="la"))
            except Exception:  # noqa: BLE001
                self.cache[k] = k
        return self.cache[k]


# ------------------------------------------------------------------ alignment
def grow_diag_final(fwd, rev):
    """fwd: set of (i, j) from source->target; rev: same orientation, from target->source run."""
    inter, union = fwd & rev, fwd | rev
    al = set(inter)
    nbrs = [(-1, 0), (0, -1), (1, 0), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    changed = True
    while changed:
        changed = False
        for (i, j) in sorted(al):
            for di, dj in nbrs:
                p = (i + di, j + dj)
                if p in union and p not in al:
                    si = any(a == p[0] for a, _ in al)
                    tj = any(b == p[1] for _, b in al)
                    if not si or not tj:
                        al.add(p)
                        changed = True
    for p in sorted(union):
        if p not in al:
            si = any(a == p[0] for a, _ in al)
            tj = any(b == p[1] for _, b in al)
            if not si or not tj:
                al.add(p)
    return al


def run_eflomal(src, trg):
    """src, trg: lists of token lists. Returns list of sets of (i, j)."""
    import os
    import tempfile
    import eflomal
    with tempfile.TemporaryDirectory() as d:
        fwd, rev = os.path.join(d, "f"), os.path.join(d, "r")
        eflomal.Aligner().align([" ".join(s) for s in src], [" ".join(t) for t in trg],
                                links_filename_fwd=fwd, links_filename_rev=rev, quiet=True)

        def read(p):
            out = []
            for line in open(p):
                out.append({tuple(map(int, x.split("-"))) for x in line.split()})
            return out
        F, R = read(fwd), read(rev)
    return [grow_diag_final(f, r) for f, r in zip(F, R)]


# ------------------------------------------------------------------ public entry point
def align_versions(ot_items, nt_items, dc_items, tagnt, lemmas):
    """
    ot_items: list of (key, hebrew_words(list of TAHOT word dicts), lxx_text or None, latin_text or None)
    nt_items: list of (key, greek_words(list of TAGNT word dicts), latin_text or None)
    dc_items: list of (key, lxx_text, latin_text or None)
    Returns (per_verse, equivalents):
      per_verse[key] = {"lt": [[tok, link, strong?]...], "la": [[tok, link, lemma]...]}
      equivalents["H1234"] = {"lxx": [[display, strong, n]], "lat": [[lemma, n]]}; for G: {"heb": [[H, n]], "lat": ...}
    """
    gl = GreekLexicon(tagnt, lemmas)
    ll = LatinLemmatizer()
    per_verse = defaultdict(dict)
    eq = defaultdict(lambda: defaultdict(Counter))
    rep = defaultdict(Counter)   # alignment key -> the actual forms seen (to display unknown stems)

    def gkey(tok):
        st = gl.strong(tok)
        if st:
            return st, st
        b = gnorm_bare(tok)
        return None, ("g:" + b[:6]) if b else None

    def lkey(tok):
        lem = ll.lemma(tok)
        return lem, ("l:" + lem) if lem else None

    def heb_units(words):
        toks, owner = [], []
        for wi, w in enumerate(words):
            for s in (w.get("s") or "").split("/"):
                m = re.search(r"H(\d+)", s)
                if m:
                    toks.append("H%04d" % int(m.group(1)))
                    owner.append(wi)
        return toks, owner

    def target_units(text, keyfn):
        disp = text.split()
        toks, idx, info = [], [], []
        for j, t in enumerate(disp):
            meta, k = keyfn(t)
            info.append(meta)
            if k:
                toks.append(k)
                idx.append(j)
        return disp, toks, idx, info

    def do(jobs, label, src_is_heb):
        # jobs: list of (key, src_tokens, src_owner, disp, trg_tokens, trg_index, info, field)
        if not jobs:
            return
        links = run_eflomal([j[1] for j in jobs], [j[4] for j in jobs])
        n_links = 0
        for (key, stoks, owner, disp, ttoks, tidx, info, field), L in zip(jobs, links):
            per_tok = defaultdict(set)
            for (i, j) in L:
                per_tok[tidx[j]].add(owner[i])
                n_links += 1
                if ttoks[j].startswith("g:"):
                    rep[ttoks[j]][re.sub(r"[^\w\u0300-\u036f]", "", unicodedata.normalize("NFC", disp[tidx[j]])).lower()] += 1
                # corpus-level equivalents (source Strong's -> target form)
                s, t = stoks[i], ttoks[j]
                if s.startswith("H9"):
                    continue
                if field == "lt":
                    eq[s]["lxx"][t] += 1
                    if t.startswith("G"):
                        eq[t]["heb"][s] += 1
                elif field == "la" and t.startswith("l:"):
                    eq[s]["lat"][t[2:]] += 1
            out = []
            for jj, tok in enumerate(disp):
                ws = sorted(per_tok.get(jj, ()))
                link = -1 if not ws else ws[0] if len(ws) == 1 else ws
                rec = [tok, link]
                if info[jj]:
                    rec.append(info[jj])
                out.append(rec)
            per_verse[key][field] = out
        log(f"{label}: {len(jobs)} verses, {n_links} links")

    # Hebrew -> Septuagint, Hebrew -> Vulgate
    jobs_lxx, jobs_lat = [], []
    for key, words, lxx, la in ot_items:
        stoks, owner = heb_units(words)
        if not stoks:
            continue
        if lxx:
            disp, tt, ti, info = target_units(lxx, gkey)
            if tt:
                jobs_lxx.append((key, stoks, owner, disp, tt, ti, info, "lt"))
        if la:
            disp, tt, ti, info = target_units(la, lkey)
            if tt:
                jobs_lat.append((key, stoks, owner, disp, tt, ti, info, "la"))
    do(jobs_lxx, "Hebrew-Septuagint", True)
    do(jobs_lat, "Hebrew-Vulgate", True)

    # Greek NT -> Vulgate
    jobs = []
    for key, words, la in nt_items:
        if not la:
            continue
        stoks, owner = [], []
        for wi, w in enumerate(words):
            m = re.search(r"G(\d+)", w.get("s") or "")
            stoks.append("G%04d" % int(m.group(1)) if m else "g:" + gnorm_bare(w["h"])[:6])
            owner.append(wi)
        disp, tt, ti, info = target_units(la, lkey)
        if tt and stoks:
            jobs.append((key, stoks, owner, disp, tt, ti, info, "la"))
    do(jobs, "Greek NT-Vulgate", False)

    # Deuterocanon: Septuagint (the original here) -> Vulgate
    jobs = []
    for key, lxx, la in dc_items:
        disp_s = lxx.split()
        stoks, owner, sinfo = [], [], []
        for wi, t in enumerate(disp_s):
            st, k = gkey(t)
            sinfo.append(st)
            if k:
                stoks.append(k)
                owner.append(wi)
        per_verse[key]["lt"] = [[t, wi] + ([sinfo[wi]] if sinfo[wi] else []) for wi, t in enumerate(disp_s)]
        if la and stoks:
            disp, tt, ti, info = target_units(la, lkey)
            if tt:
                jobs.append((key, stoks, owner, disp, tt, ti, info, "la"))
    do(jobs, "Septuagint (deuterocanon)-Vulgate", False)

    # summarize equivalents: keep the meaningful ones
    equivalents = {}
    for s, kinds in eq.items():
        if not re.match(r"^[HG]\d{4}$", s):
            continue
        rec = {}
        for kind, c in kinds.items():
            total = sum(c.values())
            top = [(k, n) for k, n in c.most_common(8) if n >= 2 and n / total >= 0.03]
            if top:
                rec[kind] = [[k, n] for k, n in top]
                rec[kind + "_n"] = total
        if rec:
            equivalents[s] = rec
    # coverage
    lt = [t for v in per_verse.values() for t in v.get("lt", [])]
    la = [t for v in per_verse.values() for t in v.get("la", [])]
    log(f"Septuagint tokens linked: {sum(1 for t in lt if t[1] != -1) / max(1, len(lt)):.1%}, "
        f"with a known dictionary form: {sum(1 for t in lt if len(t) > 2) / max(1, len(lt)):.1%}")
    log(f"Vulgate tokens linked: {sum(1 for t in la if t[1] != -1) / max(1, len(la)):.1%}")
    reps = {k: c.most_common(1)[0][0] for k, c in rep.items()}
    return dict(per_verse), equivalents, reps


# ------------------------------------------------------------------ any English translation -> the original
def source_units(kind, words, gkey=None):
    """Alignment tokens for a verse of the original. Returns (tokens, owner word index)."""
    toks, owner = [], []
    if kind == "ot":
        for wi, w in enumerate(words):
            for s in (w.get("s") or "").split("/"):
                m = re.search(r"H(\d+)", s)
                if m:
                    toks.append("H%04d" % int(m.group(1)))
                    owner.append(wi)
    elif kind == "nt":
        for wi, w in enumerate(words):
            m = re.search(r"G(\d+)", w.get("s") or "")
            toks.append("G%04d" % int(m.group(1)) if m else "g:" + gnorm_bare(w["h"])[:6])
            owner.append(wi)
    else:  # dc: the Septuagint text itself
        for wi, t in enumerate(words):
            k = gkey(t) if gkey else gnorm_bare(t)[:6]
            if k:
                toks.append(k)
                owner.append(wi)
    return toks, owner


ENG_STOP_SPACE_BEFORE = set(".,;:!?)]’”»…")


def align_english(items, label):
    """items: list of (key, src_tokens, src_owner, english_text).
    Returns {key: {"t": [tokens with trailing spaces], "a": [-1 | int | [ints]]}}."""
    jobs = []
    for key, stoks, owner, text in items:
        disp = text.split()
        tt, ti = [], []
        for j, t in enumerate(disp):
            k = re.sub(r"[^a-z']", "", t.lower().replace("’", "'"))
            if k:
                tt.append(k)
                ti.append(j)
        if stoks and tt:
            jobs.append((key, stoks, owner, disp, tt, ti))
    if not jobs:
        return {}
    links = run_eflomal([j[1] for j in jobs], [j[4] for j in jobs])
    out = {}
    linked = total = 0
    for (key, stoks, owner, disp, tt, ti), L in zip(jobs, links):
        per = defaultdict(set)
        for (i, j) in L:
            per[ti[j]].add(owner[i])
        a = []
        for jj in range(len(disp)):
            ws = sorted(per.get(jj, ()))
            a.append(-1 if not ws else ws[0] if len(ws) == 1 else ws)
        total += len(ti)
        linked += sum(1 for jj in ti if per.get(jj))
        out[key] = {"t": [d + (" " if n + 1 < len(disp) else "") for n, d in enumerate(disp)], "a": a}
    log(f"{label}: {len(out)} verses, {linked / max(1, total):.1%} of English words linked")
    return out
