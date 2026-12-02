# Ad Fontes

A Bible reader built around the original languages. The Hebrew of the Old Testament and the Greek of the New are the text; the Septuagint, the Latin Vulgate and English stand beside them. Every original word is open to study: point at it to see its English, select it for its dictionaries and its concordance.

## Ways to read

| View | What you see |
|---|---|
| **Polyglot** | Hebrew (or Greek), English, Septuagint and Vulgate side by side, verse by verse, as in the printed polyglot Bibles. On a phone the languages stack. |
| **Reader** | The original at full size with the other languages beneath each verse. |
| **Interlinear** | Each word with its English gloss (and optionally a transliteration) beneath it. |

## Colors across four languages

Each Hebrew or Greek word has its own color, and every English, Septuagint and Latin word that translates it takes the same color, so you can see at a glance which word in each language answers to which. (A "Repeated roots" mode colors by root through the chapter instead.)

- English is linked by Clear Bible's hand-made alignments.
- The Septuagint and Vulgate are linked by **statistical word alignment** (`build/xalign.py`): eflomal learns word correspondences from all ~30,000 verses, run in both directions and symmetrized. About 88% of Septuagint words and 91% of Vulgate words are linked; individual links are occasionally wrong, but the Bible-wide patterns are reliable (e.g. חֶסֶד → ἔλεος 188× → *misericordia* 216×).

Selecting a word opens its **four witnesses**: the word in the original, the Septuagint's word (or, for the New Testament, the Hebrew word it stands for in the Septuagint), the Vulgate's word and the English. Each comes with its meaning and how that language usually renders it across the Bible, followed by a **combined sense** gathered from all four. The Dictionaries tab adds the Septuagint word's Greek lexicon entry and the Vulgate word's Lewis & Short entry beside the original's own dictionaries.

## English that shows the original

The English is not left to stand on its own. Six **lenses**, switched on and off above each chapter, mark in the English what the Hebrew and Greek say and plain English hides. They are computed from the word alignments and the grammar of every word:

| Lens | What it shows |
|---|---|
| **Original order** | The English rearranged to follow the Hebrew or Greek word by word, each piece tied to its word; words English leaves untranslated (like the Hebrew object marker) appear as their gloss |
| **Supplied words** | English words with no Hebrew or Greek word behind them are faded, like the KJV's italics but computed |
| **Repeated roots** | Up to eight roots that recur in the chapter get a color, under both the original word and its English, so repetition and wordplay hidden by varied English becomes visible; select one to see only it |
| **Plural "you"** | Marks "you" wherever the original speaks to more than one person |
| **Verb action** (Greek) | Dotted: ongoing action (present, imperfect). Double: completed with lasting effect (perfect) |
| **Commands** | Imperatives, and in Hebrew the "let…" forms (jussive, cohortative), in bold |

## Working with a word

- **Point** at a Hebrew or Greek word: its English words light up in the translation, and a bar at the bottom shows its form, transliteration, gloss, grammar and Strong's number. Pointing at an English word lights up the original word it translates.
- **Select** a word to open the study panel:
  - **Word**: its parts (prefixes, root, suffixes) with parsing, a brief definition, and how it is most often translated.
  - **Dictionaries**: opens with **Through the ages, 800 BC – AD 200** (below), then the full entries: Brown-Driver-Briggs and Jastrow for Hebrew; Abbott-Smith and Liddell-Scott-Jones for Greek; Lewis & Short for the Vulgate's Latin; Strong's with its King James renderings.

## Through the ages, 800 BC – AD 200

For every word, the Dictionaries tab shows what it meant across the period from Homer to the end of the second century, in each of the word's languages. Nothing in it is written by AI: every gloss is the dictionary's own wording. The build only reads which authors each sense cites and when they wrote:

- **Greek**: each sense of the Liddell-Scott-Jones entry is dated by the authors it cites (Homer, the lyric poets, the tragedians, Plato, the Septuagint, Polybius, Philo, the New Testament, Plutarch…). The panel shows when the word is first attested, how its citations fall across the archaic, classical, Hellenistic and Roman periods, and each sense with the century of its earliest citation. Senses first found after AD 200 are kept apart.
- **Latin**: the same for Lewis & Short, from Plautus and Ennius through Cicero, Vergil and Livy to the second century. Senses first found later (often Christian Latin, including the Vulgate itself) are kept apart.
- **Hebrew**: Brown-Driver-Briggs gives the biblical meaning. Jastrow's dictionary of the Targums, Mishnah, Talmud and midrash then shows how the sages used the word, each sense dated by its sources: the Bible, the early Targums, the Mishnah, Tosefta and Tannaitic midrash (to about AD 250), and later rabbinic works kept apart.
- **Across the languages**: for a word in a verse, the panel also shows the Septuagint's word (for the Old Testament), the Hebrew word behind it (for the New Testament) and the Vulgate's word, each through the ages.

