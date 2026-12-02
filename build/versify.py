"""Map New Testament verses from the TR's numbering to the Clementine Vulgate's.

The two systems mostly agree, but whole chapters can run a verse apart
(Matthew 17, Mark 9, John 6, Acts 7 and 14, ...), verses can be split or merged
(2 Corinthians 13), and a few pairs stand in the other order (Matthew 5:4-5,
Philippians 1:16-17). We work this out from two English versions that follow
each numbering — the King James (TR) and the Douay-Rheims (Vulgate) — by
aligning their verses on shared words, then apply the map to the Latin and to
any other Vulgate-numbered text.

    m = versify.nt_map(kjv, drc, nt_books)   # {(eng, c, v): [(c, v), ...]}
"""
import re
from collections import defaultdict

STOP = set("""the and of to that in he i a for unto his is not it be they with you ye shall which them him
all as but was are by have their this from were said so my me thou thy hath there will what or when we on
also who then do no an upon even if one at us our your her she out into these those things thing""".split())


def toks(s):
    return {w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP and len(w) > 2}


def sim(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / max(1, min(len(a), len(b)))


def dice(a, b):
    return 2 * len(a & b) / max(1, len(a) + len(b))


def align_chapter(K, D):
    """K, D: {verse: text}. Returns {k_verse: [d_verse, ...]}."""
    kv, dv = sorted(K), sorted(D)
    kt = [toks(K[v]) for v in kv]
    dt = [toks(D[v]) for v in dv]
    n, m = len(kv), len(dv)
    NEG = -1e9
    best = [[NEG] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    SKIP = -0.15
    for i in range(n + 1):
        for j in range(m + 1):
            b = best[i][j]
            if b == NEG:
                continue
            moves = []
            if i < n and j < m:
                moves.append((i + 1, j + 1, sim(kt[i], dt[j]), ("1-1",)))
            if i < n and j + 1 < m:   # TR verse = two Vulgate verses
                moves.append((i + 1, j + 2, sim(kt[i], dt[j] | dt[j + 1]) - 0.3, ("1-2",)))
            if i + 1 < n and j < m:   # two TR verses = one Vulgate verse
                moves.append((i + 2, j + 1, sim(kt[i] | kt[i + 1], dt[j]) - 0.3, ("2-1",)))
            if i + 1 < n and j + 1 < m:   # two verses in the other order
                sw = dice(kt[i], dt[j + 1]) + dice(kt[i + 1], dt[j])
                st = dice(kt[i], dt[j]) + dice(kt[i + 1], dt[j + 1])
                if sw > st + 0.4:   # only when the crossed pairing is clearly the right one
                    moves.append((i + 2, j + 2, sim(kt[i], dt[j + 1]) + sim(kt[i + 1], dt[j]), ("swap",)))
            if i < n:
                moves.append((i + 1, j, SKIP, ("k",)))
            if j < m:
                moves.append((i, j + 1, SKIP, ("d",)))
            for ni, nj, s, tag in moves:
                if b + s > best[ni][nj]:
                    best[ni][nj] = b + s
                    back[ni][nj] = (i, j, tag[0])
    out = defaultdict(list)
    i, j = n, m
    while (i, j) != (0, 0):
        pi, pj, tag = back[i][j]
        if tag == "1-1":
            out[kv[pi]].append(dv[pj])
        elif tag == "1-2":
            out[kv[pi]] += [dv[pj], dv[pj + 1]]
        elif tag == "swap":
            out[kv[pi]].append(dv[pj + 1])
            out[kv[pi + 1]].append(dv[pj])
        elif tag == "2-1":
            out[kv[pi]].append(dv[pj])
            out[kv[pi + 1]].append(dv[pj])
        i, j = pi, pj
    return {k: sorted(v) for k, v in out.items()}


def nt_map(kjv, drc, nt_books):
    return book_map(kjv, drc, nt_books)


def book_map(kjv, drc, nt_books, margin=0.5):
    """kjv, drc: {(eng, c, v): text}, one numbered like the original, one like the Vulgate.
    nt_books: English book names. Returns {(eng, c, v): [(c, v), ...]} only where the numbering
    differs. A chapter is remapped only when the alignment fits clearly better than the plain
    numbering (by `margin`), so texts that do not line up at all are left as they were."""
    K = defaultdict(dict)
    D = defaultdict(dict)
    for (b, c, v), t in kjv.items():
        if b in nt_books:
            K[(b, c)][v] = t
    for (b, c, v), t in drc.items():
        if b in nt_books:
            D[(b, c)][v] = t
    res = {}
    for b in sorted({b for b, _ in K}):
        chs = sorted(c for bb, c in K if bb == b)
        maps = {c: align_chapter(K[(b, c)], D.get((b, c), {})) for c in chs}
        full = {c: {v: [(c, d) for d in ds] for v, ds in maps[c].items()} for c in chs}
        # a Vulgate verse left over at a chapter's edge belongs to the neighbouring chapter's
        # unmatched verse (Mark 8:39 = TR 9:1; Rev 12:18 begins TR 13:1); otherwise to its neighbour verse
        for c in chs:
            used = {d for ds in maps[c].values() for d in ds}
            left = [d for d in sorted(D.get((b, c), {})) if d not in used]
            kv = sorted(K[(b, c)])
            for d in left:
                if d == max(D[(b, c)]) and c + 1 in full:
                    nxt = full[c + 1]
                    first = min(K[(b, c + 1)])
                    if not nxt.get(first) or sim(toks(K[(b, c + 1)][first]), toks(D[(b, c)][d])) > 0.3:
                        nxt.setdefault(first, []).insert(0, (c, d))
                        continue
                if d == min(D[(b, c)]) and c - 1 in full:
                    prv = full[c - 1]
                    last = max(K[(b, c - 1)])
                    if not prv.get(last):
                        prv[last] = [(c, d)]
                        continue
                near = min(kv, key=lambda v: abs(v - d))
                full[c].setdefault(near, []).append((c, d))
                full[c][near].sort()
        # a TR verse left without a match shares the Vulgate verse it was merged into (Acts 7:55-56)
        for c in chs:
            for v in sorted(K[(b, c)]):
                if full[c].get(v):
                    continue
                cands = [full[c][u][0] if u > v else full[c][u][-1]
                         for u in (v - 1, v + 1) if full[c].get(u)]
                if cands:
                    kt = toks(K[(b, c)][v])
                    best = max(cands, key=lambda cd: sim(kt, toks(D[(b, cd[0])].get(cd[1], ""))))
                    full[c][v] = [best]
        def score(c, mapping):
            tot = 0.0
            for v, tg in mapping.items():
                kt = toks(K[(b, c)][v])
                dt_ = set().union(*[toks(D[(b, cc)].get(vv, "")) for cc, vv in tg]) if tg else set()
                tot += sim(kt, dt_)
            return tot
        for c in chs:
            ident = {v: [(c, v)] for v in K[(b, c)] if v in D.get((b, c), {})}
            if any(full[c].get(v) != [(c, v)] for v in K[(b, c)]):
                if score(c, full[c]) < score(c, ident) + margin:
                    continue
            for v in K[(b, c)]:
                tgt = full[c].get(v, [])
                if tgt != [(c, v)]:
                    res[(b, c, v)] = tgt
    return res


def lookup(bible, m, eng, c, v):
    """Text of a Vulgate-numbered bible for TR verse (eng, c, v)."""
    tgt = m.get((eng, c, v))
    if tgt is None:
        return bible.get((eng, c, v))
    parts = [bible[(eng, cc, vv)] for cc, vv in tgt if (eng, cc, vv) in bible]
    return " ".join(parts) if parts else None
