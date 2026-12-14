import json

p = r"C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\modconfig.json"
d = json.load(open(p, encoding="utf-8"))["configurations"]
print("total", len(d), "enabled", sum(1 for c in d if c.get("enabled")))
for c in d:
    t = str(c.get("Title", ""))
    low = t.lower()
    if "48" in t or "weapon collection" in low or "torpedo" in low:
        print("---", c.get("enabled"), "|", t, "|", c.get("FolderPath"))
