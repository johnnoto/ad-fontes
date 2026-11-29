# Ad Fontes

A Bible reader built around the original languages. The Hebrew of the Old Testament and the Greek of the New Testament are the text. The Septuagint and English sit beneath them as support, and every original-language word opens a study panel with its parts, parsing and dictionary entry.

## What's in it

| Part | Primary text | Beneath it |
|---|---|---|
| Old Testament (39 books) | Hebrew: Westminster Leningrad Codex, with cantillation | Septuagint Greek (Swete), Latin Vulgate, English (JPS 1917, YLT or KJV), optional word-by-word glosses |
| Deuterocanon (Tobit, Judith, Wisdom, Sirach, Baruch, 1–2 Maccabees) | Septuagint Greek (Swete) | Latin Vulgate, English (KJV Apocrypha or Douay-Rheims) |
| New Testament (27 books) | Greek: Textus Receptus, Scrivener 1894 | Latin Vulgate, English (KJV or YLT), optional word-by-word glosses |

## English translated live from the originals

By default the English under each verse is not a published translation. The reader's own AI translates each chapter as it is opened, working word by word from the Hebrew (or Greek). It sees each word's gloss, Strong's number and parsing, with the Septuagint and Vulgate as witnesses, following the rules in `site/prompts/translate.md`. Each verse has a "How this was rendered" note naming the key word decisions. Finished chapters are kept in the browser, so a chapter is translated once (use "Translate again" to redo it). Without an AI key, the published English is shown, with buttons to translate the chapter in Claude or ChatGPT instead. You can switch to a published translation under Display → Where the English comes from.

## The AI companion: a Rosetta Stone for every word

Tap any Hebrew or Greek word and the companion lines it up in four languages (Hebrew, Greek, Latin and English) on one card, then explains it:
- what the word means **in this verse**, with an English rendering fitted to the words around it,
- what the Greek word meant from Homer to Irenaeus (about 800 BC – AD 200),
- the Hebrew beneath it, and how the Hebrew and Greek color each other through the Septuagint,
- the word St. Jerome chose in the Vulgate,
- threads to related verses (each one a link), drawing on the path you've taken through the text,
- and where to read next.

Tap a verse number to study the whole verse. Ask follow-up questions in the panel.

It runs on **the reader's own AI**:
- **With an API key** (entered under Display → AI companion), answers stream into the page. The key stays in that browser and is sent only to that provider.
  - **Gemini (free):** a key from aistudio.google.com/apikey needs no card. It is rate-limited, and Google may use free-tier requests to improve its products. This is the default.
  - **Claude:** billed per use; Haiku 5.5 (`claude-haiku-5-5`) is the low-cost choice, Sonnet 5.5 the default.
  - **ChatGPT:** billed per use.
- **Without a key**, "Open in Claude" or "Open in ChatGPT" opens the reader's own chat with the full guided prompt filled in (and copied to the clipboard).

### Editing the companion's instructions

Everyone's AI gets the same guidance, and you set it. The prompts are plain text in `site/prompts/`:

| File | Used for |
|---|---|
| `guide.md` | The standing instructions: read as a Catholic with all Scripture true, the Greek from 800 BC to AD 200, the Hebrew beneath, the Latin, English in context, clearing away heresy, threads, supported reading, and the purpose behind it all |
| `word.md` | The request for a single word, including the four-line Rosetta card format |
| `verse.md` | The request for a whole verse |
| `translate.md` | The rules for the live English translation of each chapter (keep its `@verse / EN: / WHY:` output format) |

Edit them on GitHub and the live site uses the new wording after the next deploy. `{{placeholders}}` are filled in by the app; keep the four `HEB:/GRK:/LAT:/ENG:` lines in `word.md`, because the card is built from them.

## Reading features

- Click any Hebrew or Greek word to see its morphemes (prefix, root, suffix), a plain-English parsing, its Strong's number and a lexicon entry.
- Interlinear mode stacks an English gloss (and optionally a transliteration) under each word.
- Hebrew pointing can be shown in full, as vowels only, or as consonants only.
- The Septuagint is aligned to the Hebrew verse by verse. Differences in Psalm numbering, the order of Jeremiah and so on are matched using STEPBible's versification tables. Where a verse is numbered differently, the other number is shown.
- Night reading, adjustable text size, remembered place, and arrow keys to change chapters.

