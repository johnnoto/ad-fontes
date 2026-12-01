#!/usr/bin/env bash
# Download every source text into one folder (default: ./sources).
# Usage: bash build/fetch_sources.sh [sources-dir]
set -euo pipefail
SRC="${1:-sources}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$SRC"
cd "$SRC"

clone() {  # clone <url> <dir> [sparse paths...]
  local url="$1" dir="$2"; shift 2
  if [ -d "$dir/.git" ]; then git -C "$dir" pull --ff-only -q || true; return; fi
  if [ "$#" -gt 0 ]; then
    git clone -q --depth 1 --filter=blob:none --sparse "$url" "$dir"
    git -C "$dir" sparse-checkout set --no-cone "$@"
  else
    git clone -q --depth 1 "$url" "$dir"
  fi
}

echo "STEPBible (Hebrew OT, Greek NT, lexicons, versification)"
clone https://github.com/STEPBible/STEPBible-Data.git STEPBible-Data \
  "/Translators Amalgamated OT+NT/*.txt" "/Lexicons/TBES*" "/Versification/*.txt"

echo "Robinson's Textus Receptus (Scrivener 1894)"
clone https://github.com/byztxt/greektext-textus-receptus.git greektext-textus-receptus

echo "Swete's Septuagint"
clone https://github.com/jtauber/lxx-swete.git lxx-swete

echo "English (KJV, KJV Apocrypha, YLT, Douay-Rheims, Clementine Vulgate, JPS 1917 fallback)"
clone https://github.com/scrollmapper/bible_databases.git bible_databases \
  /formats/csv/KJV.csv /formats/csv/KJVA.csv /formats/csv/YLT.csv /formats/csv/DRC.csv /formats/csv/JPS.csv /formats/csv/VulgClementine.csv /formats/csv/CPDV.csv
mkdir -p english
cp bible_databases/formats/csv/{KJV,KJVA,YLT,DRC,JPS,VulgClementine,CPDV}.csv english/

echo "Word alignments: English linked to Hebrew and Greek (Clear Bible, CC BY 4.0)"
clone https://github.com/Clear-Bible/Alignments.git alignments \
  "/data/eng/alignments/BSB/WLCM-BSB-manual.json" "/data/eng/alignments/BSB/SBLGNT-BSB-manual.json" \
  "/data/eng/alignments/YLT/WLC-YLT-manual.json" "/data/eng/alignments/YLT/SBLGNT-YLT-manual.json" \
  "/data/eng/targets/BSB/*.tsv" "/data/eng/targets/YLT/*.tsv" \
  "/data/sources/WLCM.tsv" "/data/sources/WLC.tsv" "/data/sources/SBLGNT.tsv"

echo "Dictionaries: Brown-Driver-Briggs, Strong's, Abbott-Smith, Liddell-Scott-Jones (Perseus and Logeion), Lewis & Short"
clone https://github.com/openscriptures/HebrewLexicon.git HebrewLexicon /BrownDriverBriggs.xml /LexicalIndex.xml /HebrewStrong.xml
clone https://github.com/openscriptures/strongs.git strongs /greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml
clone https://github.com/translatable-exegetical-tools/Abbott-Smith.git Abbott-Smith /abbott-smith.tei.xml
clone https://github.com/PerseusDL/lexica.git lexica "/CTS_XML_TEI/perseus/pdllex/grc/lsj/*.xml" "/CTS_XML_TEI/perseus/pdllex/lat/ls/*.xml"
clone https://github.com/helmadik/LSJLogeion.git LSJLogeion
clone https://github.com/blinskey/middle-liddell.git middle-liddell

echo "Sefaria: JPS 1917 from Sefaria's public export (optional)"
python3 "$HERE/fetch_sefaria.py" sefaria || echo "  Sefaria export unavailable; the build will use the JPS fallback."
echo "Sources ready in $(pwd)"