- **Greek in the authors' own words**: every Greek word is also traced through the literature itself: 8 million words of Greek written before AD 200 (Homer, Hesiod, Pindar, the tragedians and Aristophanes, Herodotus and Thucydides, Plato, Aristotle, Xenophon, the orators, the Septuagint, Polybius, Philo, Josephus, the New Testament, the Apostolic Fathers, Plutarch, Galen and others). The panel shows which authors use the word and how often for the size of their surviving work, the words it keeps company with (with short glosses from Liddell and Scott's *Intermediate Lexicon*), and real sentences from each author, each linked to the passage with an English translation in the Scaife Viewer. `build/corpus_greek.py` makes this from Giuseppe Celano's lemmatized edition of the Perseus and First Thousand Years of Greek texts; its output is `data/corpus/greek_usage.json.gz`. Word identification is automatic, so an occasional sentence may belong to a look-alike word. The Presocratic fragments (Parmenides, Zeno, Heraclitus) are not in this openly licensed corpus; their words appear where Plato, Aristotle and the LSJ citations quote them.

The dates come from `build/data/greek_authors.tsv` and `build/data/latin_authors.tsv` (the authors behind about 97% of LSJ's citations and 99% of Lewis & Short's) and from the source names in Jastrow's references. They are approximate, to the generation, and easy to correct.
  - **Concordance**: every occurrence with its English, how the Berean Standard Bible translates it (select a rendering to see just those verses), where it clusters by book, and for Greek words their appearances in the Septuagint.
- Every occurrence of the selected word in the chapter is underlined. With a word open, the arrow keys move to the next or previous word.

## Texts

| Part | Primary text | Beside it |
|---|---|---|
| Old Testament (39 books) | Hebrew: Westminster Leningrad Codex, with cantillation | English (Berean Standard Bible or Young's Literal, both word-linked; JPS 1917; KJV), Septuagint (Swete) and Vulgate, both word-linked |
| Deuterocanon (Tobit, Judith, Wisdom, Sirach, Baruch, 1–2 Maccabees) | Septuagint Greek (Swete) | English (KJV Apocrypha or Douay-Rheims), Vulgate |
| New Testament (27 books) | Greek: Textus Receptus, Scrivener 1894 | English (Berean Standard Bible or Young's Literal, both word-linked; KJV), Vulgate, word-linked |

## How it works

The site is static HTML, CSS and JavaScript in `site/`, so it needs no server, framework or build tools.

The Bible data is **not** stored in this repository. On every push to `main`, the GitHub Action in `.github/workflows/deploy.yml`:
1. downloads the source texts (`build/fetch_sources.sh`),
2. converts them into per-chapter JSON files, the English alignments, the concordance and the dictionaries (`build/build_data.py`, about a minute), and
3. publishes `site/` to GitHub Pages.

## Working on it locally

```bash
bash build/fetch_sources.sh sources                         # ~15 s, about 300 MB
python3 build/build_data.py --src sources --out site/data   # ~5 s
cd site && python3 -m http.server 8000                      # open http://localhost:8000
```

| File | What it does |
|---|---|
| `site/app.js` | Reader: routing (`#/Gen/1/5`), the three views, hover linking, word study panel, settings |
| `build/align.py` | Maps Clear Bible's word alignments onto the words Ad Fontes displays |
| `build/lexicons.py` | Builds the dictionaries (BDB, Jastrow, Strong's, Abbott-Smith, LSJ, Lewis & Short) |
| `build/chrono.py` | Dates each dictionary sense by the authors it cites |
| `build/jastrow.py` | Reads Jastrow's entries and dates each sense by its sources |
| `build/harvest_sefaria.py` | Collects Jastrow's entries from Sefaria (run by the "Collect Jastrow entries" workflow; results in `data/sefaria/`) |
| `build/xalign.py` | Statistical word alignment of the Septuagint and Vulgate to the original |
| `experimental/ai-companion/` | The earlier AI companion and its prompts, kept out of the site for now |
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
    "la": "In principio creavit Deus cælum et terram.",
    "er": "4:1" } ] }                                // English verse number, if different from the Hebrew