## How it works

The site is static HTML, CSS and JavaScript in `site/`, so it needs no server, framework or build tools.

The Bible data is **not** stored in this repository. On every push to `main`, the GitHub Action in `.github/workflows/deploy.yml`:
1. downloads the source texts (`build/fetch_sources.sh`),
2. converts them into one small JSON file per chapter (`build/build_data.py`), and
3. publishes `site/` to GitHub Pages.

## Working on it locally

```bash
bash build/fetch_sources.sh sources                         # ~15 s, about 300 MB
python3 build/build_data.py --src sources --out site/data   # ~5 s
cd site && python3 -m http.server 8000                      # open http://localhost:8000
```

| File | What it does |
|---|---|
| `site/app.js` | Reader: routing (`#/Gen/1/5`), rendering, word study panel, settings |
| `site/companion.js` | AI companion: prompts, streaming from Claude/OpenAI, Rosetta card, chat, reading path |
| `site/prompts/*.md` | The companion's guiding prompts (edit these to change how the AI reads) |
| `site/morph.js` | Turns morphology codes (`HVqp3ms`, `V-AAI-3S`) into plain English |
| `site/style.css` | All styling; the palette and fonts are defined at the top |
| `build/books.py` | Book list: names, order, and the matching file in each source |
| `build/build_data.py` | Parses and aligns all sources and writes `site/data/` |

Chapter file format (`site/data/Gen/1.json`):

```js
{ "b": "Gen", "c": 1, "verses": [
  { "v": 1,
    "w": [["בְּ/רֵאשִׁ֖ית", "be./re.Shit", "in/ beginning", "H9003/{H7225G}", "HR/Ncfsa"], ...],
    //     word (/ = morpheme break), transliteration, gloss, Strong's ({root}), morphology, [punctuation, flags, lemma]
    "lxx": "ΕΝ ΑΡΧΗ ἐποίησεν ὁ θεὸς …", "lr": "…",   // Septuagint text and its own verse number, if different
    "en": { "jps": "…", "kjv": "…", "ylt": "…" },
    "er": "4:1" } ] }                                // English verse number, if different from the Hebrew
```

## How the Greek New Testament text is built

STEPBible's amalgamated Greek NT tags every word with accents, an English gloss and parsing, but its base text is a critical edition. The build:
1. keeps the words STEPBible marks as part of the TR and substitutes the TR's own variant forms and spellings (e.g. Δαβίδ),
2. conforms every verse to Dr. Maurice Robinson's Scrivener 1894 text, word for word (all 7,957 verses match), and
3. corrects rare accent slips in TR-only readings (e.g. ἐν, not ἕν, in 1 John 5:7).

## Ideas for next steps

- Save companion studies as personal notes attached to verses
- Search by English, by Hebrew/Greek word, or by Strong's number ("show every occurrence of חֶסֶד")
- Septuagint word-level tagging (a tagged LXX would make the Greek clickable too)
- A Vulgate layer (Clementine Vulgate is public domain)
- Parallel NT quotations of the OT, linked to the LXX/MT verse they quote
- Reading plans or a daily lectionary

## Sources and licenses

- **Hebrew OT, Greek NT tagging, lexicons, versification:** [STEPBible Data](https://github.com/STEPBible/STEPBible-Data), Tyndale House Cambridge, CC BY 4.0 (TAHOT, TAGNT, TBESH, TBESG, TVTMS)
- **Textus Receptus:** [Dr. Maurice A. Robinson](https://github.com/byztxt/greektext-textus-receptus), public domain
- **Septuagint:** H. B. Swete (1887–1894), public domain, via [jtauber/lxx-swete](https://github.com/jtauber/lxx-swete)
- **JPS 1917:** [Sefaria](https://www.sefaria.org) public export (public domain text); fallback from CrossWire via scrollmapper
- **Clementine Vulgate, KJV, KJV Apocrypha, YLT, Douay-Rheims:** public domain, via [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases)
- **Fonts:** Noto Serif Hebrew, GFS Didot, Alegreya (SIL Open Font License, via Google Fonts)

Scripture tagging from STEP Bible by Tyndale House, Cambridge, licensed under CC BY 4.0.
