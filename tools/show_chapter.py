"""Print a chapter as a translation worksheet: each original word with its index, gloss and parsing,
then the Septuagint and Vulgate. Usage: python3 tools/show_chapter.py Gen 1 [first_verse last_verse]"""
import json, sys, os
code, ch = sys.argv[1], sys.argv[2]
lo, hi = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 999)
root = os.path.join(os.path.dirname(__file__), "..", "site", "data")
c = json.load(open(os.path.join(root, code, f"{ch}.json")))
for v in c["verses"]:
    if not lo <= v["v"] <= hi:
        continue
    print(f"== {v['v']}")
    if "w" in v:
        print("  " + "  ".join(f"{i}:{w[0].replace('/', '')}({w[2].replace('/', '').strip()}|{w[4]})" for i, w in enumerate(v["w"])))
        if v.get("lt"):
            print("  LXX: " + " ".join(t[0] for t in v["lt"]))
    else:
        print("  " + "  ".join(f"{i}:{t[0]}" for i, t in enumerate(v.get("lt", []))))
    if v.get("lat"):
        print("  VUL: " + " ".join(t[0] for t in v["lat"]))