```

Other data files:

```
en/<translation>/<Book>/<chapter>.json   English per verse: a string, or {"t": [tokens], "a": [linked word index or -1]}
dict/H|G/NN.json                          dictionaries by Strong's number (bdb, as, lsj, st)
conc/H|G/NN.json                          concordance by Strong's number: n, r (renderings), o (occurrences), lxx
lex/H|G/NN.json                           STEPBible brief lexicon
```

## How the Greek New Testament text is built

STEPBible's amalgamated Greek NT tags every word with accents, an English gloss and parsing, but its base text is a critical edition. The build:
1. keeps the words STEPBible marks as part of the TR and substitutes the TR's own variant forms and spellings (e.g. Δαβίδ),
2. conforms every verse to Dr. Maurice Robinson's Scrivener 1894 text, word for word (all 7,957 verses match), and
3. corrects rare accent slips in TR-only readings (e.g. ἐν, not ἕν, in 1 John 5:7).

## Ideas for next steps

- Hebrew–Greek word links between the Masoretic text and the Septuagint
- Personal notes attached to verses
- Search by English, by Hebrew/Greek word, or by Strong's number
- Septuagint word-level tagging (a tagged LXX would make the Septuagint clickable too)
- Parallel NT quotations of the OT, linked to the LXX/MT verse they quote
- Reading plans or a daily lectionary

## Sources and licenses

- **Hebrew OT, Greek NT tagging, lexicons, versification:** [STEPBible Data](https://github.com/STEPBible/STEPBible-Data), Tyndale House Cambridge, CC BY 4.0 (TAHOT, TAGNT, TBESH, TBESG, TVTMS)
- **Textus Receptus:** [Dr. Maurice A. Robinson](https://github.com/byztxt/greektext-textus-receptus), public domain
- **Septuagint:** H. B. Swete (1887–1894), public domain, via [jtauber/lxx-swete](https://github.com/jtauber/lxx-swete)
- **JPS 1917:** [Sefaria](https://www.sefaria.org) public export (public domain text); fallback from CrossWire via scrollmapper
- **Word alignments (BSB and YLT to Hebrew and Greek):** [Clear Bible](https://github.com/Clear-Bible/Alignments), CC BY 4.0
- **Berean Standard Bible:** public domain
- **Brown-Driver-Briggs, Strong's Hebrew:** [Open Scriptures HebrewLexicon](https://github.com/openscriptures/HebrewLexicon), CC BY 4.0
- **Strong's Greek:** [Open Scriptures](https://github.com/openscriptures/strongs), public domain
- **Abbott-Smith:** [translatable-exegetical-tools](https://github.com/translatable-exegetical-tools/Abbott-Smith), CC BY-SA 4.0
- **Liddell-Scott-Jones:** the [Logeion edition](https://github.com/helmadik/LSJLogeion) by Helma Dik, from the Perseus Digital Library, CC BY-SA 4.0
- **Greek texts, lemmatized:** [LemmatizedAncientGreekXML](https://github.com/gcelano/LemmatizedAncientGreekXML) by Giuseppe Celano, from the Perseus Digital Library and the First Thousand Years of Greek project, CC BY-SA 4.0
- **Liddell and Scott, *Intermediate Greek-English Lexicon*:** [Perseus Digital Library](https://github.com/blinskey/middle-liddell), CC BY-SA 3.0 US
- **Lewis & Short:** [Perseus Digital Library](https://github.com/PerseusDL/lexica), CC BY-SA 4.0
- **Jastrow, *A Dictionary of the Targumim, the Talmud Babli and Yerushalmi, and the Midrashic Literature* (1903):** public domain, collected through [Sefaria](https://www.sefaria.org)'s open lexicon API
- **Latin lemmatization:** [simplemma](https://github.com/adbar/simplemma) (MIT); **word alignment:** [eflomal](https://github.com/robertostling/eflomal) (GPL-3.0, used at build time only)
- **Clementine Vulgate, KJV, KJV Apocrypha, YLT, Douay-Rheims:** public domain, via [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases)
- **Fonts:** Noto Serif Hebrew, GFS Didot, Alegreya (SIL Open Font License, via Google Fonts)

Scripture tagging from STEP Bible by Tyndale House, Cambridge, licensed under CC BY 4.0.

### Modern English for historical Greek examples

The historical usage panel supports a contextual English line below each Greek sentence. Translations are kept separately from the licensed Greek corpus in `translation/usage/*.jsonl` and attached during the site build. The target's English equivalent is marked with paired `**` delimiters (not HTML). The build reports coverage; missing examples remain explicitly untranslated. See [the usage translation workflow](translation/usage/README.md) for exporting and translating the remaining corpus.
