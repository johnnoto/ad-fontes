#!/usr/bin/env python3
"""Download Sefaria's JPS 1917 English Tanakh from Sefaria's official public export.

Sefaria publishes all of its texts for bulk download (github.com/Sefaria/Sefaria-Export);
this uses that export rather than scraping the website.
Usage: python3 build/fetch_sefaria.py <out-dir>
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from books import BOOKS  # noqa: E402

INDEX = "https://raw.githubusercontent.com/Sefaria/Sefaria-Export/master/books.json"
VERSION = "The Holy Scriptures A New Translation JPS 1917"


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "ad-fontes-build (github.com/johnnoto)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "sefaria"
    os.makedirs(out, exist_ok=True)
    wanted = {b[6] for b in BOOKS if b[6]}
    books = json.loads(get(INDEX))["books"]
    urls = {}
    for it in books:
        cats = it.get("categories", [])
        if (it.get("versionTitle") == VERSION and it.get("language") == "English"
                and cats[:1] == ["Tanakh"] and len(cats) == 2 and it.get("title") in wanted):
            urls[it["title"]] = it["json_url"]
    got = 0
    for title, url in sorted(urls.items()):
        path = os.path.join(out, title + ".json")
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            got += 1
            continue
        try:
            data = get(url)
            json.loads(data)  # validate
            with open(path, "wb") as fh:
                fh.write(data)
            got += 1
        except Exception as e:  # noqa: BLE001
            print(f"  failed {title}: {e}", file=sys.stderr)
    print(f"  Sefaria JPS 1917: {got}/{len(wanted)} books")
    if got < len(wanted) - 2:
        sys.exit(1)


if __name__ == "__main__":
    main()
