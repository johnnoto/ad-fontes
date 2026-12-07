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
