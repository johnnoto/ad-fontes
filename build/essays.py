"""Word studies: data/essays/*.md -> site data essays/{G####}.json.

Each essay is Markdown with a small front matter:

    ---
    title: πραΰς, πραΰτης — “meek,” “meekness”
    strongs: G4235 G4239 G4236 G4240
    lemma: πραΰς
    ---

Supported Markdown: ## headings, paragraphs, "- " bullet lists, *italic*,
**bold**, and links. Two link schemes point into the evidence:

    [Phaedo 116c](scaife:tlg0059.tlg004.perseus-grc2:116)   -> Scaife Viewer
    [Matthew 5:5](bible:Mat.5.5)                            -> this site's reader

The output for every listed Strong's number is
    {"t": title, "l": lemma, "s": [strongs...], "lead": html, "h": html}
where "lead" is the first section (shown on the Word tab) and "h" the whole study.
"""
import glob
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "essays")


def front_matter(text):
    meta = {}
    if text.startswith("---"):
        head, _, text = text[3:].partition("\n---")
        for line in head.strip().splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    return meta, text.lstrip("\n")


def link(m):
    label, target = m.group(1), m.group(2)
    if target.startswith("scaife:"):
        urn, _, passage = target[7:].rpartition(":")
        href = f"https://scaife.perseus.org/reader/urn:cts:greekLit:{urn}:{passage}/"
        return f'<a href="{html.escape(href)}" target="_blank" rel="noopener" class="ext">{label}</a>'
    if target.startswith("bible:"):
        b, c, v = target[6:].split(".")
        return f'<a href="#/{b}/{c}/{v}" class="ref">{label}</a>'
    return f'<a href="{html.escape(target)}" target="_blank" rel="noopener">{label}</a>'


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
    return s


def to_html(md):
    out, para, items, quote = [], [], [], []

    def flush():
        if quote:
            out.append("<blockquote>" + "<br>".join(inline(q) for q in quote) + "</blockquote>")
            quote.clear()
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            items.clear()

    for line in md.splitlines():
        t = line.strip()
        if not t:
            flush()
        elif t.startswith("> ") or t == ">":
            if para or items:
                flush()
            quote.append(t[2:])
        elif t.startswith("## "):
            flush()
            out.append(f"<h4>{inline(t[3:])}</h4>")
        elif t.startswith("- "):
            if para:
                flush()
            items.append(t[2:])
        elif items and line.startswith("  "):
            items[-1] += " " + t
        else:
            para.append(t)
    flush()
    return "\n".join(out)


def build():
    """Return {strongs: record} for every essay."""
    res = {}
    for path in sorted(glob.glob(os.path.join(SRC, "*.md"))):
        meta, body = front_matter(open(path, encoding="utf-8").read())
        strongs = meta.get("strongs", os.path.basename(path)[:-3]).split()
        sections = re.split(r"(?m)^(?=## )", body)
        sections = [s for s in sections if s.strip()]
        lead = to_html(re.sub(r"^## .*\n", "", sections[0])) if sections else ""
        rec = {"t": meta.get("title", ""), "l": meta.get("lemma", ""), "s": strongs,
               "lead": lead, "h": to_html(body)}
        for st in strongs:
            res[st] = rec
    return res


def write(outdir):
    essays = build()
    d = os.path.join(outdir, "essays")
    os.makedirs(d, exist_ok=True)
    for st, rec in essays.items():
        with open(os.path.join(d, f"{st}.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as f:
        json.dump(sorted({(r["s"][0], r["l"], r["t"]) for r in essays.values()}), f, ensure_ascii=False)
    return len({r["s"][0] for r in essays.values()})


if __name__ == "__main__":
    import sys
    print(write(sys.argv[1] if len(sys.argv) > 1 else "site/data"), "word studies")
