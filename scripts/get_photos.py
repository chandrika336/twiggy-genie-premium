"""Download a Wikipedia photo for each dish missing from apps/web/public/food (uses curl)."""
import csv, json, subprocess, urllib.parse
from pathlib import Path
root = Path(__file__).resolve().parent.parent
out = root / "apps/web/public/food"; out.mkdir(parents=True, exist_ok=True)
curl = ["curl", "-sfL", "-A", "TwiggyGenie/1.0 (student project)"]
names = {r["name"].lower().split(" (")[0] for r in csv.DictReader(open(root / "data/twiggy_genie_v1/dishes.csv", encoding="utf-8"))}
credits = []
for n in sorted(names):
    if (out / (n.replace(" ", "-") + ".jpg")).exists():
        continue  # keep photos that are already there
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrsearch": n + " food",
                                "gsrlimit": 1, "prop": "pageimages", "pithumbsize": 500})
    try:
        page = next(iter(json.loads(subprocess.check_output(curl + ["https://en.wikipedia.org/w/api.php?" + q]))["query"]["pages"].values()))
        subprocess.check_call(curl + [page["thumbnail"]["source"], "-o", str(out / (n.replace(" ", "-") + ".jpg"))])
        credits.append(f"{n}: https://en.wikipedia.org/wiki/{page['title'].replace(' ', '_')}")
        print("ok", n)
    except Exception:
        print("no photo", n)
if credits:
    (out / "CREDITS.txt").write_text("\n".join(credits), encoding="utf-8")
