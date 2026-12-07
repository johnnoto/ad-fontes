# Historical Greek usage: contextual English translations

Each original quotation is retained. A modern English study translation appears under it, with the equivalent of the marked Greek occurrence in bold. Translations are AI-assisted unless independently reviewed; they are not published scholarly translations.

## Work in batches

1. Export untranslated examples (including the full sentence, source URN, passage and the Greek target marked by a leading asterisk):

       python3 build/usage_translations.py --strong G4970 --limit 100 > pending.jsonl

   Omit `--strong` to work across the entire corpus.

2. Translate every full sentence into natural contemporary American English, using its actual literary context. Preserve all Greek, URN and reference fields. Add an `english` field to each JSON object. Surround only the contextual English equivalent of the marked occurrence with paired double asterisks. A phrase or multiple spans are allowed where needed. Do not force one dictionary gloss on every occurrence. Do not silently invent missing context: retain the fragment if the corpus has a fragment. Use the source passage if a quotation is ambiguous.

3. Save completed batches as UTF-8 JSONL files in this directory. Use distinct names. Do not put untranslated export files here. The build rejects conflicting translations or invalid emphasis. The exact source reference, full Greek token sequence and marked target must match; punctuation and spacing differences are ignored.

4. Run the regular site build. It reports translated/total corpus example counts. The existing corpus is unchanged. The reader uses the complete Greek sentence for translated entries, and leaves missing translations explicitly marked.

5. Repeat the export until no missing examples remain. Check coverage and review ambiguous quotations before publishing. No external API, API key, or browser-side machine translation is needed.

The initial seed was transcribed from the project's screenshot rather than extracted from the compressed corpus, so exact matching and coverage must be confirmed in a complete build. Title/reference matching is accepted for this seed only when the entire marked Greek token sequence matches. All subsequent batches should preserve the URN supplied by the export.

## Dropping bad examples

Some corpus lines are not usable examples: the lemmatizer marked the wrong word, the line is garbled, or a homonym (a place name) was caught. Write such a line with `"drop": true` instead of `english`, keeping the other fields, and the build leaves it out of the dictionary.

## Restored Greek and published translations

The archived corpus sometimes skipped the word following a self-closing lemma tag and assigned its lemma to the preceding word. The importer now respects that boundary. Both the exporter and reader build apply the same exact-match repairs to archived quotations. These recover the full set of word forms from [Celano’s source XML at c1f8334](https://github.com/gcelano/LemmatizedAncientGreekXML/tree/c1f83343f869e9fab2647c2c1c3fe5618ca80a88/texts) (CC BY-SA 4.0). The patches in `data/corpus/quote_repairs` are keyed by the first 128 bits of SHA-256 over the edition URN, reference and complete marked legacy quotation, separated by NUL bytes. Each value holds a replacement reference if needed and token splices applied from right to left. Existing translated quotations were preserved. Check genuinely damaged passages and homonyms against the primary text.

Original English study translations belong in the top-level JSONL batches. Credited published translations live under `published/`, grouped by English edition. Candidates were located with [the Ancient Greek–English parallel sentence dataset](https://github.com/kevinkrahn/ancient-greek-datasets), then checked against the Greek word sequence and the English at the same numbered passage in the [Perseus Digital Library editions](https://github.com/PerseusDL/canonical-greekLit/tree/cc8a039fd0cecbf2d03738b8bf013f0335595303/data). Each imported line carries its translator and edition through the reader. The English editions used here are CC BY-SA 4.0. Bold emphasis was added for Ad Fontes, using agreement between forward and reverse word alignment and a dictionary check. These matches are automatic and can be refined with an original study translation keyed to the same occurrence.
