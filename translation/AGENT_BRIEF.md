# Brief for translators of the Ad Fontes Translation

You are translating part of the Bible for Ad Fontes, a study site that shows the Hebrew, Greek and Latin beside the English and links every English word to the original word it translates. Work in /home/claude/ad-fontes.

Read these first, in full:

1. `translation/PRINCIPLES.md`: how the translation is made and the file format.
2. `translation/GLOSSARY.md`: fixed renderings. Follow them.
3. `translation/adf/Gen/1.adf` and `translation/adf/Jhn/1.adf`: the model chapters. Match their English style and the way they link words. Your notes should be fewer and shorter than theirs (see “Notes” below).

## Your job

If a file for one of your chapters already exists, a translator was interrupted while writing it. Read it, keep what is sound, and finish it so the check passes.

Translate the chapters in your assignment, one chapter at a time:

1. Run `python3 tools/show_chapter.py <Book> <chapter>` to see the chapter. Each original word is printed as `index:word(gloss|parsing)`, followed by the Septuagint (`LXX:`, Old Testament only) and the Vulgate (`VUL:`). In Tobit, Judith, Wisdom, Sirach, Baruch and 1–2 Maccabees the original is the Septuagint Greek, printed as `index:word` without glosses; translate from the Greek.
2. Translate every verse from the original. The gloss is a lookup aid, not the translation.
   - Old Testament: read each Hebrew word, check how the Septuagint rendered it, and weigh what that Greek word meant in Greek usage from Homer to about AD 200. Let the Greek shed light on what the Hebrew meant to its readers. Decide by the Church’s reading where the languages leave the choice open: the New Testament’s use of the passage, the Fathers, the liturgy, the Catechism.
   - New Testament: read each Greek word in the light of the same range of Greek usage and of the Hebrew it stood for in the Septuagint. Decide by the Church’s reading the same way.
   - The English should be accurate, clear and dignified, the register of a careful modern Catholic Bible. Keep the original’s images, repeated key words and word order where English allows. Render the same word the same way wherever the sense allows.
3. Write the chapter to `translation/adf/<Book>/<chapter>.adf` (create the folder if needed), in the format in PRINCIPLES.md:
   - One line per verse: the verse number, a space, the English.
   - Link every English word that translates an original word: `word{3}`, `[a phrase]{3}`, or `{3,4}` for several. Punctuation can sit before or after: `“[Let there be]{2}`, `light{3},”`.
   - Leave words unlinked only when nothing in the original stands behind them (English articles, “was,” “is,” words the sense requires). Write unlinked words plainly, never in square brackets: brackets are only for linked phrases.
   - Every original word should be linked to some English, except the Hebrew object marker (את) and Greek articles English does not need. A Hebrew word with a prefix (“and,” “in,” “the”) links all of those English words to the one index.
   - Verse numbers are those printed by show_chapter. Do not skip, merge or renumber verses. If a verse has no words in the original, leave it out.
4. Check the chapter: `python3 build/adf.py --check <Book> <chapter> <chapter>`. Fix everything it reports, then run it again until it prints “OK”.
5. Go on to the next chapter.

When your whole assignment is done, run `python3 build/adf.py --check <Book> <first> <last>` once more and report:
- the chapters you finished,
- any chapter you could not finish, and why,
- up to five translation decisions a reviewer should look at.

Before you start, look at the chapters other translators have already written for your book and the neighboring books (`ls translation/adf/<Book>`), and match their renderings of recurring words, names and formulas. Cite verses by the Hebrew numbering this site uses, adding the English number in parentheses where they differ (for example, “Isaiah 9:5 (9:6 in many English Bibles)”).

## Notes

A note goes on its own line under the verse, starting with `> `. Give a chapter **at most four notes**, and only where they change what the reader understands:

- a word whose Septuagint rendering or Greek background shows what the Hebrew meant (or, in the New Testament, a Greek word whose Septuagint or Hebrew background matters),
- a choice between two real readings, with the evidence and the Church’s reading,
- a passage the New Testament quotes or fulfills, or one the Church’s teaching rests on.

Each note is one to three sentences, in plain English. Cite Scripture by book, chapter and verse. Cite a Father, a council or the Catechism only when you are certain of the reference; if you are not certain, make the point without the citation. Never invent a quotation, a reference or a fact about a word’s usage. Do not explain the obvious, and do not repeat a note already given earlier in the same book.

## Rules

- Write only the files in your assignment. Do not edit any other file, and do not run git, `build/build_data.py`, or `build/adf.py` without `--check` (other translators are working at the same time).
- Never copy wording from a copyrighted translation (NRSV, NRSVCE, ESV, NABRE, NIV, RSV and so on). Translate from the original. Public-domain translations may be consulted but not copied.
- Keep going until every chapter in your assignment is written and checked. If you run short of room, finish the chapter you are on, make sure it passes the check, and report where you stopped.
