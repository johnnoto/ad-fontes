# The Ad Fontes Translation

A new English translation made for this site, linked word by word to the original.

## How it is made

1. **The original is the text.** The Old Testament is translated from the Hebrew (Westminster Leningrad Codex). The New Testament is translated from the Greek Textus Receptus (Scrivener 1894).
2. **The Greek sheds light on the Hebrew.** For each Hebrew word, the translator checks how the Septuagint rendered it. That Greek word is read as it was used from Homer to the end of the second century AD: in the poets, the philosophers, the historians, the papyri and the Septuagint itself. Where the Greek shows how Jews of the period understood the Hebrew, that understanding informs the English.
3. **The Hebrew sheds light on the Greek.** In the New Testament, each Greek word is read against the same range of Greek usage and against the Hebrew word it stood for in the Septuagint. The apostles thought in the Scriptures of Israel, and their Greek carries that freight.
4. **Exegesis decides.** Where the languages leave a choice open, the reading of the Church decides: the New Testament's use of the Old, the Fathers, the liturgy and the Church's teaching. The Vulgate is consulted as a witness to how the Church read the text.
5. **The English explains the original.** It keeps the original's images, repetitions and key words, and renders the same word the same way where the sense allows. Words the English needs but the original lacks are left unlinked, so readers can see them.
6. **Notes show the reasoning.** Where a choice matters, a note gives the evidence: the Hebrew, the Greek usage and the exegesis behind it.

This is a study translation prepared with AI assistance. It has no ecclesiastical approval and is not a liturgical text.

## File format

One file per chapter: `translation/adf/<Book>/<chapter>.adf`, using the book codes in `site/data`.

```
1 [In the beginning]{0} God{2} created{1} the heavens{4} and{5} the earth{6}.
> Note shown with verse 1.
```

- A line starting with a verse number holds that verse's English.
- `word{3}` links a word to original word 3. Indexes count from 0, in the order `python3 tools/show_chapter.py <Book> <chapter>` prints them.
- `[several words]{3}` links a phrase. `{3,4}` links to more than one original word.
- Words without braces are supplied in English and have no word behind them in the original.
- Lines starting with `>` are notes on the verse above.
- In Tobit, Judith, Wisdom, Sirach, Baruch and Maccabees, the indexes count the Septuagint words.

`python3 build/adf.py` checks every file and writes it into the site data.
